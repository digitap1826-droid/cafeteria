from django.db import models as m
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.contrib.auth.models import User
import uuid

S = lambda default="": m.CharField(max_length=300, default=default, blank=True)
N = lambda n=0, limit=1000000: m.PositiveIntegerField(
    default=n, validators=[MaxValueValidator(limit)]
)
B = lambda b=True: m.BooleanField(default=b)
F = lambda model: m.ForeignKey(model, on_delete=m.PROTECT)


class Base(m.Model):
    created = m.DateTimeField(auto_now_add=True)
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    def __str__(self):
        return str(getattr(self, "name", self.pk))


class Cafe(Base):
    name = S("Indian Coffee House")
    logo = m.TextField(blank=True, editable=False)
    address = S()
    contact = S()
    hours = S()
    welcome = S("Welcome to")
    thanks = S(
        "Good food, great moments. Thank you for choosing Indian Coffee House. Sit back, relax, and let us take care of the rest."
    )
    gst = N(5, 100)
    discount = N(0, 99)
    offer = S()
    minutes = N(15, 240)
    cash = B()
    upi = B()
    payee = m.CharField(
        max_length=100,
        default="jhashantanu1811@okhdfcbank",
        validators=[RegexValidator(r"^[\w.-]+@[\w.-]+$")],
    )
    require_qr = B(False)
    paused = B(False)
    closed = B(False)
    sound = B()


class Category(Base):
    name = m.CharField(max_length=80, unique=True)


class Item(Base):
    category = F(Category)
    name = m.CharField(max_length=100)
    price = m.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(100000)]
    )
    portion = S()
    description = S()
    allergens = S()
    options = S()
    photo = m.TextField(blank=True, editable=False)
    veg = B()
    bestseller = B(False)
    recommended = B(False)
    minutes = N(0, 240)
    enabled = B()
    available = B()
    track = B(False)
    quantity = N()
    threshold = N(5)

    @property
    def stock(self):
        return (
            "Out of stock"
            if not self.available or self.track and not self.quantity
            else (
                "Low stock"
                if self.track and self.quantity <= self.threshold
                else "In stock"
            )
        )


class Table(Base):
    number = m.PositiveIntegerField(unique=True, validators=[MinValueValidator(1)])
    seats = N(4)
    code = m.UUIDField(default=uuid.uuid4, editable=False)
    enabled = B()

    def __str__(self):
        return str(self.number)


class Visit(Base):
    table = F(Table)
    name = S()
    mobile = S()
    guests = N()
    active = B()


class Order(Base):
    visit = F(Visit)
    token = m.UUIDField(unique=True)
    status = m.CharField(max_length=24, default="Placed", db_index=True)
    subtotal = N()
    gst = N()
    discount = N()
    total = N()
    minutes = N()
    note = S()
    table_number = N()


class Line(Base):
    order = F(Order)
    item = F(Item)
    name = S()
    category = S()
    price = N()
    count = N()
    option = S()
    reserved = B()


class Payment(Base):
    order = m.OneToOneField(Order, on_delete=m.PROTECT)
    method = S()
    status = S("Pending")
    ref = S()
    verified_ref = m.CharField(max_length=60, null=True, unique=True)
    payee = S()
    paid_at = m.DateTimeField(null=True)
    refunded_at = m.DateTimeField(null=True)


class Request(Base):
    visit = F(Visit)
    kind = S()
    state = S("New")


class Feedback(Base):
    visit = m.OneToOneField(Visit, on_delete=m.PROTECT)
    stars = N(5, 5)
    comment = S()


class Event(Base):
    actor = S()
    message = S()
    item = m.ForeignKey(Item, null=True, on_delete=m.PROTECT)


class GatewayEvent(Base):
    event_id = m.CharField(max_length=120, unique=True)
    payment = F(Payment)
