from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandError

from products.models import Product


class Command(BaseCommand):
    help = "Создать группу менеджеров инвентаря и назначить ей разрешения."

    def handle(self, *args, **options):
        codenames = {
            "view_product",
            "change_product",
            "delete_product",
            "manage_any_product",
        }
        content_type = ContentType.objects.get_for_model(Product)
        permissions = list(
            Permission.objects.filter(
                content_type=content_type,
                codename__in=codenames,
            )
        )
        if len(permissions) != len(codenames):
            raise CommandError("Сначала примените миграции: manage.py migrate")

        group, _ = Group.objects.get_or_create(name="Менеджеры инвентаря")
        group.permissions.add(*permissions)
        self.stdout.write("Группа «Менеджеры инвентаря» настроена.")
