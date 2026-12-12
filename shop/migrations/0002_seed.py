from django.db import migrations

rows = [
    ("South Indian", "Upma", 88, "", True),
    ("South Indian", "Sambar Extra", 32, "", True),
    ("Cutlets and Snacks", "Vegetable Cutlet", 68, "per piece", True),
    ("Cutlets and Snacks", "Mutton Cutlet", 105, "per piece", False),
    ("Cutlets and Snacks", "Palak Pakora", 82, "per plate", True),
    ("Cutlets and Snacks", "Paneer Pakora", 108, "per plate", True),
    ("Cutlets and Snacks", "Finger Chips", 60, "per plate", True),
    ("Sandwiches", "Veg. Sandwich", 86, "per plate", True),
    ("Sandwiches", "Egg Sandwich", 90, "per plate", False),
    ("Sandwiches", "Cheese Sandwich", 122, "per plate", True),
    ("Sandwiches", "Veg. Grill Sandwich", 105, "", True),
    ("Sandwiches", "Veg. Cheese Sandwich", 136, "", True),
    ("Sandwiches", "Aloo Mix Grill Sandwich", 95, "", True),
    ("Bread and Toast", "Plain Bread Slice", 13, "per piece", True),
    ("Bread and Toast", "Bread Butter Toast", 54, "2 pieces", True),
    ("Bread and Toast", "Bread Butter", 44, "2 pieces", True),
    ("Bread and Toast", "Bread Jam", 46, "2 pieces", True),
    ("Bread and Toast", "Bread Toast with Jam", 56, "2 pieces", True),
    ("Bread and Toast", "Cheese Toast", 102, "per plate", True),
    ("Bread and Toast", "French Toast", 90, "1 egg", False),
    ("Eggs and Omelettes", "Egg Omelette", 50, "1 egg", False),
    ("Eggs and Omelettes", "Cheese Omelette", 135, "2 eggs", False),
    ("Eggs and Omelettes", "Tomato Omelette", 115, "2 eggs", False),
    ("Eggs and Omelettes", "Keema Omelette", 185, "2 eggs", False),
    ("Eggs and Omelettes", "Egg Scrambled", 110, "2 eggs", False),
    ("Burgers", "Veg. Burger", 75, "", True),
    ("Burgers", "Mutton Hum Burger", 95, "", False),
    ("Chowmein", "Veg. Chowmein", 94, "per plate", True),
    ("Chowmein", "Egg Chowmein", 115, "per plate", False),
    ("Chowmein", "Keema Chowmein", 185, "per plate", False),
    ("Biryani", "Veg. Biryani", 168, "per plate", True),
    ("Biryani", "Rice Mutton Biryani Curry Curd", 263, "", False),
    ("Biryani", "Egg Biryani", 180, "per plate", False),
    ("Extras", "Butter Extra", 46, "", True),
    ("Extras", "Curd", 35, "", True),
]


def seed(apps, schema_editor):
    get = lambda n: apps.get_model("shop", n)
    get("Cafe").objects.create()
    for i, (cat, name, price, portion, veg) in enumerate(rows, 33):
        category, _ = get("Category").objects.get_or_create(name=cat)
        get("Item").objects.create(
            category=category,
            name=name,
            price=price,
            portion=portion,
            veg=veg,
            photo="/static/" + str(category.pk) + ".webp",
        )
    for role in ["Manager", "Kitchen", "Cashier"]:
        group = apps.get_model("auth", "Group").objects.create(name=role)
        if role == "Manager":
            group.permissions.set(
                apps.get_model("auth", "Permission").objects.filter(
                    content_type__app_label="shop",
                    content_type__model__in=["item", "category", "table", "event"],
                    codename__regex="^(view|change|add)_",
                )
            )


class Migration(migrations.Migration):
    dependencies = [
        ("shop", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(seed)]
