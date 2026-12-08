import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app import app, db


def main():
    parser = argparse.ArgumentParser(description="Create a consistent SQLite database backup.")
    parser.add_argument("destination", nargs="?", help="Backup file path (defaults to ./backups)")
    args = parser.parse_args()

    with app.app_context():
        if db.engine.dialect.name != "sqlite":
            parser.error("This backup command supports SQLite databases only")
        database_path = db.engine.url.database
        if not database_path or database_path == ":memory:":
            parser.error("The configured database is not a persistent SQLite file")

    source_path = Path(database_path).resolve()
    if not source_path.is_file():
        parser.error(f"Database file does not exist: {source_path}")

    if args.destination:
        destination = Path(args.destination).resolve()
    else:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        destination = Path(app.root_path, "backups", f"students-{timestamp}.sqlite3").resolve()
    if destination == source_path:
        parser.error("Backup destination cannot be the live database")
    destination.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(str(source_path)) as source, sqlite3.connect(str(destination)) as backup:
        source.backup(backup)
        integrity = backup.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        destination.unlink(missing_ok=True)
        raise RuntimeError(f"Backup integrity check failed: {integrity}")
    print(f"Backup created and verified: {destination}")


if __name__ == "__main__":
    main()
