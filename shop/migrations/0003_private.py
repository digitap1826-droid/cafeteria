from django.db import migrations


def protect(apps, editor):
    if editor.connection.vendor == "postgresql":
        editor.execute(
            """DO $$
  DECLARE t record;
  BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='coffee' LOOP
      EXECUTE format('ALTER TABLE coffee.%I ENABLE ROW LEVEL SECURITY', t.tablename);
      EXECUTE format('REVOKE ALL ON TABLE coffee.%I FROM PUBLIC', t.tablename);
    END LOOP;
  END $$;""",
            params=None,
        )


class Migration(migrations.Migration):
    dependencies = [("shop", "0002_seed")]
    operations = [migrations.RunPython(protect)]
