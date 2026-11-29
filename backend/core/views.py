import re
from datetime import timedelta
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Location, Movement, Pallet, Profile, Shuttle, Snapshot

User = get_user_model()
STORAGE_COUNT = 24

def role_of(u):
    if u.is_superuser: return "admin"
    p = getattr(u, "profile", None)
    return p.role if p else None

def roles(*allowed):
    class P(BasePermission):
        def has_permission(self, request, view):
            return bool(request.user and request.user.is_authenticated and role_of(request.user) in allowed)
    return P

def err(msg, code=400): return Response({"detail": msg}, status=code)

def pallet_dict(p):
    return {"number": p.number, "barcode": p.barcode, "item": p.item, "quantity": p.quantity,
            "location": p.location_id, "loaded_at": p.loaded_at, "loaded_by": p.loaded_by}

# ---------- auth ----------
class Login(APIView):
    authentication_classes = []; permission_classes = [AllowAny]
    def post(self, request):
        u = authenticate(username=request.data.get("username", ""), password=request.data.get("password", ""))
        if not u or not u.is_active or not role_of(u): return err("Invalid username or password.", 400)
        t, _ = Token.objects.get_or_create(user=u)
        return Response({"token": t.key, "username": u.username, "role": role_of(u)})

class Logout(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete(); return Response(status=204)

class Me(APIView):
    def get(self, request): return Response({"username": request.user.username, "role": role_of(request.user)})

# ---------- warehouse ----------
class WarehouseView(APIView):
    def get(self, request):
        pallets = {p.location_id: p for p in Pallet.objects.all()}
        locs = [{"code": l.code, "is_transfer": l.is_transfer,
                 "pallet": pallet_dict(pallets[l.code]) if l.code in pallets else None}
                for l in Location.objects.order_by("code")]
        return Response({"locations": locs, "occupied": len(pallets), "free": STORAGE_COUNT - len(pallets)})

class LoadSerializer(serializers.Serializer):
    number = serializers.CharField(max_length=40)
    barcode = serializers.CharField(max_length=64)
    item = serializers.CharField(max_length=120)
    quantity = serializers.IntegerField(min_value=1, max_value=100000)
    location = serializers.CharField()
    def validate_location(self, v):
        v = v.strip().upper()
        if v == "A1": raise serializers.ValidationError("A1 is the transfer point; choose a storage location.")
        if not re.fullmatch(r"[A-E][1-5]", v): raise serializers.ValidationError("Location must be A-E followed by 1-5.")
        return v

class LoadView(APIView):
    permission_classes = [roles("technician", "admin")]
    def post(self, request):
        s = LoadSerializer(data=request.data); s.is_valid(raise_exception=True); d = s.validated_data
        try:
            with transaction.atomic():
                loc = Location.objects.select_for_update().get(code=d["location"])
                if Pallet.objects.filter(location=loc).exists(): return err(f"{loc.code} is already occupied.", 409)
                if Pallet.objects.filter(number=d["number"]).exists(): return err(f"Pallet number {d['number']} is already in the warehouse.", 409)
                if Pallet.objects.filter(barcode=d["barcode"]).exists(): return err(f"Barcode {d['barcode']} is already in the warehouse.", 409)
                p = Pallet.objects.create(number=d["number"], barcode=d["barcode"], item=d["item"],
                                          quantity=d["quantity"], location=loc, loaded_by=request.user.username)
                Movement.objects.create(action="load", pallet_number=p.number, barcode=p.barcode, item=p.item,
                                        quantity=p.quantity, location=loc.code, user=request.user.username)
        except IntegrityError:  # concurrent request won the race
            return err("Conflict: location, pallet number or barcode was just taken. Refresh and retry.", 409)
        return Response(pallet_dict(p), status=201)

class UnloadView(APIView):
    permission_classes = [roles("technician", "admin")]
    def post(self, request, code):
        code = code.upper()
        if code == "A1": return err("A1 is the transfer point, not a storage location.")
        with transaction.atomic():
            p = Pallet.objects.select_for_update().filter(location_id=code).first()
            if not p: return err(f"{code} is empty (or was already unloaded).", 409)
            Movement.objects.create(action="unload", pallet_number=p.number, barcode=p.barcode, item=p.item,
                                    quantity=p.quantity, location=code, user=request.user.username)
            data = pallet_dict(p); p.delete()
        return Response(data)

class ShuttleView(APIView):
    def get(self, request):
        s = Shuttle.objects.first()
        return Response({"identifier": s.identifier, "status": s.status, "battery": s.battery} if s else None)

class DashboardView(APIView):
    permission_classes = [roles("auditor", "admin")]
    def get(self, request):
        today = timezone.now().date()
        occ = Pallet.objects.count()
        snaps = {s.date: s.occupied for s in Snapshot.objects.filter(date__gte=today - timedelta(days=6))}
        history = []
        for i in range(6, -1, -1):
            day = today - timedelta(days=i)
            o = occ if i == 0 else snaps.get(day)  # today is live; missing past days -> null
            history.append({"date": day, "occupied": o, "free": None if o is None else STORAGE_COUNT - o})
        pallets = [pallet_dict(p) for p in Pallet.objects.order_by("location_id")]
        moves = list(Movement.objects.order_by("-at").values("action", "pallet_number", "item", "quantity", "location", "user", "at")[:15])
        return Response({"occupied": occ, "free": STORAGE_COUNT - occ, "capacity": STORAGE_COUNT,
                         "total_units": sum(p["quantity"] for p in pallets), "history": history,
                         "pallets": pallets, "recent_movements": moves})

# ---------- user admin ----------
class UserCreate(serializers.Serializer):
    username = serializers.RegexField(r"^[\w.@+-]{3,150}$")
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=["auditor", "technician"])
    def validate_username(self, v):
        if User.objects.filter(username__iexact=v).exists(): raise serializers.ValidationError("Username taken.")
        return v
    def validate_password(self, v):
        try: validate_password(v)
        except DjValidationError as e: raise serializers.ValidationError(list(e.messages))
        return v

def user_dict(u): return {"id": u.id, "username": u.username, "role": role_of(u), "is_active": u.is_active}

class UserList(APIView):
    permission_classes = [roles("admin")]
    def get(self, request):
        return Response([user_dict(u) for u in User.objects.filter(is_active=True).order_by("username")])
    def post(self, request):
        s = UserCreate(data=request.data); s.is_valid(raise_exception=True); d = s.validated_data
        with transaction.atomic():
            u = User.objects.create_user(d["username"], password=d["password"])
            Profile.objects.create(user=u, role=d["role"])
        return Response(user_dict(u), status=201)

class UserDetail(APIView):
    permission_classes = [roles("admin")]
    def _target(self, request, pk):
        u = User.objects.filter(pk=pk, is_active=True).first()
        if not u: return None, err("User not found.", 404)
        if u.pk == request.user.pk: return None, err("You cannot modify or remove your own account here.", 403)
        if role_of(u) == "admin": return None, err("Admin accounts cannot be modified through the API.", 403)
        return u, None
    def patch(self, request, pk):  # change role and/or reset password
        u, e = self._target(request, pk)
        if e: return e
        role, pw = request.data.get("role"), request.data.get("password")
        if role is None and pw is None: return err("Provide role and/or password.")
        if role is not None:
            if role not in ("auditor", "technician"): return err("Role must be auditor or technician.")
            Profile.objects.update_or_create(user=u, defaults={"role": role})
        if pw is not None:
            try: validate_password(pw, u)
            except DjValidationError as ex: return err(" ".join(ex.messages))
            u.set_password(pw); u.save(); Token.objects.filter(user=u).delete()  # force re-login
        return Response(user_dict(User.objects.get(pk=pk)))
    def delete(self, request, pk):  # soft-remove: deactivate, revoke token (keeps movement attribution)
        u, e = self._target(request, pk)
        if e: return e
        u.is_active = False; u.save(); Token.objects.filter(user=u).delete()
        return Response(status=204)
