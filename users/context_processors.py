from products.permissions import can_manage_any_product


def navigation_context(request) -> dict[str, bool]:
    return {
        "is_manager": can_manage_any_product(
            request.user, "products.change_product"
        ),
    }
