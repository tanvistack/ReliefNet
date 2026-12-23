
import sqlite3
import os

DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "database",
    "reliefnet.db"
)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")

try:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            operator_id TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'incident_coordinator',
            sector_assignment TEXT DEFAULT 'North Dehradun',
            radio_freq TEXT DEFAULT '433.920 MHz // +91-135-2401',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_code TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            sector TEXT NOT NULL,
            incident_type TEXT NOT NULL,
            resource_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            coordinates TEXT,
            corridor_hazard TEXT DEFAULT 'clear',
            priority TEXT NOT NULL DEFAULT 'P-1',
            status TEXT NOT NULL DEFAULT 'unallocated',
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS depots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            depot_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            contact_radio TEXT
        );

        CREATE TABLE IF NOT EXISTS allocations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            allocation_id TEXT UNIQUE NOT NULL,
            incident_id INTEGER NOT NULL,
            depot_id INTEGER NOT NULL,
            resource_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            priority TEXT NOT NULL,
            assigned_unit TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Dispatched',
            calculated_cost REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (incident_id) REFERENCES incidents(id),
            FOREIGN KEY (depot_id) REFERENCES depots(id),
            FOREIGN KEY (resource_id) REFERENCES resources(id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action_text TEXT NOT NULL,
            target_entity TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Check the existing resources table before proceeding.
    cursor = conn.execute("PRAGMA table_info(resources)")
    columns = [row[1] for row in cursor.fetchall()]

    required_columns = {
        "sku", "name", "category", "depot_id",
        "total_qty", "reserved_qty", "unit"
    }

    if not required_columns.issubset(set(columns)):
        print("STOP: Existing resources table has a different structure.")
        print("Existing columns:", columns)
        print("No existing records were deleted.")
        print(
            "We must migrate the resources table safely "
            "before running the app."
        )
    else:
        conn.commit()
        print("Database tables checked successfully.")

except sqlite3.Error as error:
    conn.rollback()
    print("Database migration check failed:", error)

finally:
    conn.close()
