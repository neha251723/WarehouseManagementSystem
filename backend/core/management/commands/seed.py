import random
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import Location, Movement, Pallet, Profile, Shuttle, Snapshot

ITEMS = ["Copper wire", "Bolts M8", "Bearings", "Lubricant 5L", "Circuit boards", "Gaskets", "Steel brackets", "Fuses"]

class Command(BaseCommand):
    help = "Idempotent, reproducible synthetic data (fixed RNG seed)."
    def handle(self, *a, **o):
        U = get_user_model()
        for c in "ABCDE":
            for r in range(1, 6): Location.objects.get_or_create(code=f"{c}{r}", defaults={"is_transfer": c + str(r) == "A1"})
        for name, pw, role in [("admin", "Admin#12345", "admin"), ("auditor", "Auditor#12345", "auditor"), ("tech", "Tech#12345", "technician")]:
            u, new = U.objects.get_or_create(username=name, defaults={"is_superuser": role == "admin", "is_staff": role == "admin"})
            if new: u.set_password(pw); u.save()
            Profile.objects.get_or_create(user=u, defaults={"role": role})
        Shuttle.objects.get_or_create(identifier="SHUTTLE-01", defaults={"status": "Idle", "battery": 87})
        rng = random.Random(42)
        if not Pallet.objects.exists():
            for i, code in enumerate(rng.sample([l.code for l in Location.objects.filter(is_transfer=False)], 9), 1):
                p = Pallet.objects.create(number=f"P{1000+i}", barcode=f"{5000000000+rng.randrange(10**6):010d}", item=rng.choice(ITEMS),
                                          quantity=rng.randint(10, 500), location_id=code, loaded_by="tech")
                Movement.objects.create(action="load", pallet_number=p.number, barcode=p.barcode, item=p.item, quantity=p.quantity, location=code, user="tech")
        today, occ = timezone.now().date(), 8
        for i in range(6, 0, -1):  # past 6 days; today is computed live
            occ = max(0, min(24, occ + rng.randint(-3, 4)))
            Snapshot.objects.update_or_create(date=today - timedelta(days=i), defaults={"occupied": occ})
        self.stdout.write("Seeded. Logins: admin/Admin#12345, auditor/Auditor#12345, tech/Tech#12345")
