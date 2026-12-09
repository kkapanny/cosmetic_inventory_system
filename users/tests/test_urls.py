import pytest
from django.urls import resolve, reverse


@pytest.mark.parametrize(
    ("name", "path"),
    [
        ("users:register", "/users/register/"),
        ("users:register_done", "/users/register-done/"),
        ("users:login", "/users/login/"),
        ("users:logout", "/users/logout/"),
        ("users:profile", "/users/profile/"),
        ("users:password_change", "/users/password-change/"),
        ("users:password_reset", "/users/password-reset/"),
    ],
)
def test_user_routes_have_stable_names_and_paths(name, path) -> None:
    assert reverse(name) == path
    assert resolve(path).view_name == name
