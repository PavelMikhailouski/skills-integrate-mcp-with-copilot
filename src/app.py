"""Mergington High School activities API with SQLite persistence."""

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="Mergington High School API",
    description="API for viewing and signing up for extracurricular activities",
)

current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=str(current_dir / "static")), name="static")


def get_database_path() -> Path:
    configured_path = Path(os.environ.get("DATABASE_PATH", str(current_dir / "data" / "school.db")))
    return configured_path


def get_seed_data_path() -> Path:
    return current_dir / "data" / "activities_seed.json"


def get_connection() -> sqlite3.Connection:
    db_path = get_database_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(db_path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def apply_migrations(connection: sqlite3.Connection) -> None:
    schema_version = connection.execute("PRAGMA user_version").fetchone()[0]

    if schema_version < 1:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL,
                schedule TEXT NOT NULL,
                max_participants INTEGER NOT NULL CHECK (max_participants > 0)
            );

            CREATE TABLE IF NOT EXISTS registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_id INTEGER NOT NULL,
                student_email TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(activity_id, student_email),
                FOREIGN KEY(activity_id) REFERENCES activities(id) ON DELETE CASCADE
            );
            """
        )
        connection.execute("PRAGMA user_version = 1")

    if schema_version < 2:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_id INTEGER NOT NULL,
                session_date TEXT NOT NULL,
                student_email TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'present' CHECK (status IN ('present', 'absent')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(activity_id, session_date, student_email),
                FOREIGN KEY(activity_id) REFERENCES activities(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS staff_role_assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                role_name TEXT NOT NULL,
                activity_id INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_email, role_name, activity_id),
                FOREIGN KEY(activity_id) REFERENCES activities(id) ON DELETE CASCADE
            );
            """
        )
        connection.execute("PRAGMA user_version = 2")


def seed_database_if_empty(connection: sqlite3.Connection) -> None:
    activity_count = connection.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
    if activity_count > 0:
        return

    seed_file = get_seed_data_path()
    with seed_file.open("r", encoding="utf-8") as file:
        seed_data = json.load(file)

    for activity_name, details in seed_data.items():
        cursor = connection.execute(
            """
            INSERT INTO activities (name, description, schedule, max_participants)
            VALUES (?, ?, ?, ?)
            """,
            (
                activity_name,
                details["description"],
                details["schedule"],
                details["max_participants"],
            ),
        )
        activity_id = cursor.lastrowid
        for email in details.get("participants", []):
            connection.execute(
                """
                INSERT INTO registrations (activity_id, student_email)
                VALUES (?, ?)
                """,
                (activity_id, email),
            )


def initialize_database() -> None:
    with get_connection() as connection:
        apply_migrations(connection)
        seed_database_if_empty(connection)
        connection.commit()


@app.on_event("startup")
def on_startup() -> None:
    initialize_database()


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities() -> dict[str, dict[str, Any]]:
    with get_connection() as connection:
        activity_rows = connection.execute(
            """
            SELECT id, name, description, schedule, max_participants
            FROM activities
            ORDER BY name
            """
        ).fetchall()

        registration_rows = connection.execute(
            """
            SELECT a.name AS activity_name, r.student_email
            FROM registrations r
            JOIN activities a ON a.id = r.activity_id
            ORDER BY a.name, r.student_email
            """
        ).fetchall()

    participants_by_activity: dict[str, list[str]] = {}
    for row in registration_rows:
        participants_by_activity.setdefault(row["activity_name"], []).append(
            row["student_email"]
        )

    activities: dict[str, dict[str, Any]] = {}
    for row in activity_rows:
        activity_name = row["name"]
        activities[activity_name] = {
            "description": row["description"],
            "schedule": row["schedule"],
            "max_participants": row["max_participants"],
            "participants": participants_by_activity.get(activity_name, []),
        }

    return activities


def _get_activity_id(connection: sqlite3.Connection, activity_name: str) -> int:
    row = connection.execute(
        "SELECT id FROM activities WHERE name = ?",
        (activity_name,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Activity not found")
    return int(row["id"])


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(activity_name: str, email: str) -> dict[str, str]:
    """Sign up a student for an activity."""
    with get_connection() as connection:
        activity_id = _get_activity_id(connection, activity_name)
        try:
            connection.execute(
                """
                INSERT INTO registrations (activity_id, student_email)
                VALUES (?, ?)
                """,
                (activity_id, email),
            )
            connection.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=400, detail="Student is already signed up")

    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(activity_name: str, email: str) -> dict[str, str]:
    """Unregister a student from an activity."""
    with get_connection() as connection:
        activity_id = _get_activity_id(connection, activity_name)
        result = connection.execute(
            """
            DELETE FROM registrations
            WHERE activity_id = ? AND student_email = ?
            """,
            (activity_id, email),
        )
        if result.rowcount == 0:
            raise HTTPException(
                status_code=400,
                detail="Student is not signed up for this activity",
            )
        connection.commit()

    return {"message": f"Unregistered {email} from {activity_name}"}
