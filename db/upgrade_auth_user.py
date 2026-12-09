"""Preserve an existing SQLite auth_user table when enabling users.User.

Run once before ``manage.py migrate`` on databases created before PR14.
"""

import sqlite3
import sys
from pathlib import Path


def upgrade(database: Path) -> Path:
    if not database.is_file():
        raise FileNotFoundError(database)

    backup = database.with_name(f"{database.name}.pr14-backup")
    with sqlite3.connect(database) as source:
        columns = {
            row[1] for row in source.execute("PRAGMA table_info(auth_user)")
        }
        if not {"username", "first_name", "email"} <= columns:
            raise RuntimeError("База не содержит прежнюю таблицу auth_user.")
        if "name" in columns or source.execute(
            "SELECT 1 FROM django_migrations WHERE app = ? AND name = ?",
            ("users", "0001_initial"),
        ).fetchone():
            raise RuntimeError("Переход на users.User уже выполнен.")
        if backup.exists():
            raise FileExistsError(backup)
        if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Проверка целостности базы не пройдена.")

        with sqlite3.connect(backup) as target:
            source.backup(target)

        with source:
            source.execute(
                "ALTER TABLE auth_user ADD COLUMN "
                "name varchar(150) NOT NULL DEFAULT ''"
            )
            source.execute(
                "UPDATE auth_user SET name = "
                "COALESCE(NULLIF(first_name, ''), username)"
            )
            source.execute(
                "INSERT INTO django_migrations (app, name, applied) "
                "VALUES (?, ?, CURRENT_TIMESTAMP)",
                ("users", "0001_initial"),
            )
        if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError(f"Ошибка целостности. Копия: {backup}")
    return backup


if __name__ == "__main__":
    path = (
        Path(sys.argv[1]) if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1] / "db.sqlite3"
    )
    print(f"Резервная копия: {upgrade(path)}")
