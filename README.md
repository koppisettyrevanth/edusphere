# EduSphere Student Management

A Flask and SQLite school administration app with student records, daily attendance, courses and enrollments, assessments, and Admin/Teacher accounts.

![EduSphere student management preview](static/edusphere-linkedin-thumbnail.png)

## Local development

Requirements: Python 3.10 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. The first visit prompts you to create the initial administrator; passwords must be at least 10 characters. The default SQLite database is stored at `instance/students.db`.

Admins can manage student and course records and staff accounts. Teachers can view students and courses, take attendance, and record grades.

## Production on Windows

Use a persistent secret and serve the app behind an HTTPS reverse proxy. Production mode refuses to start without a `SECRET_KEY` of at least 32 characters and enables secure session cookies.

1. Install the dependencies in a virtual environment as shown above.
2. Generate a secret locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Store it in a protected environment-variable store and reuse the same value after every restart. Do not commit it.
3. Configure the production process and run Waitress:

```powershell
$env:APP_ENV = "production"
$env:SECRET_KEY = "<your stored secret>"
$env:DATABASE_URL = "sqlite:///students.db"
waitress-serve --listen=127.0.0.1:5000 wsgi:app
```

Configure the reverse proxy to terminate HTTPS and forward requests to `127.0.0.1:5000`. Do not expose the Waitress port directly to the public internet. Keep the database and backups on protected storage.

## Backups

Create a transactionally consistent SQLite backup while the app is running:

```powershell
python backup_db.py
```

By default, verified backups are written to `backups/` with UTC timestamps. An explicit destination is also supported: `python backup_db.py D:\protected-backups\students.sqlite3`. Schedule the command with Windows Task Scheduler, copy backups to separate protected storage, and periodically test a restore. The backup folder is excluded from Git.

To restore, stop the app, preserve a copy of the current database, replace `instance/students.db` with a verified backup, then restart the app.

## Tests

Run the isolated API and role checks with:

```powershell
python -m unittest discover -s tests -v
```
