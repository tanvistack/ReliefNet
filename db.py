
import sqlite3
from pathlib import Path

from flask import g, current_app


DATABASE_PATH = Path(__file__).resolve().parent / "reliefnet.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_db():
    """Return the current Flask request's database connection."""

    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def close_db(error=None):
    """Close the database connection when the application context ends."""

    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db(seed=True):
    """Create database tables and optionally insert demonstration data."""

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    db = get_db()

    if SCHEMA_PATH.exists():
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        db.executescript(schema)
    else:
        create_tables(db)

    if seed:
        seed_demo_data(db)

    db.commit()


def create_tables(db):
    """Create the required tables if schema.sql is unavailable."""

    db.executescript(
        """
        CREATE TABLE EmergencyRequests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            emergency_type TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            people_affected INTEGER NOT NULL,
            status TEXT DEFAULT 'Pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

        CREATE TABLE IF NOT EXISTS Resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            resource_type TEXT NOT NULL,
            capacity INTEGER NOT NULL,
            availability TEXT DEFAULT 'Available',
            status TEXT DEFAULT 'Available',
            latitude REAL NOT NULL,
            longitude REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS Allocations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id INTEGER NOT NULL,
            resource_id INTEGER NOT NULL,
            allocated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (request_id)
                REFERENCES EmergencyRequests(id),
            FOREIGN KEY (resource_id)
                REFERENCES Resources(id)
        );
        
CREATE TABLE IF NOT EXISTS PatientAssignmentHistory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    old_team_id INTEGER,
    new_team_id INTEGER,
    old_camp_id INTEGER,
    new_camp_id INTEGER,
    changed_by INTEGER,
    changed_at TEXT DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (patient_id) REFERENCES PatientRecords(id),
    FOREIGN KEY (old_team_id) REFERENCES MedicalTeams(id),
    FOREIGN KEY (new_team_id) REFERENCES MedicalTeams(id),
    FOREIGN KEY (old_camp_id) REFERENCES MedicalCamps(id),
    FOREIGN KEY (new_camp_id) REFERENCES MedicalCamps(id),
    FOREIGN KEY (changed_by) REFERENCES users(id)
);

        """
    )


def seed_demo_data(db):
    """Insert predictable sample requests and resources."""

    request_count = db.execute(
        "SELECT COUNT(*) FROM EmergencyRequests"
    ).fetchone()[0]

    if request_count == 0:
        requests = [
            (
                "Two people injured in a road accident",
                "Medical", "Critical", 95, 2, "Medical",
                30.3165, 78.0322, "Pending"
            ),
            (
                "Flood water entered a house; family needs supplies",
                "Flood", "High", 75, 5, "Food_Water",
                30.3250, 78.0400, "Pending"
            ),
            (
                "Family needs temporary shelter",
                "Shelter", "Medium", 55, 4, "Shelter",
                30.3100, 78.0250, "Pending"
            )
        ]

        db.executemany(
            """
            INSERT INTO EmergencyRequests (
                description, category, priority, priority_score,
                people_affected, required_resource_type,
                latitude, longitude, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            requests
        )

    resource_count = db.execute(
        "SELECT COUNT(*) FROM Resources"
    ).fetchone()[0]

    if resource_count == 0:
        resources = [
            (
                "Medical Team A", "Medical", 5, "Available",
                "Available", 30.3180, 78.0350
            ),
            (
                "Medical Team B", "Medical", 2, "Available",
                "Available", 30.3300, 78.0450
            ),
            (
                "Shelter North", "Shelter", 40, "Available",
                "Available", 30.3400, 78.0200
            ),
            (
                "Water Unit 1", "Food_Water", 100, "Available",
                "Available", 30.3150, 78.0100
            ),
            (
                "Rescue Team 1", "Rescue", 8, "Unavailable",
                "Busy", 30.3000, 78.0500
            )
        ]

        db.executemany(
            """
            INSERT INTO Resources (
                name, resource_type, capacity, availability,
                status, latitude, longitude
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            resources
        )


def register_db(app):
    """Register automatic database cleanup with Flask."""

    app.teardown_appcontext(close_db)
