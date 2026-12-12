from django.db import migrations
from importlib import import_module


class Migration(migrations.Migration):
    dependencies = [("shop", "0004_cafe_require_qr_alter_cafe_discount_and_more")]
    operations = [
        migrations.RunPython(import_module("shop.migrations.0003_private").protect)
    ]
