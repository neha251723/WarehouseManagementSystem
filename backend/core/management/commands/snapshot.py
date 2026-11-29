from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import Pallet, Snapshot

class Command(BaseCommand):
    help = "Record today's end-of-day occupancy. Run daily at 23:59 UTC via cron."
    def handle(self, *a, **o):
        Snapshot.objects.update_or_create(date=timezone.now().date(), defaults={"occupied": Pallet.objects.count()})
