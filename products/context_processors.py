from .models import Product


def inventory_context(request) -> dict[str, object]:
    site_name = "Cosmetic Inventory System"
    return {
        "site_name": site_name,
        "inventory_site_name": site_name,
        "inventory_products_count": Product.objects.count(),
    }
