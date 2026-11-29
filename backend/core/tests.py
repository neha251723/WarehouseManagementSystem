from django.core.management import call_command
from rest_framework.test import APITestCase
from core.models import Pallet

class WmsTests(APITestCase):
    def setUp(self):
        call_command("seed", verbosity=0)
        self.tok = {u: self.client.post("/api/auth/login", {"username": u, "password": p}).data["token"]
                    for u, p in [("admin", "Admin#12345"), ("auditor", "Auditor#12345"), ("tech", "Tech#12345")]}
    def as_(self, u): self.client.credentials(HTTP_AUTHORIZATION="Token " + self.tok[u])
    def body(self, **k): return {"number": "PX1", "barcode": "BC1", "item": "Thing", "quantity": 3, "location": "E5", **k}
    def free(self): return next(f"{c}{r}" for c in "BCDE" for r in range(1, 6) if not Pallet.objects.filter(location_id=f"{c}{r}").exists())
    def test_roles(self):
        self.as_("auditor"); self.assertEqual(self.client.post("/api/pallets/load", self.body()).status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard").status_code, 200)
        self.as_("tech"); self.assertEqual(self.client.get("/api/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/api/users").status_code, 403)
    def test_load_unload_and_conflicts(self):
        self.as_("tech"); loc = self.free()
        self.assertEqual(self.client.post("/api/pallets/load", self.body(location=loc)).status_code, 201)
        self.assertEqual(self.client.post("/api/pallets/load", self.body(number="PX2", barcode="B2", location=loc)).status_code, 409)
        self.assertEqual(self.client.post("/api/pallets/load", self.body(location="A1")).status_code, 400)
        self.assertEqual(self.client.post(f"/api/locations/{loc}/unload").status_code, 200)
        self.assertEqual(self.client.post(f"/api/locations/{loc}/unload").status_code, 409)
    def test_admin_users(self):
        self.as_("admin")
        r = self.client.post("/api/users", {"username": "newtech", "password": "Str0ng#Pass99", "role": "technician"}); self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.delete(f"/api/users/{r.data['id']}").status_code, 204)
