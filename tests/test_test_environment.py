from django.conf import settings
from django.db import connection

from products.models import Brand, Product


def test_sample_inventory_uses_a_separate_test_database() -> None:
    assert connection.settings_dict["NAME"] != settings.BASE_DIR / "db.sqlite3"
    assert Brand.objects.filter(name="Maybelline").exists()
    assert Product.objects.exists()
