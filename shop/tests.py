from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import Group
from .models import *
from unittest.mock import patch
import json, time, hmac, os


@override_settings(SECURE_SSL_REDIRECT=False, SESSION_COOKIE_SECURE=False)
class CafeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner@example.org")
        self.staff = Client()
        self.staff.force_login(self.owner)
        self.table = Table.objects.create(number=4)
        self.i = Item.objects.first()
        self.i.track = True
        self.i.quantity = 2
        self.i.save()
        self.join = dict(op="join", name="D'Souza", mobile="9876543210", table=4)
        self.assertEqual(self.api(self.join).status_code, 200)
        self.order = dict(
            op="order",
            token=str(uuid.uuid4()),
            method="UPI",
            total=9240,
            note="",
            lines=[dict(id=self.i.pk, count=1, price=88, option="")],
        )

    def api(self, data):
        return self.client.post("/api/", data, content_type="application/json")

    def action(self, op, **kw):
        return self.staff.post(
            "/staff/",
            dict(op=op, id=Order.objects.first().pk, **kw),
            content_type="application/json",
        )

    def test_seed_and_qr(self):
        self.assertEqual(Item.objects.count(), 35)
        self.assertEqual(
            self.staff.get("/qr/table/%d/" % self.table.pk).status_code, 200
        )
        self.assertEqual(self.api(self.join).status_code, 400)
        self.assertEqual(self.client.get("/staff/").status_code, 403)
        self.assertEqual(
            Client(enforce_csrf_checks=True).post("/api/", {}).status_code, 403
        )

    def test_prices(self):
        self.assertEqual(self.api(dict(self.order, total=1)).status_code, 400)
        self.assertFalse(Order.objects.exists())
        self.assertEqual(Item.objects.first().quantity, 2)

    def test_reserve(self):
        for _ in range(2):
            self.assertEqual(self.api(self.order).status_code, 200)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Item.objects.first().quantity, 1)
        self.assertEqual(self.action("Rejected").status_code, 200)
        self.assertEqual(Item.objects.first().quantity, 2)

    def test_limit(self):
        for x in range(3):
            res = self.api(dict(self.order, token=str(uuid.uuid4())))
            self.assertEqual(res.status_code, 200 if x < 2 else 400)
        self.assertEqual(Item.objects.first().quantity, 0)

    def test_roles(self):
        self.api(self.order)
        u = User.objects.create(username="cook", is_staff=True)
        u.groups.add(Group.objects.get(name="Kitchen"))
        self.staff.force_login(u)
        self.assertNotIn("mobile", self.staff.get("/staff/").json()["orders"][0])
        self.assertEqual(self.action("Paid", ref="123456789012").status_code, 400)
        self.assertEqual(self.staff.get("/manage/shop/item/").status_code, 403)

    def test_payment(self):
        self.api(self.order)
        pk = Order.objects.first().pk
        self.assertEqual(self.client.get(f"/qr/pay/{pk}/").status_code, 200)
        self.api(dict(op="reference", id=pk, ref="123456789012"))
        self.assertEqual(Payment.objects.first().status, "Pending")
        for op in ["Accepted", "Preparing", "Ready", "Served"]:
            self.assertEqual(self.action(op).status_code, 200)
        for status in [200, 400]:
            self.assertEqual(
                self.action("Paid", ref="123456789012").status_code, status
            )
        self.assertEqual(self.action("Refunded").status_code, 200)
        self.assertEqual(
            self.staff.post(
                "/staff/",
                dict(op="close", id=self.table.pk),
                content_type="application/json",
            ).status_code,
            200,
        )
        self.assertNotIn("orders", self.client.get("/api/").json())

    @patch.dict(os.environ, PAYMENT_WEBHOOK_SECRET="s" * 40)
    def test_hook(self):
        self.api(self.order)
        ts = str(int(time.time()))
        body = json.dumps(
            dict(
                status="captured",
                currency="INR",
                paise=9240,
                payee=Cafe.objects.get().payee,
                token=self.order["token"],
                reference="123456789012",
                event="event_1",
            )
        )
        signature = hmac.new(
            b"s" * 40, (ts + "." + body).encode(), "sha256"
        ).hexdigest()
        for sig, code in [("", 403), (signature, 200), (signature, 200)]:
            self.assertEqual(
                self.client.post(
                    "/webhook/",
                    body,
                    content_type="application/json",
                    headers={"X-Timestamp": ts, "X-Signature": sig},
                ).status_code,
                code,
            )
        self.assertEqual(GatewayEvent.objects.count(), 1)

    def test_management(self):
        for url in [
            "item/",
            "category/",
            "table/",
            "cafe/1/change/",
            "item/1/change/",
            "item/add/",
            "event/",
        ]:
            self.assertEqual(self.staff.get("/manage/shop/" + url).status_code, 200)
