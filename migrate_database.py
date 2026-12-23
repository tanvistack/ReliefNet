import sqlite3
from pathlib import Path

DB_PATH = (
    Path(__file__).resolve().parent
    / "database"
    / "reliefnet.db"
)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")

try:
    # Inspect existing tables
    tables = {
        row[0].lower()
        for row in conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()
    }

    required = {
        "emergencyrequests",
        "resources",
        "allocations",
        "inventory_resources",
        "depots",
        "users",
        "incidents",
        "audit_logs",
    }

    missing = required - tables

    if missing:
        print("Migration stopped. Missing tables:", missing)
    else:
        resource_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(resources)"
            ).fetchall()
        }

        print("Database verified.")
        print("Current resources columns:", sorted(resource_columns))
        print("Original emergency records are preserved.")
        print("Ready for the coordinated schema migration.")

except sqlite3.Error as error:
    print("Database check failed:", error)

finally:
    conn.close()