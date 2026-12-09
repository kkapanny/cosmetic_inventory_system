def can_manage_any_product(user, action_permission: str) -> bool:
    return user.is_authenticated and user.has_perms(
        ("products.manage_any_product", action_permission)
    )
