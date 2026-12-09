from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from users.admin import CustomUserAdmin
from users.models import User


def test_custom_user_model_is_registered_in_admin() -> None:
    assert get_user_model() is User
    assert User._meta.db_table == "auth_user"
    assert isinstance(admin.site._registry[User], CustomUserAdmin)
    assert isinstance(admin.site._registry[User], UserAdmin)
    assert "name" in admin.site._registry[User].fieldsets[-1][1]["fields"]


def test_custom_user_supports_django_authentication() -> None:
    user = User.objects.create_user(
        username="pr14-user",
        email="user@example.com",
        name="Тестовый пользователь",
        password="safe-test-password",
    )
    try:
        assert str(user) == "Тестовый пользователь"
        assert user.check_password("safe-test-password")
        assert user.password != "safe-test-password"
    finally:
        user.delete()
