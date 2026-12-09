from django.contrib.auth import get_user_model

from users.forms import CustomUserCreationForm, UserProfileForm


def test_registration_form_normalizes_name_email_and_hashes_password() -> None:
    form = CustomUserCreationForm(
        {
            "username": "new-fixture-user",
            "name": "  Новое   имя  ",
            "email": "NEW@EXAMPLE.COM",
            "password1": "Strong-test-password-123",
            "password2": "Strong-test-password-123",
        }
    )

    assert form.is_valid(), form.errors
    created = form.save()
    saved = get_user_model().objects.get(pk=created.pk)
    assert saved.name == "Новое имя"
    assert saved.email == "new@example.com"
    assert saved.check_password("Strong-test-password-123")
    assert saved.password != "Strong-test-password-123"


def test_profile_form_accepts_own_email_with_different_case(user) -> None:
    form = UserProfileForm(
        {"name": "  Новое   имя  ", "email": "OWNER@EXAMPLE.COM"},
        instance=user,
    )

    assert form.is_valid(), form.errors
    form.save()
    user.refresh_from_db()
    assert user.name == "Новое имя"
    assert user.email == "owner@example.com"
