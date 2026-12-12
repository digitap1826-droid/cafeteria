from django.core.exceptions import ValidationError
from .models import *
from django.http import JsonResponse, HttpResponse, Http404
from django.shortcuts import render, redirect
from django.views.decorators.csrf import ensure_csrf_cookie
from django.db import transaction, IntegrityError
from django.utils import timezone
from django.core.cache import cache
from django.core.exceptions import ObjectDoesNotExist
from urllib.parse import urlencode, quote
import json, re, qrcode, unicodedata


class Headers:
    def __init__(self, get_response):
        self.next = get_response

    def __call__(self, r):
        resp = self.next(r)
        resp["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        resp["Cache-Control"] = "private, no-store"
        return resp


def role(r):
    u = r.user
    if not u.is_active or not u.is_staff:
        return ""
    return (
        "Owner"
        if u.is_superuser
        else u.groups.filter(name__in=["Kitchen", "Manager", "Cashier"])
        .values_list("name", flat=True)
        .first()
        or ""
    )


@ensure_csrf_cookie
def home(r, staff=False):
    if staff and not role(r):
        return redirect("/manage/login/?next=/admin/")
    return render(r, "index.html", {"staff": staff})


def visit(r):
    return Visit.objects.filter(pk=r.session.get("visit"), active=True).first()


def uri(o, cafe=None):
    return "upi://pay?" + urlencode(
        dict(
            pa=o.payment.payee,
            pn=cafe or Cafe.objects.get().name,
            tr="ICH" + o.token.hex,
            am="%.2f" % (o.total / 100),
            cu="INR",
        ),
        quote_via=quote,
    )


def qr(r, kind, pk):
    if kind == "table" and role(r) in ["Manager", "Owner"]:
        t = Table.objects.get(pk=pk)
        s = r.build_absolute_uri("/?table=" + str(t.code))
    elif kind == "pay" and (v := visit(r)):
        s = uri(
            Order.objects.get(
                pk=pk, visit=v, payment__method="UPI", payment__status="Pending"
            )
        )
    else:
        raise Http404
    res = HttpResponse(content_type="image/png")
    qrcode.make(s).save(res, "PNG")
    return res


def check(ok, msg="Invalid request"):
    if not ok:
        raise ValueError(msg)


def clean(x, n=240):
    check(isinstance(x, str) and len(x) <= n, "Check text length")
    return x.strip()


def num(x, maxval=999999):
    n = int(x)
    check(0 < n <= maxval, "Check quantity or number")
    return n


def log(actor, msg, item=None):
    Event.objects.create(actor=actor, message=msg, item=item)


def stock(i, n, why):
    check(i.quantity + n >= 0, "Stock changed. Review your cart.")
    i.quantity += n
    i.save(update_fields=["quantity", "updated"])
    log("System", f"{why} · {i.name} {n:+} → {i.quantity}", i)


dead = ["Cancelled", "Rejected"]


@transaction.atomic
def mutate(r, d, a):
    c = Cafe.objects.select_for_update().get()
    v = visit(r)
    op = d["op"]
    if op == "join":
        check(not v, "Already seated")
        check(not c.closed, "Café closed")
        name = clean(d["name"], 60)
        check(
            all(
                part
                and part[0].isalpha()
                and all(
                    ch.isalpha() or unicodedata.category(ch).startswith("M")
                    for ch in part
                )
                for part in re.split("[ ’’-]", name.replace(chr(39), "’"))
            )
            and not re.search(
                r"fuck|shit|bitch|porn|chutiya|madarchod|sex", name, re.I
            ),
            "Please enter a valid name",
        )
        mobile = clean(d["mobile"])
        check(
            re.fullmatch("[6-9][0-9]{9}", mobile),
            "Enter a 10-digit Indian mobile number",
        )
        t = Table.objects.select_for_update().get(enabled=True, number=num(d["table"]))
        check(not c.require_qr or d.get("code"), "Scan the QR at your table")
        check(not d.get("code") or str(t.code) == d["code"], "Scan your table again")
        v = Visit.objects.create(
            table=t, name=name, mobile=mobile, guests=num(d.get("guests") or 1, 100)
        )
        r.session.cycle_key()
        r.session["visit"] = v.pk
        return
    if op in ["order", "reference", "request", "feedback"]:
        check(v, "Session closed")
        if op == "order":
            check(isinstance(d["token"], str))
            key = uuid.UUID(d["token"])
            if Order.objects.filter(visit=v, token=key).exists():
                return
            check(not c.paused and not c.closed, "Ordering paused")
            method = d["method"]
            check(
                method == "Cash" and c.cash or method == "UPI" and c.upi,
                "Choose an available payment method",
            )
            check(0 < len(d["lines"]) <= 60)
            o = Order.objects.create(
                visit=v,
                token=key,
                note=clean(d["note"]),
                minutes=c.minutes,
                table_number=v.table.number,
                gst=c.gst,
                discount=c.discount,
            )
            for l in d["lines"]:
                i = Item.objects.select_for_update().get(pk=num(l["id"]), enabled=True)
                count = num(l["count"], 30)
                check(
                    i.available and i.price == l["price"],
                    "Menu changed. Review your cart.",
                )
                opt = clean(l["option"])
                check(not opt or opt in [x.strip() for x in i.options.split(",")])
                if i.track:
                    stock(i, -count, f"Order #{o.pk}")
                Line.objects.create(
                    order=o,
                    item=i,
                    name=i.name,
                    category=i.category.name,
                    price=i.price,
                    count=count,
                    option=opt,
                    reserved=i.track,
                )
                o.subtotal += count * i.price * 100
                o.minutes = max(i.minutes, o.minutes)
            o.total = (o.subtotal * (100 - c.discount) * (100 + c.gst) + 5000) // 10000
            check(
                0 < o.total <= 100000000 and o.total == d["total"],
                "Total changed. Please review.",
            )
            o.save()
            Payment.objects.create(order=o, method=method, payee=c.payee)
            log("Guest", f"New order #{o.pk} · Table {v.table}")
        elif op == "reference":
            p = Payment.objects.get(
                order_id=d["id"], order__visit=v, method="UPI", status="Pending"
            )
            ref = clean(d["ref"]).upper()
            check(
                re.fullmatch("[A-Z0-9]{8,35}", ref),
                "Enter the bank transaction reference",
            )
            p.ref = ref
            p.save()
            log("Guest", f"UPI reference received #{p.order_id}")
        elif op == "feedback":
            check(v.order_set.filter(status="Served").exists())
            Feedback.objects.create(
                visit=v, stars=num(d["stars"], 5), comment=clean(d["comment"])
            )
        else:
            kind = d["kind"]
            check(kind in ["Water", "Waiter", "Bill"])
            check(
                not v.request_set.filter(kind=kind).exclude(state="Done").exists(),
                "Already requested",
            )
            Request.objects.create(visit=v, kind=kind)
            log("Guest", f"{kind} · Table {v.table}")
        return
    check(a, "Sign in")
    boss = a in ["Manager", "Owner"]
    actor = r.user.username
    pk = num(d["id"])
    if op == "service":
        check(a != "Kitchen")
        req = Request.objects.get(pk=pk)
        req.state = "Acknowledged" if req.state == "New" else "Done"
        req.save()
    elif op == "close":
        check(a != "Kitchen")
        vs = Visit.objects.filter(active=True, table_id=pk)
        check(
            not Order.objects.filter(visit__in=vs)
            .exclude(
                status__in=dead + ["Served"],
                payment__status__in=["Paid", "Refunded", "Cancelled"],
            )
            .exists(),
            "Finish orders and settle payments first",
        )
        Request.objects.filter(visit__in=vs).update(state="Done")
        vs.update(active=False)
    else:
        o = Order.objects.get(pk=pk)
        p = o.payment
        if op in ["Paid", "Refunded", "Failed", "Retry"]:
            check(a != "Kitchen")
            if op == "Paid":
                check(p.status == "Pending" and o.status not in dead)
                if p.method == "UPI":
                    p.verified_ref = clean(d["ref"]).upper()
                    check(
                        re.fullmatch("[A-Z0-9]{8,35}", p.verified_ref),
                        "Check bank reference",
                    )
                p.paid_at = timezone.now()
            elif op == "Refunded":
                check(boss and p.status == "Paid")
                p.refunded_at = timezone.now()
            else:
                check((p.status, op) in [("Failed", "Retry"), ("Pending", "Failed")])
            p.status = "Pending" if op == "Retry" else op
            p.save()
        else:
            if op in dead:
                check(
                    a != "Kitchen"
                    and o.status not in dead + ["Served"]
                    and (op != "Rejected" or o.status == "Placed")
                )
                if p.status == "Paid":
                    raise ValueError("Record refund first")
                if p.status != "Refunded":
                    p.status = "Cancelled"
                    p.save()
                if o.status in ["Placed", "Accepted"]:
                    for l in o.line_set.filter(reserved=True):
                        stock(
                            Item.objects.select_for_update().get(pk=l.item_id),
                            l.count,
                            f"Restore #{pk}",
                        )
            else:
                check(
                    dict(
                        Placed="Accepted",
                        Accepted="Preparing",
                        Preparing="Ready",
                        Ready="Served",
                    ).get(o.status)
                    == op
                )
                check(
                    boss
                    or op
                    in (
                        ["Preparing", "Ready"]
                        if a == "Kitchen"
                        else ["Accepted", "Served"]
                    )
                )
            o.status = op
            o.save()
    log(actor, f"{op} · {pk}")


def state(r, a):
    c = Cafe.objects.values().get()
    c.pop("payee")
    c.pop("id")
    data = dict(c=c, role=a)
    v = None if a else visit(r)
    if not a:
        data["tables"] = list(
            Table.objects.filter(enabled=True).values_list("number", flat=True)
        )
        data["selected"] = next(
            (
                t.number
                for t in Table.objects.filter(enabled=True)
                if str(t.code) == r.GET.get("table")
            ),
            None,
        )
        if not v:
            return data
        data.update(
            visit=v.pk,
            name=v.name,
            table=v.table.number,
            rated=Feedback.objects.filter(visit=v).exists(),
        )
        data["items"] = [
            dict(
                id=i.pk,
                name=i.name,
                price=i.price,
                category=i.category.name,
                portion=i.portion,
                description=i.description,
                allergens=i.allergens,
                options=i.options,
                photo=(
                    f"/photo/{i.pk}/?v={int(i.updated.timestamp())}"
                    if i.photo.startswith("data:")
                    else i.photo
                ),
                veg=i.veg,
                best=i.bestseller,
                chef=i.recommended,
                stock=i.stock,
            )
            for i in Item.objects.filter(enabled=True)
            .select_related("category")
            .order_by("category_id", "pk")
        ]
    elif a != "Kitchen":
        data["tables"] = [
            dict(
                id=t.pk,
                number=t.number,
                seats=t.seats,
                visits=list(
                    t.visit_set.filter(active=True).values_list("pk", flat=True)
                ),
            )
            for t in Table.objects.filter(enabled=True)
        ]
        data["events"] = list(
            Event.objects.order_by("-pk").values("id", "message", "created")[:50]
        )
        if a != "Cashier":
            data["feedback"] = list(
                Feedback.objects.order_by("-pk").values("stars", "comment", "created")
            )
            data["stock"] = [i.stock for i in Item.objects.filter(enabled=True)]
    if a != "Kitchen":
        qs = Request.objects.exclude(state="Done")
        if v:
            qs = qs.filter(visit=v)
        data["requests"] = [
            dict(id=x.pk, kind=x.kind, state=x.state, table=x.visit.table.number)
            for x in qs.select_related("visit__table")
        ]
    orders = (
        Order.objects.select_related("visit", "payment")
        .prefetch_related("line_set")
        .order_by("-pk")
    )
    if v:
        orders = orders.filter(visit=v)
    if a == "Kitchen":
        orders = orders.exclude(status__in=dead + ["Served"])
    data["orders"] = []
    for o in orders:
        row = dict(
            id=o.pk,
            table=o.table_number,
            status=o.status,
            note=o.note,
            minutes=o.minutes,
            time=o.created,
            lines=[
                dict(
                    name=l.name,
                    count=l.count,
                    option=l.option,
                    category=l.category,
                    price=l.price if a != "Kitchen" else None,
                )
                for l in o.line_set.all()
            ],
        )
        if a != "Kitchen":
            p = o.payment
            row.update(
                token=str(o.token) if v else None,
                visit=o.visit_id,
                name=o.visit.name,
                mobile=o.visit.mobile if a in ["Owner", "Manager"] else "",
                subtotal=o.subtotal,
                total=o.total,
                discount=o.discount,
                gst=o.gst,
                method=p.method,
                pay=p.status,
                ref=p.verified_ref or p.ref,
                paid=p.paid_at,
                refund=p.refunded_at,
                uri=(
                    uri(o, c["name"])
                    if v and p.method == "UPI" and p.status == "Pending"
                    else ""
                ),
            )
        data["orders"].append(row)
    return data


def api(r, staff=False):
    a = role(r) if staff else ""
    if staff and not a:
        return JsonResponse({"error": "Sign in again"}, status=403)
    try:
        if r.method == "POST":
            k = (
                "limit:"
                + r.META.get("REMOTE_ADDR", "")
                + ":"
                + str(int(timezone.now().timestamp()) // 60)
            )
            cache.add(k, 0, 65)
            check(cache.incr(k) < (300 if staff else 90), "Please slow down")
            check(len(r.body) < 50000)
            payload = json.loads(r.body)
            check(isinstance(payload, dict))
            mutate(r, payload, a)
        return JsonResponse(state(r, a))
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        ObjectDoesNotExist,
        IntegrityError,
        OverflowError,
    ) as e:
        return JsonResponse(
            {
                "error": (
                    str(e)
                    if type(e) == ValueError
                    and len(e.args) == 1
                    and not any(x in str(e) for x in ["literal", "UUID"])
                    else "Check details or refresh. Duplicate entries are blocked."
                )
            },
            status=400,
        )


from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
import hmac, hashlib, os, time


@csrf_exempt
@require_POST
@transaction.atomic
def webhook(r):
    secret = os.getenv("PAYMENT_WEBHOOK_SECRET", "")
    ts = r.headers.get("X-Timestamp", "")
    if (
        len(secret) < 32
        or not ts.isascii()
        or not ts.isdigit()
        or len(ts) > 12
        or abs(int(ts) - time.time()) > 300
        or len(r.body) > 4096
    ):
        return HttpResponse(status=403)
    expected = hmac.new(
        secret.encode(), ts.encode() + b"." + r.body, hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(
        expected.encode(), r.headers.get("X-Signature", "").encode()
    ):
        return HttpResponse(status=403)
    try:
        d = json.loads(r.body)
        check(d["status"] == "captured" and d["currency"] == "INR")
        check(
            re.fullmatch("[A-Z0-9]{8,35}", d["reference"])
            and re.fullmatch("[a-zA-Z0-9_-]{1,120}", d["event"])
        )
        Cafe.objects.select_for_update().get()
        o = Order.objects.get(token=d["token"])
        p = o.payment
        check(p.method == "UPI" and p.payee == d["payee"] and o.total == d["paise"])
        if GatewayEvent.objects.filter(event_id=d["event"], payment=p).exists():
            return HttpResponse(status=200)
        check(p.status == "Pending" and o.status not in dead)
        GatewayEvent.objects.create(event_id=d["event"], payment=p)
        p.status = "Paid"
        p.verified_ref = d["reference"]
        p.paid_at = timezone.now()
        p.save()
        log("Gateway", f"Paid · {o.pk}")
        return HttpResponse(status=200)
    except (
        AttributeError,
        KeyError,
        ValueError,
        TypeError,
        ObjectDoesNotExist,
        IntegrityError,
        ValidationError,
    ):
        transaction.set_rollback(True)
        return HttpResponse(status=400)


def photo(r, pk):
    import base64

    value = (
        Item.objects.filter(pk=pk, enabled=True).values_list("photo", flat=True).first()
    )
    if not value or not value.startswith("data:image/webp;base64,"):
        raise Http404
    return HttpResponse(
        base64.b64decode(value.split(",")[1]), content_type="image/webp"
    )
