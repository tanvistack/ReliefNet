
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

DB_PATH = (
    Path(__file__).resolve().parent
    / "database"
    / "reliefnet.db"
)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = OFF")

try:
    conn.execute("BEGIN")

    # Preserve the original tables before creating the new schema.
    tables = {
        row[0].lower()
        for row in conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
        """)
    }

    if "resources" in tables and "inventory_resources" in tables:
        columns = {
            row[1] for row in conn.execute(
                "PRAGMA table_info(resources)"
            )
        }

        if "sku" not in columns:
            conn.execute(
                'ALTER TABLE "Resources" RENAME TO legacy_resources'
            )
            tables.remove("resources")
            tables.add("legacy_resources")

    # Preserve the old Allocations table too.
    if "allocations" in tables:
        columns = {
            row[1] for row in conn.execute(
                'PRAGMA table_info("Allocations")'
            )
        }

        if "allocation_id" not in columns:
            conn.execute(
                'ALTER TABLE "Allocations" RENAME TO legacy_allocations'
            )
            tables.remove("allocations")
            tables.add("legacy_allocations")

    # Required application tables.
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

        CREATE TABLE IF NOT EXISTS resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            depot_id INTEGER NOT NULL,
            total_qty INTEGER NOT NULL,
            reserved_qty INTEGER NOT NULL DEFAULT 0,
            unit TEXT NOT NULL,
            FOREIGN KEY (depot_id) REFERENCES depots(id)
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

    # Create all four demo depots if they don't exist.
    depots = [
        ('DEPOT-CENTRAL', 'Depot Central', 'Chakrata Road',
         30.3165, 78.0322, '433.92 MHz'),
        ('DEPOT-EAST', 'Outpost East', 'Rajpur Belt',
         30.3650, 78.0850, '434.15 MHz'),
        ('DEPOT-VALLEY', 'Valley Logistics Cache', 'Rispana Valley',
         30.2980, 78.0550, '433.80 MHz'),
        ('DEPOT-WEST', 'Transit Staging Hub', 'Prem Nagar West',
         30.3340, 77.9620, '433.50 MHz')
    ]

    conn.executemany("""
        INSERT OR IGNORE INTO depots
        (depot_code, name, location, lat, lng, contact_radio)
        VALUES (?, ?, ?, ?, ?, ?)
    """, depots)

    # Convert the five preserved resources to the new inventory format.
    existing_skus = {
        row[0] for row in conn.execute(
            "SELECT sku FROM resources"
        ).fetchall()
    }

    if "inventory_resources" in tables:
        old_inventory = conn.execute("""
            SELECT source_resource_id, name, resource_type,
                   capacity, availability, status,
                   latitude, longitude
            FROM inventory_resources
            ORDER BY id
        """).fetchall()

        depot_ids = {
            row[0]: row[1] for row in conn.execute(
                "SELECT depot_code, id FROM depots"
            ).fetchall()
        }

        for index, row in enumerate(old_inventory, start=1):
            source_id, name, kind, capacity, availability, status, lat, lng = row
            sku = f"LEGACY-{source_id}"

            if sku in existing_skus:
                continue

            # Choose a depot based on the old resource location.
            depot_id = min(
                depot_ids.values(),
                key=lambda did: abs(
                    conn.execute(
                        "SELECT lat FROM depots WHERE id = ?", (did,)
                    ).fetchone()[0] - lat
                ) + abs(
                    conn.execute(
                        "SELECT lng FROM depots WHERE id = ?", (did,)
                    ).fetchone()[0] - lng
                )
            )

            conn.execute("""
                INSERT INTO resources
                (sku, name, category, depot_id, total_qty,
                 reserved_qty, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                sku, name, kind.lower(), depot_id,
                capacity, 0, "Units"
            ))

    # Create a demo login if it does not already exist.
    conn.execute("""
        INSERT OR IGNORE INTO users
        (name, email, password_hash, operator_id,
         role, sector_assignment)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        "ReliefNet Coordinator",
        "coordinator@reliefnet.org",
        generate_password_hash("ReliefCommand2026"),
        "OP-9041-A",
        "incident_coordinator",
        "North Dehradun"
    ))

    # Seed sample incidents only when no incidents exist.
    incident_count = conn.execute(
        "SELECT COUNT(*) FROM incidents"
    ).fetchone()[0]

    if incident_count == 0:
        conn.executemany("""
            INSERT INTO incidents
            (incident_code, title, sector, incident_type,
             resource_type, quantity, coordinates,
             corridor_hazard, priority, status, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (
                "INC-4091", "Flash Flood Runoff Breach",
                "Sector 4A (Prem Nagar)", "flood_runoff",
                "Water Purification Kits", 350,
                "30.3340, 77.9620", "water_washout",
                "P-1", "unallocated",
                "Culvert overflow threatening clinic water supply."
            ),
            (
                "INC-4094", "Clinic Power Line Breakdown",
                "Sector 2B (Rajpur Belt)", "infrastructure",
                "Solar Generation Units", 15,
                "30.3650, 78.0850", "clear",
                "P-1", "unallocated",
                "Backup power required for clinic equipment."
            ),
            (
                "INC-4099", "Shelter Canopy Tearing",
                "Sector 7F (Rispana Valley)", "mass_displacement",
                "Reinforced Canopies", 80,
                "30.2980, 78.0550", "moderate_debris",
                "P-2", "unallocated",
                "Shelters require reinforcement ahead of rainfall."
            )
        ])

    conn.commit()

    print("Migration completed successfully.")
    print("Original resource table preserved as legacy_resources.")
    print("Original allocation table preserved as legacy_allocations.")
    print("New resources table is ready.")
    print("Demo user and incidents are ready.")

except Exception as error:
    conn.rollback()
    print("Migration failed:", error)
    print("Check the backup before making further changes.")
    raise

finally:
    conn.close()
