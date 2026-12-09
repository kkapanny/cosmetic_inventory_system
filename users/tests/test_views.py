from django.contrib.auth import get_user_model
from django.urls import reverse


def test_user_can_register_login_edit_profile_and_logout(
    client, another_user
) -> None:
    client.defaults["HTTP_HOST"] = "localhost"
    registration = client.post(
        reverse("users:register"),
        {
            "username": "new-flow-user",
            "name": "Новый пользователь",
            "email": "new-flow@example.com",
            "password1": "Strong-flow-password-123",
            "password2": "Strong-flow-password-123",
        },
    )
    created = get_user_model().objects.get(username="new-flow-user")
    assert registration.status_code == 302
    assert registration.url == reverse("users:register_done")
    assert "_auth_user_id" not in client.session

    login = client.post(
        reverse("users:login"),
        {"username": created.username, "password": "Strong-flow-password-123"},
    )
    assert login.status_code == 302
    assert str(client.session["_auth_user_id"]) == str(created.pk)

    changed = client.post(
        reverse("users:profile"),
        {"name": "Изменённое имя", "email": "changed-flow@example.com"},
    )
    assert changed.status_code == 302
    created.refresh_from_db()
    another_user.refresh_from_db()
    assert created.name == "Изменённое имя"
    assert created.email == "changed-flow@example.com"
    assert another_user.email == "other@example.com"

    logout = client.post(reverse("users:logout"))
    assert logout.status_code == 302
    assert "_auth_user_id" not in client.session
    profile = client.get(reverse("users:profile"))
    assert profile.status_code == 302
    assert profile.url == (
        f"{reverse('users:login')}?next={reverse('users:profile')}"
    )
