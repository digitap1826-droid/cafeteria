from django.contrib import admin
from django import forms
from django.utils.html import format_html
from .models import *
from .views import log
import io, base64
from PIL import Image

admin.site.site_header = "Indian Coffee House"
admin.site.site_url = "/admin/"


class Photo(forms.ModelForm):
    upload = forms.ImageField(required=False, help_text="JPEG, PNG or WebP under 3 MB")

    def clean_upload(self):
        f = self.cleaned_data["upload"]
        if f:
            if f.size > 3000000 or f.image.width * f.image.height > 12000000:
                raise forms.ValidationError("Image too large")
            im = Image.open(f).convert("RGB")
            im.thumbnail((800, 800))
            buf = io.BytesIO()
            im.save(buf, "WEBP")
            setattr(
                self.instance,
                "photo" if isinstance(self.instance, Item) else "logo",
                "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode(),
            )
        return f


class ItemForm(Photo):
    version = forms.CharField(widget=forms.HiddenInput, required=False)

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        if self.instance.pk:
            self.initial["version"] = self.instance.updated.isoformat()

    def clean(self):
        d = super().clean()
        if self.instance.pk and Item.objects.select_for_update().get(
            pk=self.instance.pk
        ).updated.isoformat() != d.get("version"):
            raise forms.ValidationError("Stock or menu changed. Reload before editing.")
        return d


class Safe(admin.ModelAdmin):
    def has_delete_permission(self, *a, **k):
        return False


@admin.register(Item)
class Menu(Safe):
    form = ItemForm
    list_display = [
        "name",
        "category",
        "price",
        "stock",
        "quantity",
        "track",
        "threshold",
        "updated",
        "enabled",
    ]
    list_filter = ["category", "enabled", "track", "available"]
    search_fields = ["name"]
    actions = ["enable", "disable", "restock"]

    def save_model(self, r, obj, form, change):
        super().save_model(r, obj, form, change)
        log(r.user.username, f"{obj.name} · quantity {obj.quantity} · {obj.stock}", obj)

    def batch(self, r, q, enabled, extra=0):
        from django.db import transaction

        with transaction.atomic():
            for i in q.select_for_update().order_by("pk"):
                i.available = enabled
                i.quantity += extra
                self.save_model(r, i, None, True)

    @admin.action(description="Mark available")
    def enable(self, r, q):
        self.batch(r, q, True)

    @admin.action(description="Mark unavailable")
    def disable(self, r, q):
        self.batch(r, q, False)

    @admin.action(description="Restock 10 each")
    def restock(self, r, q):
        self.batch(r, q, True, 10)


@admin.register(Cafe)
class Settings(Safe):
    form = Photo

    def has_add_permission(self, r):
        return False


class TableForm(forms.ModelForm):
    def clean(self):
        d = super().clean()
        if self.instance.pk:
            Table.objects.select_for_update().get(pk=self.instance.pk)
            if self.instance.visit_set.filter(active=True).exists() and set(
                self.changed_data
            ) & {"enabled", "number"}:
                raise forms.ValidationError("Close table first")
        return d


@admin.register(Table)
class Floor(Safe):
    form = TableForm
    list_display = ["number", "seats", "enabled", "qr"]

    def qr(self, t):
        return format_html(
            '<a download="Table-{}.png" href="/qr/table/{}/">Download QR</a>',
            t.number,
            t.pk,
        )


admin.site.register(Category, Safe)


@admin.register(Event)
class History(Safe):
    list_display = ["created", "actor", "message", "item"]
    search_fields = ["message", "actor"]

    def has_add_permission(self, *a):
        return False

    def has_change_permission(self, *a):
        return False
