import os
from django.core.wsgi import get_wsgi_application
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "wms.settings")
application = get_wsgi_application()
app = application

if os.environ.get("AUTO_SETUP") == "1":  # creates tables + sample data (safe to repeat)
    from django.core.management import call_command
    call_command("migrate", interactive=False)
    call_command("seed")
