from django.contrib.auth import get_user_model


def test_user_display_name_falls_back_to_username(user) -> None:
    assert get_user_model().objects.get(pk=user.pk).name == "Владелец"
    assert str(user) == "Владелец"

    user.name = ""
    user.save(update_fields=["name"])

    assert str(get_user_model().objects.get(pk=user.pk)) == user.username
