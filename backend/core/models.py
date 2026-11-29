from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

ROLES = [("admin", "Admin"), ("auditor", "Auditor"), ("technician", "Technician")]

class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=12, choices=ROLES)

class Location(models.Model):
    code = models.CharField(max_length=2, primary_key=True)  # e.g. "B2"
    is_transfer = models.BooleanField(default=False)          # True only for A1

class Pallet(models.Model):
    """A pallet currently IN stock. Unloading deletes the row (history lives in Movement)."""
    number = models.CharField(max_length=40, unique=True)
    barcode = models.CharField(max_length=64, unique=True)
    item = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    location = models.OneToOneField(Location, on_delete=models.PROTECT, related_name="pallet")  # 1 pallet/location, DB-enforced
    loaded_at = models.DateTimeField(auto_now_add=True)
    loaded_by = models.CharField(max_length=150, blank=True)

class Movement(models.Model):
    action = models.CharField(max_length=6)  # load / unload
    pallet_number = models.CharField(max_length=40)
    barcode = models.CharField(max_length=64)
    item = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField()
    location = models.CharField(max_length=2)
    user = models.CharField(max_length=150)
    at = models.DateTimeField(auto_now_add=True)

class Shuttle(models.Model):
    identifier = models.CharField(max_length=40)
    status = models.CharField(max_length=40)
    battery = models.PositiveSmallIntegerField()

class Snapshot(models.Model):
    """End-of-day occupied count for a past day."""
    date = models.DateField(unique=True)
    occupied = models.PositiveSmallIntegerField()
