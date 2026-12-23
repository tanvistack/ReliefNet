import os
import sqlite3
import heapq
import math
import re
import uuid 
from datetime import datetime
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, 
    url_for, flash, session, jsonify
)
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, flash, session

# Role-based dashboard mapping
role_dashboards = {
    'Admin': 'dashboard',
    'Resource Manager': 'resource_dashboard',
    'Medical Officer': 'medical_dashboard',
    'Field Responder': 'field_dashboard'
}

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'reliefnet-tactical-secret-key-2026')
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.environ.get(
    'RELIEFNET_DB',
    os.path.join(BASE_DIR, 'database', 'reliefnet.db')
)

print("RELIEFNET DATABASE:", DATABASE)
# ---------------------------------------------------------
# DATABASE INITIALIZATION & SCHEMA
# ---------------------------------------------------------
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    
    """Initializes SQLite schema and prepopulates baseline nodes and accounts."""
    
    with get_db() as conn:
        cursor = conn.cursor()

        
        # Users table
        cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        operator_id TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'incident_coordinator',
        sector_assignment TEXT DEFAULT 'North Dehradun',
        radio_freq TEXT DEFAULT '433.920 MHz // +91-135-2401',
        account_status TEXT NOT NULL DEFAULT 'Active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')
    columns = [
    row['name']
    for row in conn.execute("PRAGMA table_info(users)").fetchall()
]

    if 'assigned_location' not in columns:
        conn.execute("""
            ALTER TABLE users
            ADD COLUMN assigned_location TEXT
        """)   
        # Safely add new columns to existing user databases
        cursor.execute("PRAGMA table_info(users)")
        existing_columns = [
            column[1] for column in cursor.fetchall()
]     
        if 'account_status' not in existing_columns:
            cursor.execute("""
                ALTER TABLE users
                ADD COLUMN account_status TEXT NOT NULL DEFAULT 'Active'
            """) 
        if 'updated_at' not in existing_columns:
            cursor.execute("""
                ALTER TABLE users
                ADD COLUMN updated_at TIMESTAMP 
        """)
        cursor.execute("""
            UPDATE users
            SET updated_at = CURRENT_TIMESTAMP
            WHERE updated_at IS NULL
""")

        # Incidents / Field Demands
        cursor.execute('''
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
            )
        ''')

        # Depots / Supply Hubs
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS depots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                depot_code TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                location TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                contact_radio TEXT
            )
        ''')

        # Resource Inventory Lines
        cursor.execute('''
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
            )
        ''')

        # Dispatches & Allocations
        cursor.execute('''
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
            )
        ''')

        # Immutable Audit Trails
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                action_text TEXT NOT NULL,
                target_entity TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Patient Assignment History
        cursor.execute("""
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
            )
        """)

        # Prepopulate tactical baseline data if empty
        cursor.execute('SELECT COUNT(*) AS count FROM depots')
        if cursor.fetchone()['count'] == 0:
            
# Update existing depot names and storage locations

            cursor.executemany("""
                            UPDATE depots
                            SET name = ?, location = ?
                            WHERE depot_code = ?
                        """, [
                            (
                                'Central Relief Store',
                                'Main Relief Centre - Food and Water Section',
                                'DEPOT-CENTRAL'
                            ),
                            (
                                'Medical Storage Unit',
                                'Main Relief Centre - Medical Section',
                                'DEPOT-EAST'
                            ),
                            (
                                'Rescue Equipment Store',
                                'Main Relief Centre - Rescue Section',
                                'DEPOT-VALLEY'
                            ),
                            (
                                'Transport & Emergency Store',
                                'Main Relief Centre - Transport Section',
                                'DEPOT-WEST'
                            )
                        ])


            

            cursor.executemany('''
                INSERT INTO resources (sku, name, category, depot_id, total_qty, reserved_qty, unit)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', [
                ('RES-WTR-01', 'Water Purification Kits', 'water', 1, 890, 350, 'Units'),
                ('RES-MED-04', 'Trauma Clinical Aid Packs', 'medical', 2, 340, 120, 'Kits'),
                ('RES-SHL-02', 'Reinforced Canopies', 'shelter', 3, 220, 80, 'Sets'),
                ('RES-PWR-09', 'Solar Generation Units', 'power', 4, 55, 40, 'Cells'),
                ('RES-WTR-02', 'Potable Water Packs', 'water', 3, 800, 0, 'Units')
            ])

            default_pwd = generate_password_hash('ReliefCommand2026')
            cursor.execute('''
                INSERT INTO users (name, email, password_hash, operator_id, role, sector_assignment)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', ('Commander Tanvi', 'coordinator@reliefnet.org', default_pwd, 'OP-9041-A', 'incident_coordinator', 'North Dehradun'))

            cursor.executemany('''
                INSERT INTO incidents (incident_code, title, sector, incident_type, resource_type, quantity, coordinates, corridor_hazard, priority, status, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', [
                ('INC-4091', 'Flash Flood Runoff Breach', 'Sector 4A (Prem Nagar)', 'flood_runoff', 'Water Purification Kits', 350, '30.3340, 77.9620', 'water_washout', 'P-1', 'unallocated', 'Culvert overflow threatening local clinic drinking water supply.'),
                ('INC-4094', 'Clinic Power Line Breakdown', 'Sector 2B (Rajpur Belt)', 'infrastructure', 'Solar Generation Units', 15, '30.3650, 78.0850', 'clear', 'P-1', 'unallocated', 'Clinical diagnostic and cold-chain vaccine refrigeration requiring auxiliary cells.'),
                ('INC-4099', 'Shelter Canopy Tearing', 'Sector 7F (Rispana Valley)', 'mass_displacement', 'Reinforced Canopies', 80, '30.2980, 78.0550', 'moderate_debris', 'P-2', 'unallocated', 'Base camp shelters requiring reinforcement ahead of incoming rainfall.')
            ])

            cursor.executemany('''
                INSERT INTO allocations (allocation_id, incident_id, depot_id, resource_id, quantity, priority, assigned_unit, status, calculated_cost)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', [
                ('ALC-9041', 1, 1, 1, 350, 'P-1', 'Convoy Echo-4', 'Dispatched', 18.4),
                ('ALC-9042', 2, 2, 2, 120, 'P-1', 'Depot Central Runner', 'Pending', 12.2),
                ('ALC-9043', 3, 3, 3, 80, 'P-2', 'Regional Post Delta-3', 'Delivered', 24.5)
            ])

            cursor.executemany('''
                INSERT INTO audit_logs (user_id, action_text, target_entity)
                VALUES (?, ?, ?)
            ''', [
                (1, 'Authorized dispatch convoy', 'ECHO-4 to Sector 4A'),
                (1, 'Adjusted Dijkstra penalty cost for', 'Chakrata Corridor'),
                (1, 'Resolved incident report', 'INC-8821'),
                (1, 'System authenticated via node', 'SECURE_PORT_0443')
            ])

        # Update existing depot names
        cursor.executemany("""
            UPDATE depots
            SET name = ?, location = ?
            WHERE depot_code = ?
        """, [
            (
                'Central Relief Store',
                'Main Relief Centre - Food and Water Section',
                'DEPOT-CENTRAL'
            ),
            (
                'Medical Storage Unit',
                'Main Relief Centre - Medical Section',
                'DEPOT-EAST'
            ),
            (
                'Rescue Equipment Store',
                'Main Relief Centre - Rescue Section',
                'DEPOT-VALLEY'
            ),
            (
                'Transport & Emergency Store',
                'Main Relief Centre - Transport Section',
                'DEPOT-WEST'
            )
        ])

        conn.commit()
init_db()

# ------------------------------------------------
# RESOURCE DATABASE COLUMN UPDATE
# ------------------------------------------------

def ensure_resource_columns():
    with get_db() as conn:

        columns = {
            row['name']
            for row in conn.execute(
                "PRAGMA table_info(resources)"
            ).fetchall()
        }

        if 'last_updated' not in columns:
            conn.execute("""
                ALTER TABLE resources
                ADD COLUMN last_updated TEXT
            """)

        conn.execute("""
            UPDATE resources
            SET last_updated = CURRENT_TIMESTAMP
            WHERE last_updated IS NULL
        """)


ensure_resource_columns()


# ---------------------------------------------------------
# ADDITIONAL SAMPLE RESOURCE INVENTORY
# ---------------------------------------------------------

def add_sample_inventory():

    sample_resources = [
        ('RES-BLK-01', 'Emergency Blankets',
         'Blankets & Clothes', 'DEPOT-CENTRAL', 150, 20, 'Pieces'),

        ('RES-TRN-01', 'Rescue Vehicles',
         'Transport', 'DEPOT-WEST', 12, 3, 'Vehicles'),

        ('RES-AMB-01', 'Emergency Ambulances',
         'Ambulance', 'DEPOT-EAST', 8, 2, 'Vehicles'),

        ('RES-SAF-01', 'Safety Helmets',
         'Safety Equipment', 'DEPOT-CENTRAL', 100, 15, 'Pieces'),

        ('RES-HYG-01', 'Hygiene Kits',
         'Hygiene Supplies', 'DEPOT-VALLEY', 80, 10, 'Kits'),

        ('RES-PWR-02', 'Emergency Generators',
         'Power & Lighting', 'DEPOT-WEST', 25, 5, 'Units'),

        ('RES-COM-01', 'Emergency Radios',
         'Communication', 'DEPOT-EAST', 60, 12, 'Units'),

        ('RES-BAB-01', 'Baby Care Kits',
         'Baby Supplies', 'DEPOT-CENTRAL', 50, 8, 'Kits'),

         
        # Additional Food & Water
        (
            'RES-FOD-01', 'Drinking Water Bottles',
            'food_water', 'DEPOT-CENTRAL',
            200, 35, 'Bottles'
        ),

        # Additional Medical Supplies
        (
            'RES-MED-01', 'Medical Kits',
            'medical', 'DEPOT-EAST',
            75, 15, 'Kits'
        ),

        # Rescue Equipment
        (
            'RES-RES-01', 'Rescue Ropes',
            'rescue', 'DEPOT-VALLEY',
            50, 10, 'Pieces'
        ),

        # Shelter
        (
            'RES-SHL-01', 'Sleeping Mats',
            'shelter', 'DEPOT-CENTRAL',
            100, 20, 'Pieces'
        ),

        # Blankets & Clothes
        (
            'RES-BLK-02', 'Winter Jackets',
            'Blankets & Clothes', 'DEPOT-WEST',
            80, 12, 'Pieces'
        ),

        # Transport
        (
            'RES-TRN-02', 'Emergency Transport Vans',
            'Transport', 'DEPOT-WEST',
            10, 2, 'Vehicles'
        ),

        # Ambulance
        (
            'RES-AMB-02', 'Medical Oxygen Cylinders',
            'Ambulance', 'DEPOT-EAST',
            40, 8, 'Cylinders'
        ),

        # Safety Equipment
        (
            'RES-SAF-02', 'Safety Jackets',
            'Safety Equipment', 'DEPOT-VALLEY',
            120, 20, 'Pieces'
        ),

        # Hygiene Supplies
        (
            'RES-HYG-02', 'Sanitation Kits',
            'Hygiene Supplies', 'DEPOT-CENTRAL',
            90, 15, 'Kits'
        ),

        # Power & Lighting
        (
            'RES-PWR-03', 'Emergency Torches',
            'Power & Lighting', 'DEPOT-WEST',
            100, 25, 'Pieces'
        ),

        # Communication
        (
            'RES-COM-02', 'Walkie Talkies',
            'Communication', 'DEPOT-EAST',
            45, 10, 'Units'
        ),

        # Baby Supplies
        (
            'RES-BAB-02', 'Baby Diapers',
            'Baby Supplies', 'DEPOT-CENTRAL',
            150, 30, 'Packs'
        )

    ]

    with get_db() as conn:

        for item in sample_resources:

            sku, name, category, depot_code, total, reserved, unit = item

            depot = conn.execute(
                'SELECT id FROM depots WHERE depot_code = ?',
                (depot_code,)
            ).fetchone()

            if depot:
                conn.execute("""
                    INSERT OR IGNORE INTO resources
                    (sku, name, category, depot_id,
                     total_qty, reserved_qty, unit)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    sku, name, category, depot['id'],
                    total, reserved, unit
                ))

        conn.commit()


add_sample_inventory()

def migrate_emergency_requests():
    """Migrate old emergency requests without deleting existing records."""
    with get_db() as conn:
        table = conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name = 'EmergencyRequests'
        """).fetchone()

        if not table:
            conn.execute("""
                CREATE TABLE EmergencyRequests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    emergency_type TEXT NOT NULL,
                    location TEXT NOT NULL,
                    people_affected INTEGER NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT DEFAULT 'Pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
            return

        columns = {
            row["name"] for row in
            conn.execute("PRAGMA table_info(EmergencyRequests)").fetchall()
        }

        # Already using the new structure: nothing to migrate.
        if "name" in columns:
            return

        # Stop safely rather than overwrite an existing backup.
        backup = conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
              AND name = 'EmergencyRequests_legacy'
        """).fetchone()

        if backup:
            raise RuntimeError(
                "EmergencyRequests_legacy already exists. "
                "Back up and inspect the database before migrating."
            )

        conn.execute("""
            ALTER TABLE EmergencyRequests
            RENAME TO EmergencyRequests_legacy
        """)

        conn.execute("""
            CREATE TABLE EmergencyRequests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                emergency_type TEXT NOT NULL,
                location TEXT NOT NULL,
                people_affected INTEGER NOT NULL,
                description TEXT NOT NULL,
                status TEXT DEFAULT 'Pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        old_columns = {
            row["name"] for row in
            conn.execute(
                "PRAGMA table_info(EmergencyRequests_legacy)"
            ).fetchall()
        }

        # Preserve old records. Unknown details remain explicitly unknown.
        if {"id", "description", "people_affected"}.issubset(old_columns):
            category_expr = (
                "COALESCE(category, 'Other')"
                if "category" in old_columns else "'Other'"
            )
            status_expr = (
                "COALESCE(status, 'Pending')"
                if "status" in old_columns else "'Pending'"
            )
            created_expr = (
                "created_at"
                if "created_at" in old_columns else "CURRENT_TIMESTAMP"
            )

            conn.execute(f"""
                INSERT INTO EmergencyRequests (
                    id, name, phone, emergency_type, location,
                    people_affected, description, status, created_at
                )
                SELECT
                    id,
                    'Previously submitted user',
                    'Unknown',
                    {category_expr},
                    'Location not recorded',
                    people_affected,
                    description,
                    {status_expr},
                    {created_expr}
                FROM EmergencyRequests_legacy
            """)

        conn.commit()


migrate_emergency_requests()

def migrate_map_tracking():
    with get_db() as conn:
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(EmergencyRequests)").fetchall()}
        if "lat" not in cols:
            conn.execute("ALTER TABLE EmergencyRequests ADD COLUMN lat REAL")
        if "lng" not in cols:
            conn.execute("ALTER TABLE EmergencyRequests ADD COLUMN lng REAL")
        if "assigned_responder_id" not in cols:
            conn.execute("ALTER TABLE EmergencyRequests ADD COLUMN assigned_responder_id INTEGER")
        if "responder_lat" not in cols:
            conn.execute("ALTER TABLE EmergencyRequests ADD COLUMN responder_lat REAL")
        if "responder_lng" not in cols:
            conn.execute("ALTER TABLE EmergencyRequests ADD COLUMN responder_lng REAL")

        conn.executemany("""
            INSERT OR IGNORE INTO depots (depot_code, name, location, lat, lng)
            VALUES (?, ?, ?, ?, ?)
        """, [
            ('DEPOT-CENTRAL', 'Central Relief Store', 'Chakrata Road, Dehradun', 30.3165, 78.0322),
            ('DEPOT-EAST', 'Medical Storage Unit', 'Rajpur Road, Dehradun', 30.3650, 78.0850),
            ('DEPOT-VALLEY', 'Rescue Equipment Store', 'Rispana Valley, Dehradun', 30.2980, 78.0550),
            ('DEPOT-WEST', 'Transport & Emergency Store', 'Prem Nagar, Dehradun', 30.3340, 77.9620)
        ])

        conn.execute("UPDATE depots SET lat = 30.3165, lng = 78.0322 WHERE depot_code = 'DEPOT-CENTRAL' AND (lat = 0 OR lat IS NULL)")
        conn.execute("UPDATE depots SET lat = 30.3650, lng = 78.0850 WHERE depot_code = 'DEPOT-EAST' AND (lat = 0 OR lat IS NULL)")
        conn.execute("UPDATE depots SET lat = 30.2980, lng = 78.0550 WHERE depot_code = 'DEPOT-VALLEY' AND (lat = 0 OR lat IS NULL)")
        conn.execute("UPDATE depots SET lat = 30.3340, lng = 77.9620 WHERE depot_code = 'DEPOT-WEST' AND (lat = 0 OR lat IS NULL)")
        conn.commit()


migrate_map_tracking()

def migrate_allocations_table():
    with get_db() as conn:
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(allocations)").fetchall()}
        if "emergency_request_id" not in cols:
            conn.execute("ALTER TABLE allocations ADD COLUMN emergency_request_id INTEGER")

        # Ensure at least one fallback incident & resource exist for foreign key integrity
        inc = conn.execute("SELECT id FROM incidents ORDER BY id ASC LIMIT 1").fetchone()
        if not inc:
            cur = conn.execute("""
                INSERT INTO incidents (incident_code, title, sector, incident_type, resource_type, quantity)
                VALUES ('INC-DEFAULT', 'Emergency Response', 'Dehradun', 'General', 'Relief Supplies', 1)
            """)
            fallback_inc_id = cur.lastrowid
        else:
            fallback_inc_id = inc["id"]

        res = conn.execute("SELECT id, depot_id FROM resources ORDER BY id ASC LIMIT 1").fetchone()
        depot = conn.execute("SELECT id FROM depots ORDER BY id ASC LIMIT 1").fetchone()

        if res and depot:
            # Backfill any EmergencyRequest marked 'Assigned' that is missing from allocations
            unlogged = conn.execute("""
                SELECT e.id, e.emergency_type, e.location, e.people_affected, u.name AS responder_name
                FROM EmergencyRequests e
                LEFT JOIN users u ON e.assigned_responder_id = u.id
                WHERE LOWER(COALESCE(e.status, '')) IN ('assigned', 'resolved')
                  AND e.id NOT IN (
                      SELECT emergency_request_id FROM allocations WHERE emergency_request_id IS NOT NULL
                  )
            """).fetchall()

            for row in unlogged:
                alloc_code = f"ALC-ER-{row['id']}"
                unit_name = row['responder_name'] or 'Field Unit'
                depot_id = res['depot_id'] if res['depot_id'] else depot['id']
                conn.execute("""
                    INSERT INTO allocations (
                        allocation_id, incident_id, emergency_request_id, depot_id,
                        resource_id, quantity, priority, assigned_unit, status, calculated_cost
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'P-1', ?, 'Dispatched', 15.0)
                """, (
                    alloc_code, fallback_inc_id, row['id'], depot_id,
                    res['id'], row['people_affected'] or 1, unit_name
                ))

        conn.commit()

migrate_allocations_table()


# ---------------------------------------------------------
# MEDICAL MANAGEMENT DATABASE TABLES
# ---------------------------------------------------------

def init_medical_tables():

    with get_db() as conn:

        # 1. Medical Teams
        conn.execute("""
            CREATE TABLE IF NOT EXISTS MedicalTeams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_name TEXT NOT NULL,
                team_leader TEXT NOT NULL,
                contact_number TEXT,
                specialization TEXT,
                status TEXT DEFAULT 'Available',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Medical Camps
        conn.execute("""
            CREATE TABLE IF NOT EXISTS MedicalCamps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camp_name TEXT NOT NULL,
                area TEXT NOT NULL,
                address TEXT,
                latitude REAL,
                longitude REAL,
                capacity INTEGER DEFAULT 0,
                status TEXT DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 3. Individual Patient Records
        conn.execute("""
            CREATE TABLE IF NOT EXISTS PatientRecords (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_code TEXT UNIQUE NOT NULL,
                emergency_request_id INTEGER NOT NULL,
                patient_name TEXT NOT NULL,
                age INTEGER,
                medical_team_id INTEGER,
                medical_camp_id INTEGER,
                health_condition TEXT DEFAULT 'Under Observation',
                treatment_status TEXT DEFAULT 'Admitted',
                treatment_notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (emergency_request_id)
                    REFERENCES EmergencyRequests(id),

                FOREIGN KEY (medical_team_id)
                    REFERENCES MedicalTeams(id),

                FOREIGN KEY (medical_camp_id)
                    REFERENCES MedicalCamps(id)
            )
        """)

        # 4. Patient Health Monitoring History
        conn.execute("""
            CREATE TABLE IF NOT EXISTS PatientHealthUpdates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                heart_rate REAL,
                systolic_bp INTEGER,
                diastolic_bp INTEGER,
                temperature REAL,
                spo2 REAL,
                respiratory_rate REAL,
                health_condition TEXT,
                treatment_notes TEXT,
                recorded_by INTEGER,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (patient_id)
                    REFERENCES PatientRecords(id),

                FOREIGN KEY (recorded_by)
                    REFERENCES users(id)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_patient_emergency
            ON PatientRecords(emergency_request_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_health_patient
            ON PatientHealthUpdates(patient_id)
        """)

        conn.commit()

    print("MEDICAL TABLES INITIALIZED SUCCESSFULLY")


init_medical_tables()



# ---------------------------------------------------------
# CUSTOM PENALTY-WEIGHTED GRAPH ROUTING ENGINE
# ---------------------------------------------------------

# Adjacency list representation of road intersections
# Format: node_id: [(neighbor_id, base_travel_time_minutes, base_hazard_multiplier)]
TACTICAL_NETWORK = {
    'DEPOT_CENTRAL': [('J_CHAKRATA', 4.0, 1.0), ('J_CLOCK_TOWER', 6.0, 1.1)],
    'J_CHAKRATA': [('DEPOT_CENTRAL', 4.0, 1.0), ('J_PREM_NAGAR', 8.0, 1.0), ('J_BALLUPUR', 5.0, 1.0)],
    'J_CLOCK_TOWER': [('DEPOT_CENTRAL', 6.0, 1.1), ('J_RAJPUR', 9.0, 1.0), ('J_RISPANA', 7.0, 1.2)],
    'J_BALLUPUR': [('J_CHAKRATA', 5.0, 1.0), ('SEC_4A', 6.0, 1.3)],
    'J_PREM_NAGAR': [('J_CHAKRATA', 8.0, 1.0), ('SEC_4A', 4.0, 1.0), ('DEPOT_WEST', 3.0, 1.0)],
    'DEPOT_WEST': [('J_PREM_NAGAR', 3.0, 1.0), ('SEC_4A', 5.0, 1.4)],
    'J_RAJPUR': [('J_CLOCK_TOWER', 9.0, 1.0), ('SEC_2B', 5.0, 1.0), ('DEPOT_EAST', 4.0, 1.0)],
    'DEPOT_EAST': [('J_RAJPUR', 4.0, 1.0), ('SEC_2B', 3.0, 1.0)],
    'J_RISPANA': [('J_CLOCK_TOWER', 7.0, 1.2), ('SEC_7F', 6.0, 1.1), ('DEPOT_VALLEY', 4.0, 1.0)],
    'DEPOT_VALLEY': [('J_RISPANA', 4.0, 1.0), ('SEC_7F', 4.0, 1.0)],
    'SEC_4A': [('J_BALLUPUR', 6.0, 1.3), ('J_PREM_NAGAR', 4.0, 1.0), ('DEPOT_WEST', 5.0, 1.4)],
    'SEC_2B': [('J_RAJPUR', 5.0, 1.0), ('DEPOT_EAST', 3.0, 1.0)],
    'SEC_7F': [('J_RISPANA', 6.0, 1.1), ('DEPOT_VALLEY', 4.0, 1.0)]
}

def dijkstra_penalty_path(start_node, target_node, dynamic_hazard_penalties=None):
    """
    Computes shortest path minimizing:
    Edge Cost = base_time * (base_hazard + dynamic_hazard_penalty)
    """
    if dynamic_hazard_penalties is None:
        dynamic_hazard_penalties = {}

    min_heap = [(0.0, start_node, [])]
    visited = set()

    while min_heap:
        current_cost, current_node, path = heapq.heappop(min_heap)

        if current_node in visited:
            continue
        
        visited.add(current_node)
        path = path + [current_node]

        if current_node == target_node:
            return current_cost, path

        for neighbor, base_time, base_hazard in TACTICAL_NETWORK.get(current_node, []):
            if neighbor not in visited:
                edge_hazard_mod = dynamic_hazard_penalties.get((current_node, neighbor), 0.0)
                effective_hazard = base_hazard + edge_hazard_mod
                edge_cost = base_time * effective_hazard
                heapq.heappush(min_heap, (current_cost + edge_cost, neighbor, path))

    return float('inf'), []

# ---------------------------------------------------------
# AUTHENTICATION & TEMPLATE CONTEXT
# ---------------------------------------------------------

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Authentication required to access command interfaces.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

class UserProxy(dict):
    """Wrapper around sqlite3.Row providing attribute access and is_authenticated."""
    def __init__(self, row):
        super().__init__(dict(row) if row else {})
        self.is_authenticated = bool(row)

    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError:
            return None

@app.context_processor
def inject_system_context():
    user = None
    if 'user_id' in session:
        with get_db() as conn:
            row = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
            if row:
                user = UserProxy(row)
    
    known_endpoints = [
        'index', 'welcome', 'dashboard', 'allocations', 'analytics', 
        'map_view', 'matching', 'profile', 'recommendations', 
        'report', 'requests_view', 'resources_view', 'inventory'
    ]
    return {
        'current_user': user,
        'user': user,
        'endpoints': known_endpoints
    }

def is_strong_password(password):

    if len(password) < 8:
        return False

    if not re.search(r'[A-Z]', password):
        return False

    if not re.search(r'[a-z]', password):
        return False

    if not re.search(r'[0-9]', password):
        return False

    if not re.search(r'[^A-Za-z0-9]', password):
        return False

    return True
# ---------------------------------------------------------
# ROUTES
# ---------------------------------------------------------

@app.route('/', endpoint='index')
@app.route('/welcome', endpoint='welcome')
def welcome():
    """Root route connected to welcome.html."""
    return render_template('welcome.html')

@app.route('/index.html')
def index_redirect():
    return redirect(url_for('index'))

@app.route('/signup.html')
def signup_html_redirect():
    return redirect(url_for('signup'))

@app.route('/login.html')
def login_html_redirect():
    return redirect(url_for('login'))

@app.route('/inventory', endpoint='inventory')
@login_required
def inventory_alias():
    """Alias for /resources to support template inventory links."""
    return redirect(url_for('resources_view'))


@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        with get_db() as conn:
            user = conn.execute(
                """
                SELECT * FROM users
                WHERE LOWER(TRIM(email)) = ?
                """,
                (email,)
            ).fetchone()

        if user:
            password_valid = check_password_hash(
                user['password_hash'], password
            )
        else:
            password_valid = False

        if user and password_valid:
            account_status = (
                user['account_status'] or 'Active'
            ).strip().lower()

            if account_status != 'active':
                flash(
                    'Your account is suspended or deactivated. '
                    'Please contact the Admin.',
                    'error'
                )
                return redirect(url_for('login'))

            session.clear()

            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']

            print("LOGIN SUCCESS")
            print("USER:", user['name'])
            print("ROLE:", user['role'])

            role = user['role'].strip().lower()

            print("NORMALIZED LOGIN ROLE:", repr(role))
            print("SESSION ROLE:", repr(session.get('user_role')))

            # Define dashboard mapping first
            dashboard_map = {
                'admin': 'dashboard',
                'resource manager': 'resource_dashboard',
                'medical officer': 'medical_dashboard',
                'field responder': 'field_dashboard'
            }

            # Now access dashboard_map
            endpoint = dashboard_map.get(role)

            print("REDIRECT ENDPOINT:", endpoint)

            if endpoint:
                return redirect(url_for(endpoint))

            flash('No dashboard is configured for this role.', 'error')
            return redirect(url_for('login'))

            if endpoint:
                return redirect(url_for(endpoint))

            flash('No dashboard is configured for this role.', 'error')
            return redirect(url_for('login'))

        else:
            print("LOGIN FAILED")
            print("USER FOUND:", bool(user))
            flash('Invalid email or password.', 'error')

    return render_template('login.html')



@app.route('/signup', methods=['GET', 'POST'])
def signup():

    if request.method == 'POST':

        name = request.form.get('fullname', '').strip()
        email = request.form.get('email', '').strip().lower()
        role = request.form.get('role', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        print("SIGNUP ATTEMPT:", email)
        print("DATABASE USED:", DATABASE)

        # Check required fields
        if not name or not email or not password or not role:
            flash('All fields are required.', 'warning')
            print("SIGNUP FAILED: Missing fields")
            return render_template('signup.html')

        # Check password confirmation
        if password != confirm_password:
            flash(
                'Passwords do not match. Please enter the same password in both fields.',
                'warning'
            )
            print("SIGNUP FAILED: Password mismatch")
            return render_template('signup.html')

        # Validate role
        allowed_roles = [
            'Admin',
            'Resource Manager',
            'Medical Officer',
            'Field Responder'
        ]

        if role not in allowed_roles:
            flash('Invalid role selected.', 'error')
            print("SIGNUP FAILED: Invalid role")
            return render_template('signup.html')

        # Check password strength
        if not is_strong_password(password):
            flash(
                'Weak password! Use uppercase, lowercase, number and special character.',
                'error'
            )
            print("SIGNUP FAILED: Weak password")
            return render_template('signup.html')

        try:
            with get_db() as conn:

                # Check existing account
                existing = conn.execute(
                    'SELECT id FROM users WHERE LOWER(email) = ?',
                    (email,)
                ).fetchone()

                if existing:
                    flash(
                        'Account already exists. Please login.',
                        'warning'
                    )
                    print("SIGNUP FAILED: Duplicate email")
                    return redirect(url_for('login'))

                # Generate password hash
                password_hash = generate_password_hash(password)

                # Save new account
                conn.execute("""
                    INSERT INTO users
                    (name, email, password_hash, operator_id, role)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    name,
                    email,
                    password_hash,
                    f"OP-{abs(hash(email)) % 9000 + 1000}-A",
                    role
                ))

                conn.commit()

                saved = conn.execute(
                    'SELECT id, name, email, role FROM users WHERE email = ?',
                    (email,)
                ).fetchone()

                print(
                    "ACCOUNT SAVED:",
                    dict(saved) if saved else None
                )

            # Registration success
            flash(
                'Registration successful! Please login to access your dashboard.',
                'success'
            )
            return redirect(url_for('login'))

        except Exception as e:
            print("SIGNUP ERROR:", repr(e))
            flash(
                'Registration failed. Check server terminal.',
                'error'
            )
            return render_template('signup.html')

    return render_template('signup.html')


@app.route('/admin/staff/add', methods=['POST'])
@login_required
def admin_add_staff():

    # Only Admin can add staff
    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Access denied. Admin permission required.', 'error')
        return redirect(url_for('login'))

    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip().lower()
    role = request.form.get('role', '').strip()
    password = request.form.get('password', '')
    confirm_password = request.form.get('confirm_password', '')
    location = request.form.get('assigned_location', '').strip()

    allowed_roles = [
        'Medical Officer',
        'Field Responder',
        'Resource Manager'
    ]

    if not all([name, email, role, password, confirm_password]):
        flash('Please fill in all required fields.', 'warning')
        return redirect(url_for('admin_staff_management'))

    if role not in allowed_roles:
        flash('Invalid staff role selected.', 'error')
        return redirect(url_for('admin_staff_management'))

    if password != confirm_password:
        flash('Passwords do not match.', 'warning')
        return redirect(url_for('admin_staff_management'))

    if not is_strong_password(password):
        flash(
            'Weak password! Use uppercase, lowercase, number and special character.',
            'error'
        )
        return redirect(url_for('admin_staff_management'))

    try:
        with get_db() as conn:

            existing = conn.execute(
                'SELECT id FROM users WHERE LOWER(email) = ?',
                (email,)
            ).fetchone()

            if existing:
                flash('An account with this email already exists.', 'warning')
                return redirect(url_for('admin_staff_management'))

            password_hash = generate_password_hash(password)

            operator_id = f"OP-{abs(hash(email)) % 9000 + 1000}-A"

            conn.execute("""
                INSERT INTO users
                (name, email, password_hash, operator_id, role,
                 assigned_location)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name,
                email,
                password_hash,
                operator_id,
                role,
                location or None
            ))

            conn.commit()

        flash('New staff member registered successfully!', 'success')

    except Exception as e:
        print("ADMIN ADD STAFF ERROR:", repr(e))
        flash('Could not register staff member. Check the server terminal.', 'error')

    return redirect(url_for('admin_staff_management'))



@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))




# =========================================================
# ADMIN DASHBOARD - STAFF AND OPERATIONS MONITORING
# =========================================================

@app.route('/dashboard')
@login_required
def dashboard():

    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Only Admin can access this dashboard.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:

        # Emergency Requests
        emergency_requests = conn.execute("""
            SELECT id, name, phone, emergency_type, location,
                   people_affected, description, status, created_at
            FROM EmergencyRequests
            ORDER BY id DESC
        """).fetchall()

        # Available Resources
        resources = conn.execute("""
            SELECT id, name, total_qty, reserved_qty,
                   (total_qty - reserved_qty) AS available_qty, unit
            FROM resources
            WHERE total_qty > reserved_qty
            ORDER BY name
        """).fetchall()

        resource_count = conn.execute("""
            SELECT COUNT(*) FROM resources
            WHERE total_qty > reserved_qty
        """).fetchone()[0]

        emergency_count = conn.execute("""
            SELECT COUNT(*) FROM EmergencyRequests
            WHERE LOWER(COALESCE(status, 'Pending')) = 'pending'
        """).fetchone()[0]

        # Fetch registered staff members
        staff = conn.execute("""
            SELECT id, name, email, operator_id, role
            FROM users
            WHERE LOWER(REPLACE(TRIM(role), '_', ' ')) IN (
                'medical officer',
                'field responder',
                'resource manager'
            )
            ORDER BY role, name
        """).fetchall()

        # Separate staff by role
        medical_officers = [
            person for person in staff
            if person['role'].strip().lower().replace('_', ' ') == 'medical officer'
        ]

        field_responders = [
            person for person in staff
            if person['role'].strip().lower().replace('_', ' ') == 'field responder'
        ]

        resource_managers = [
            person for person in staff
            if person['role'].strip().lower().replace('_', ' ') == 'resource manager'
        ]

        # Staff counts
        medical_officer_count = len(medical_officers)
        field_responder_count = len(field_responders)
        resource_manager_count = len(resource_managers)
        total_staff_count = len(staff)

        # Keep the existing map working
        map_requests = [
            {
                "id": item["id"],
                "type": item["emergency_type"],
                "location": item["location"],
                "status": item["status"] or "Pending"
            }
            for item in emergency_requests
        ]

    return render_template(
        "dashboard.html",
        emergency_requests=emergency_requests,
        map_requests=map_requests,
        resources=resources,
        emergency_count=emergency_count,
        resource_count=resource_count,

        # Staff monitoring data
        staff=staff,
        medical_officers=medical_officers,
        field_responders=field_responders,
        resource_managers=resource_managers,
        total_staff_count=total_staff_count,
        medical_officer_count=medical_officer_count,
        field_responder_count=field_responder_count,
        resource_manager_count=resource_manager_count
    )


@app.route('/admin/staff')
@login_required
def admin_staff_management():

    # Only Admin can manage staff
    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Access denied. Admin permission required.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:
        staff = conn.execute("""
            SELECT
                id,
                name,
                email,
                operator_id,
                role,
                assigned_location,
                account_status,
                created_at
            FROM users
            WHERE LOWER(REPLACE(TRIM(role), '_', ' ')) IN (
                'medical officer',
                'field responder',
                'resource manager'
            )
            ORDER BY role, name
        """).fetchall()

    return render_template(
        'admin_staff.html',
        staff=staff
    )

@app.route('/admin/staff/update-location/<int:staff_id>', methods=['POST'])
@login_required
def update_staff_location(staff_id):

    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Access denied. Admin permission required.', 'error')
        return redirect(url_for('login'))

    location = request.form.get('assigned_location', '').strip()

    if not location:
        flash('Please enter a staff location.', 'warning')
        return redirect(url_for('admin_staff_management'))

    with get_db() as conn:
        conn.execute("""
            UPDATE users
            SET assigned_location = ?
            WHERE id = ?
              AND LOWER(REPLACE(TRIM(role), '_', ' ')) IN (
                  'medical officer',
                  'field responder',
                  'resource manager'
              )
        """, (location, staff_id))

        conn.commit()

    flash('Staff location updated successfully.', 'success')
    return redirect(url_for('admin_staff_management'))


@app.route('/resource-dashboard')
@login_required
def resource_dashboard():

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'resource manager']:
        flash('Access denied.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:
    # 1. Available Resources
        available_resources = conn.execute("""
            SELECT COALESCE(
                SUM(COALESCE(total_qty, 0) - COALESCE(reserved_qty, 0)),
                0
            )
            FROM resources
        """).fetchone()[0]


        # 2. Allocated Resources
        allocated_resources = conn.execute("""
            SELECT COALESCE(SUM(reserved_qty), 0)
            FROM resources
        """).fetchone()[0]


        # 3. Total Resource Categories
        resource_categories = conn.execute("""
            SELECT COUNT(DISTINCT category)
            FROM resources
            WHERE category IS NOT NULL
            AND TRIM(category) != ''
        """).fetchone()[0]

        allocated_resources = conn.execute("""
            SELECT COALESCE(SUM(reserved_qty), 0)
            FROM resources
        """).fetchone()[0]

        resource_categories = conn.execute("""
            SELECT COUNT(DISTINCT category)
            FROM resources
            WHERE category IS NOT NULL
              AND TRIM(category) != ''
        """).fetchone()[0]

    return render_template(
        'resource_dashboard.html',
        available_resources=available_resources,
        allocated_resources=allocated_resources,
        resource_categories=resource_categories
    )






@app.route('/medical_dashboard')
@login_required
def medical_dashboard():

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to access the Medical Dashboard.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:

        # Emergency statistics
        total_requests = conn.execute("""
            SELECT COUNT(*) FROM EmergencyRequests
        """).fetchone()[0]

        pending_requests = conn.execute("""
            SELECT COUNT(*) FROM EmergencyRequests
            WHERE LOWER(COALESCE(status, 'pending')) = 'pending'
        """).fetchone()[0]

        assigned_requests = conn.execute("""
            SELECT COUNT(*) FROM EmergencyRequests
            WHERE LOWER(COALESCE(status, '')) = 'assigned'
        """).fetchone()[0]

        # Patient statistics
        total_patients = conn.execute("""
            SELECT COUNT(*) FROM PatientRecords
        """).fetchone()[0]

        admitted_patients = conn.execute("""
            SELECT COUNT(*) FROM PatientRecords
            WHERE LOWER(COALESCE(treatment_status, '')) = 'admitted'
        """).fetchone()[0]

        under_treatment_patients = conn.execute("""
            SELECT COUNT(*) FROM PatientRecords
            WHERE LOWER(COALESCE(treatment_status, '')) = 'under treatment'
        """).fetchone()[0]

        discharged_patients = conn.execute("""
            SELECT COUNT(*) FROM PatientRecords
            WHERE LOWER(COALESCE(treatment_status, '')) = 'discharged'
        """).fetchone()[0]

        # Medical inventory
        medical_resources = conn.execute("""
            SELECT
                id,
                name,
                category,
                total_qty,
                reserved_qty,
                (total_qty - reserved_qty) AS available_qty,
                unit
            FROM resources
            WHERE LOWER(category) LIKE '%medical%'
               OR LOWER(name) LIKE '%medical%'
               OR LOWER(name) LIKE '%oxygen%'
               OR LOWER(name) LIKE '%trauma%'
            ORDER BY name
        """).fetchall()

        medical_stock = sum(
            item['available_qty'] for item in medical_resources
        )

        # Recent emergency reports
        recent_requests = conn.execute("""
            SELECT *
            FROM EmergencyRequests
            ORDER BY id DESC
            LIMIT 10
        """).fetchall()

    return render_template(
        'medical_dashboard.html',
        total_requests=total_requests,
        pending_requests=pending_requests,
        assigned_requests=assigned_requests,
        total_patients=total_patients,
        admitted_patients=admitted_patients,
        under_treatment_patients=under_treatment_patients,
        discharged_patients=discharged_patients,
        medical_resources=medical_resources,
        medical_stock=medical_stock,
        recent_requests=recent_requests
    )

   





@app.route('/field-dashboard')
@login_required
def field_dashboard():

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'field responder']:
        flash('Access denied.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:

        pending_requests = conn.execute("""
            SELECT COUNT(*)
            FROM EmergencyRequests
            WHERE LOWER(COALESCE(status, 'pending')) = 'pending'
        """).fetchone()[0]

        assigned_requests = conn.execute("""
            SELECT COUNT(*)
            FROM EmergencyRequests
            WHERE LOWER(COALESCE(status, '')) = 'assigned'
        """).fetchone()[0]

        completed_requests = conn.execute("""
            SELECT COUNT(*)
            FROM EmergencyRequests
            WHERE LOWER(COALESCE(status, '')) = 'resolved'
        """).fetchone()[0]

        recent_requests = conn.execute("""
            SELECT *
            FROM EmergencyRequests
            ORDER BY id DESC
            LIMIT 10
        """).fetchall()

    return render_template(
        'field_dashboard.html',
        pending_requests=pending_requests,
        assigned_requests=assigned_requests,
        completed_requests=completed_requests,
        recent_requests=recent_requests
    )




@app.route('/emergency-request/<int:request_id>')
@login_required
def emergency_request_details(request_id):
    with get_db() as conn:
        emergency = conn.execute("""
            SELECT *
            FROM EmergencyRequests
            WHERE id = ?
        """, (request_id,)).fetchone()

        resources = conn.execute("""
            SELECT id, name, total_qty, reserved_qty,
                   (total_qty - reserved_qty) AS available_qty, unit
            FROM resources
            WHERE total_qty > reserved_qty
            ORDER BY name
        """).fetchall()

    if emergency is None:
        flash("Emergency request not found.", "error")
        return redirect(url_for("dashboard"))

    return render_template(
        "emergency_request_details.html",
        item=emergency,
        resources=resources
    )





@app.route('/allocations')
@login_required
def allocations():
    with get_db() as conn:
        allocations_data = conn.execute("""
            SELECT
                a.id,
                a.allocation_id,
                COALESCE(a.emergency_request_id, a.incident_id) AS incident_id,
                a.resource_id,
                a.quantity,
                a.priority AS urgency_level,
                a.status,
                a.assigned_unit,
                a.calculated_cost,
                strftime('%d-%m-%Y', a.created_at) AS allocation_date,
                COALESCE(er.emergency_type, i.title) AS emergency_type,
                COALESCE(er.location, i.sector) AS emergency_location,
                r.name AS resource_name,
                d.name AS stock_location
            FROM allocations AS a
            LEFT JOIN EmergencyRequests AS er
                ON a.emergency_request_id = er.id
            LEFT JOIN incidents AS i
                ON a.incident_id = i.id
            LEFT JOIN resources AS r
                ON a.resource_id = r.id
            LEFT JOIN depots AS d
                ON a.depot_id = d.id
            ORDER BY a.id DESC
        """).fetchall()

    return render_template(
        'allocations.html',
        allocations=allocations_data
    )






@app.route('/allocate', methods=['POST'])
@login_required
def create_allocation():
    incident_id = request.form.get('incident_id', '').strip()
    depot_id = request.form.get('depot_id', '').strip()

    try:
        qty = int(request.form.get('qty', '0'))
    except (TypeError, ValueError):
        qty = 0

    if not incident_id or not depot_id or qty < 1:
        flash('Select a valid incident, depot and quantity.', 'error')
        return redirect(url_for('matching'))

    try:
        with get_db() as conn:
            inc = conn.execute(
                'SELECT * FROM incidents WHERE id = ?',
                (incident_id,)
            ).fetchone()

            depot = conn.execute(
                'SELECT * FROM depots WHERE id = ?',
                (depot_id,)
            ).fetchone()

            if not inc or not depot:
                flash('The selected incident or depot was not found.', 'error')
                return redirect(url_for('matching'))

            if inc['status'].lower() != 'unallocated':
                flash('This incident has already been assigned or processed.', 'warning')
                return redirect(url_for('matching'))

            # Find resources belonging to the selected depot.
            resources = conn.execute("""
                SELECT *
                FROM resources
                WHERE depot_id = ?
                  AND total_qty - reserved_qty >= ?
                ORDER BY total_qty - reserved_qty DESC
            """, (depot['id'], qty)).fetchall()

            if not resources:
                flash(
                    'No resource at this depot has enough available stock.',
                    'error'
                )
                return redirect(url_for('matching'))

            # Prefer a resource matching the incident's requested resource.
            resource = next(
                (
                    r for r in resources
                    if r['category']
                    and inc['resource_type']
                    and (
                        r['category'].lower() == inc['resource_type'].lower()
                        or inc['resource_type'].lower() in r['category'].lower()
                        or r['category'].lower() in inc['resource_type'].lower()
                    )
                ),
                None
            )

            if resource is None:
                flash(
                    'No matching resource category with sufficient stock was found at this depot.',
                    'error'
                )
                return redirect(url_for('matching'))

            alloc_code = (
                f"ALC-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
            )

            # Use the existing routing function when its nodes are available.
            depot_node = (
                'DEPOT_CENTRAL' if depot['id'] == 1
                else 'DEPOT_EAST' if depot['id'] == 2
                else 'DEPOT_VALLEY'
            )

            sector = inc['sector'] or ''
            sector_node = (
                'SEC_4A' if '4A' in sector
                else 'SEC_2B' if '2B' in sector
                else 'SEC_7F'
            )

            penalties = {}
            if inc['corridor_hazard'] == 'water_washout':
                penalties[('J_BALLUPUR', 'SEC_4A')] = 3.5

            cost, path = dijkstra_penalty_path(
                depot_node, sector_node, penalties
            )
            final_cost = round(cost, 1) if cost != float('inf') else 25.0

            conn.execute("""
                INSERT INTO allocations (
                    allocation_id, incident_id, depot_id, resource_id,
                    quantity, priority, assigned_unit, status, calculated_cost
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                alloc_code,
                inc['id'],
                depot['id'],
                resource['id'],
                qty,
                inc['priority'],
                'Relief Unit',
                'Dispatched',
                final_cost
            ))

            conn.execute("""
                UPDATE resources
                SET reserved_qty = reserved_qty + ?
                WHERE id = ?
            """, (qty, resource['id']))

            conn.execute("""
                UPDATE incidents
                SET status = 'processing'
                WHERE id = ?
            """, (inc['id'],))

            conn.execute("""
                INSERT INTO audit_logs (user_id, action_text, target_entity)
                VALUES (?, ?, ?)
            """, (
                session.get('user_id'),
                'Dispatched allocation ' + alloc_code
                + ' via ' + ' -> '.join(path),
                sector
            ))

            conn.commit()

    except (sqlite3.Error, KeyError, TypeError) as e:
        app.logger.exception("Allocation creation failed")
        flash('Allocation failed. Check the Flask terminal for details.', 'error')
        return redirect(url_for('matching'))

    flash(
        f'Allocation {alloc_code} dispatched. Routing cost: {final_cost}.',
        'success'
    )
    return redirect(url_for('allocations'))


@app.route('/analytics')
@login_required
def analytics():
    return render_template('analytics.html')

@app.route('/map')
@login_required
def map_view():
    with get_db() as conn:
        raw_requests = conn.execute("""
            SELECT
                e.*,
                u.name AS responder_name,
                u.operator_id AS responder_code
            FROM EmergencyRequests e
            LEFT JOIN users u ON e.assigned_responder_id = u.id
            WHERE LOWER(COALESCE(e.status, 'Pending')) != 'resolved'
            ORDER BY e.id DESC
        """).fetchall()

        depots = conn.execute("""
            SELECT id, depot_code, name, location, lat, lng
            FROM depots
            WHERE lat != 0 AND lng != 0
            ORDER BY id
        """).fetchall()

    emergency_list = []
    for req in raw_requests:
        lat, lng = req['lat'], req['lng']
        if lat is None or lng is None:
            lat, lng = resolve_coordinates(req['location'])
        emergency_list.append({
            "id": req["id"],
            "name": req["name"],
            "phone": req["phone"],
            "emergency_type": req["emergency_type"],
            "location": req["location"],
            "people_affected": req["people_affected"],
            "description": req["description"],
            "status": req["status"] or "Pending",
            "lat": lat,
            "lng": lng,
            "responder_name": req["responder_name"],
            "responder_code": req["responder_code"],
            "responder_lat": req["responder_lat"],
            "responder_lng": req["responder_lng"]
        })

    depot_list = [dict(d) for d in depots]

    return render_template(
        'map.html',
        emergency_requests=emergency_list,
        depots=depot_list
    )


@app.route('/api/responder/update-location', methods=['POST'])
@login_required
def update_responder_location():
    data = request.get_json(silent=True) or {}
    request_id = data.get('request_id')
    lat = data.get('lat')
    lng = data.get('lng')

    if not request_id or lat is None or lng is None:
        return jsonify({"error": "Missing coordinates"}), 400

    with get_db() as conn:
        conn.execute("""
            UPDATE EmergencyRequests
            SET responder_lat = ?, responder_lng = ?
            WHERE id = ?
        """, (float(lat), float(lng), int(request_id)))
        conn.commit()

    return jsonify({"status": "updated"})



@app.route('/matching')
@login_required
def matching():
    with get_db() as conn:
        open_incidents = conn.execute("""
            SELECT *
            FROM incidents
            WHERE LOWER(status) = 'unallocated'
            ORDER BY
                CASE priority
                    WHEN 'P-1' THEN 1
                    WHEN 'P-2' THEN 2
                    WHEN 'P-3' THEN 3
                    ELSE 4
                END,
                id DESC
        """).fetchall()

        depots = conn.execute("""
            SELECT *
            FROM depots
            ORDER BY id
        """).fetchall()

        resources = conn.execute("""
            SELECT *
            FROM resources
            ORDER BY id
        """).fetchall()

    return render_template(
        'matching.html',
        open_incidents=open_incidents,
        depots=depots,
        resources=resources
    )




@app.route('/new-request', methods=['GET', 'POST'])
@login_required
def new_request():
    if request.method == 'POST':
        sector = request.form.get('sector', '').strip()
        title = request.form.get('title', '').strip()
        incident_type = request.form.get('incident_type', '').strip()
        resource_type = request.form.get('resource_type', '').strip()
        description = request.form.get('description', '').strip()
        priority = request.form.get('priority', 'P-2').strip()

        try:
            quantity = int(request.form.get('quantity', '0'))
        except (ValueError, TypeError):
            quantity = 0

        if not sector or not title or not incident_type or not resource_type or quantity < 1:
            flash('Please complete all required fields.', 'error')
            return render_template('new_request.html')

        incident_code = f"INC-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

        try:
            with get_db() as conn:
                conn.execute("""
                    INSERT INTO incidents (
                        incident_code,
                        title,
                        sector,
                        incident_type,
                        resource_type,
                        quantity,
                        priority,
                        status,
                        description
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'unallocated', ?)
                """, (
                    incident_code,
                    title,
                    sector,
                    incident_type,
                    resource_type,
                    quantity,
                    priority,
                    description
                ))
                conn.commit()

            flash('Emergency request saved successfully.', 'success')
            return redirect(url_for('matching'))

        except sqlite3.Error:
            app.logger.exception("Unable to save emergency request")
            flash('The request could not be saved. Check the Flask terminal.', 'error')
            return render_template('new_request.html')

    return render_template('new_request.html')



@app.route('/recommendations')
@login_required
def recommendations():
    with get_db() as conn:
        active_incidents = conn.execute('SELECT * FROM incidents WHERE status != "resolved"').fetchall()
    return render_template('recommendations.html', incidents=active_incidents)


@app.route('/report', methods=['GET'])
@login_required
def report():

    with get_db() as conn:

        affected_locations = conn.execute("""
            SELECT DISTINCT location
            FROM EmergencyRequests
            WHERE location IS NOT NULL
              AND TRIM(location) != ''
              AND LOWER(COALESCE(status, 'Pending'))
                  NOT IN ('resolved', 'closed', 'completed')
            ORDER BY location ASC
        """).fetchall()

    return render_template(
        'report.html',
        affected_locations=affected_locations
    )


@app.route('/report/submit', methods=['POST'])
@login_required
def submit_report():
    sector = request.form.get('sector', '').strip()
    incident_type = request.form.get('incident_type', '').strip()
    title = request.form.get('title', '').strip()
    resource_type = request.form.get('resource_type', '').strip()
    quantity = int(request.form.get('quantity', 0))
    coordinates = request.form.get('coordinates', '').strip()
    corridor_hazard = request.form.get('corridor_hazard', 'clear')
    priority = request.form.get('priority', 'P-1')
    description = request.form.get('description', '').strip()

    incident_code = f"INC-{abs(hash(title + str(datetime.now()))) % 9000 + 1000}"

    with get_db() as conn:
        conn.execute('''
            INSERT INTO incidents (incident_code, title, sector, incident_type, resource_type, quantity, coordinates, corridor_hazard, priority, status, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'unallocated', ?)
        ''', (incident_code, title, sector, incident_type, resource_type, quantity, coordinates, corridor_hazard, priority, description))
        
        conn.execute('''
            INSERT INTO audit_logs (user_id, action_text, target_entity)
            VALUES (?, ?, ?)
        ''', (session.get('user_id'), 'Logged incident report', f"{incident_code} ({sector})"))
        conn.commit()

    flash(f"Incident {incident_code} successfully queued.", "info")
    return redirect(url_for('requests_view'))

@app.route('/requests')
@login_required
def requests_view():
    with get_db() as conn:
        all_requests = conn.execute('SELECT * FROM incidents ORDER BY id DESC').fetchall()
    return render_template('requests.html', requests=all_requests)

@app.route('/emergency-reports')
@login_required
def emergency_reports():
    with get_db() as conn:
        emergency_requests = conn.execute("""
            SELECT *
            FROM EmergencyRequests
            ORDER BY id DESC
        """).fetchall()

    return render_template(
        'emergency_reports.html',
        emergency_requests=emergency_requests
    )



@app.route('/emergency-reports/<int:request_id>/assign', methods=['POST'])
@login_required
def assign_emergency_resources(request_id):
    try:
        resource_id = int(request.form.get('resource_id', 0))
        quantity = int(request.form.get('quantity', 0))
        responder_id = request.form.get('responder_id')
        responder_id = int(responder_id) if responder_id else None
    except (TypeError, ValueError):
        flash('Please select a valid resource and quantity.', 'error')
        return redirect(url_for('dashboard'))

    if resource_id < 1 or quantity < 1:
        flash('Please select a resource and enter a valid quantity.', 'error')
        return redirect(url_for('dashboard'))

    with get_db() as conn:
        emergency = conn.execute(
            'SELECT * FROM EmergencyRequests WHERE id = ?',
            (request_id,)
        ).fetchone()

        resource = conn.execute("""
            SELECT r.id, r.name, r.depot_id, r.total_qty, r.reserved_qty, d.lat, d.lng
            FROM resources r
            LEFT JOIN depots d ON r.depot_id = d.id
            WHERE r.id = ?
        """, (resource_id,)).fetchone()

        if not emergency or not resource:
            flash('Emergency request or resource not found.', 'error')
            return redirect(url_for('dashboard'))

        available = resource['total_qty'] - resource['reserved_qty']
        if quantity > available:
            flash(f'Only {available} units are available.', 'error')
            return redirect(url_for('dashboard'))

        if (emergency['status'] or '').lower() in ('assigned', 'resolved'):
            flash('This emergency request has already been processed.', 'warning')
            return redirect(url_for('dashboard'))

        if not responder_id:
            responder = conn.execute("""
                SELECT id, name FROM users
                WHERE LOWER(REPLACE(TRIM(role), '_', ' ')) = 'field responder'
                ORDER BY id ASC LIMIT 1
            """).fetchone()
            responder_id = responder['id'] if responder else None
            responder_name = responder['name'] if responder else 'Field Unit'
        else:
            resp_row = conn.execute('SELECT name FROM users WHERE id = ?', (responder_id,)).fetchone()
            responder_name = resp_row['name'] if resp_row else 'Field Unit'

        start_lat = resource['lat'] if resource['lat'] else 30.3165
        start_lng = resource['lng'] if resource['lng'] else 78.0322

        # Ensure a valid incident_id exists for the foreign key constraint
        fallback_incident = conn.execute('SELECT id FROM incidents ORDER BY id ASC LIMIT 1').fetchone()
        if not fallback_incident:
            cur = conn.execute("""
                INSERT INTO incidents (incident_code, title, sector, incident_type, resource_type, quantity)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (f"INC-ER-{request_id}", emergency['emergency_type'], emergency['location'],
                  emergency['emergency_type'], resource['name'], quantity))
            fallback_incident_id = cur.lastrowid
        else:
            fallback_incident_id = fallback_incident['id']

        depot_id = resource['depot_id'] if resource['depot_id'] else 1
        alloc_code = f"ALC-{request_id}-{datetime.now().strftime('%H%M%S')}"

        conn.execute("""
            UPDATE resources
            SET reserved_qty = reserved_qty + ?
            WHERE id = ?
        """, (quantity, resource_id))

        conn.execute("""
            UPDATE EmergencyRequests
            SET status = 'Assigned',
                assigned_responder_id = ?,
                responder_lat = ?,
                responder_lng = ?
            WHERE id = ?
        """, (responder_id, start_lat, start_lng, request_id))

        conn.execute("""
            INSERT INTO allocations (
                allocation_id, incident_id, emergency_request_id, depot_id,
                resource_id, quantity, priority, assigned_unit, status, calculated_cost
            )
            VALUES (?, ?, ?, ?, ?, ?, 'P-1', ?, 'Dispatched', 15.0)
        """, (
            alloc_code, fallback_incident_id, request_id, depot_id,
            resource_id, quantity, responder_name
        ))

        conn.commit()

    flash('Resources and field responder assigned successfully.', 'success')
    return redirect(url_for('dashboard')) 


@app.route('/emergency-reports/<int:request_id>/delete', methods=['POST'])
@login_required
def delete_emergency_request(request_id):
    with get_db() as conn:
        emergency = conn.execute(
            'SELECT id FROM EmergencyRequests WHERE id = ?',
            (request_id,)
        ).fetchone()

        if not emergency:
            flash('Emergency request not found.', 'error')
            return redirect(url_for('dashboard'))

        conn.execute(
            'DELETE FROM EmergencyRequests WHERE id = ?',
            (request_id,)
        )
        conn.commit()

    flash('Emergency request deleted successfully.', 'success')
    return redirect(url_for('dashboard'))


RESOURCE_CATEGORIES = [
    "Food & Water",
    "Medical Supplies",
    "Rescue Equipment",
    "Shelter",
    "Blankets & Clothes",
    "Transport",
    "Ambulance",
    "Safety Equipment",
    "Hygiene Supplies",
    "Power & Lighting",
    "Communication",
    "Baby Supplies"
]

RESOURCE_UNITS = [
    "Pieces", "Units", "Kits", "Boxes",
    "Packets", "Litres", "Bottles",
    "Vehicles", "Cylinders", "Sets"
]


def get_or_create_resource_location(conn, location):
    depot = conn.execute("""
        SELECT id FROM depots
        WHERE LOWER(TRIM(location)) = LOWER(TRIM(?))
    """, (location,)).fetchone()

    if depot:
        return depot["id"]

    depot_code = "LOC-" + uuid.uuid4().hex[:10].upper()

    cursor = conn.execute("""
        INSERT INTO depots
        (depot_code, name, location, lat, lng)
        VALUES (?, ?, ?, 0, 0)
    """, (depot_code, location, location))

    return cursor.lastrowid


@app.route('/resources')
@login_required
def resources_view():

    with get_db() as conn:

        inventory = conn.execute("""
            SELECT
                r.id,
                r.sku,
                r.name,
                r.category,
                r.total_qty,
                r.reserved_qty,
                MAX(r.total_qty - r.reserved_qty, 0)
                    AS available_qty,
                r.unit,
                r.last_updated,
                d.location
            FROM resources r
            LEFT JOIN depots d ON r.depot_id = d.id
            ORDER BY r.id DESC
        """).fetchall()

        stats = conn.execute("""
            SELECT
                COALESCE(SUM(total_qty), 0) AS total,
                COALESCE(SUM(reserved_qty), 0) AS assigned,
                COALESCE(SUM(
                    MAX(total_qty - reserved_qty, 0)
                ), 0) AS available
            FROM resources
        """).fetchone()

        chart_data = conn.execute("""
            SELECT
                category,
                SUM(MAX(total_qty - reserved_qty, 0)) AS available,
                SUM(reserved_qty) AS assigned
            FROM resources
            GROUP BY category
        """).fetchall()

    return render_template(
        'resources.html',
        inventory=inventory,
        total_stock=stats['total'],
        available_stock=stats['available'],
        assigned_stock=stats['assigned'],
        category_count=len(chart_data),
        categories=RESOURCE_CATEGORIES,
        units=RESOURCE_UNITS,
        chart_labels=[r['category'] for r in chart_data],
        chart_available=[r['available'] for r in chart_data],
        chart_assigned=[r['assigned'] for r in chart_data]
    )


@app.route('/resources/add', methods=['POST'])
@login_required
def add_resource():

    name = request.form.get('resource_name', '').strip()
    category = request.form.get('category', '').strip()
    location = request.form.get('location', '').strip()
    unit = request.form.get('unit', '').strip()

    try:
        total = int(request.form.get('total_qty', 0))
        assigned = int(request.form.get('reserved_qty', 0))
    except ValueError:
        flash("Enter valid resource quantities.", "error")
        return redirect(url_for('resources_view'))

    if not name or not location:
        flash("Resource name and location are required.", "error")
        return redirect(url_for('resources_view'))

    if category not in RESOURCE_CATEGORIES or unit not in RESOURCE_UNITS:
        flash("Select a valid category and unit.", "error")
        return redirect(url_for('resources_view'))

    if total < 0 or assigned < 0 or assigned > total:
        flash("Invalid quantity. Assigned cannot exceed total.", "error")
        return redirect(url_for('resources_view'))

    try:
        with get_db() as conn:

            depot_id = get_or_create_resource_location(
                conn, location
            )

            sku = "RES-" + uuid.uuid4().hex[:8].upper()

            conn.execute("""
                INSERT INTO resources
                (
                    sku, name, category, depot_id,
                    total_qty, reserved_qty, unit, last_updated
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (
                sku, name, category, depot_id,
                total, assigned, unit
            ))

        flash("Resource added successfully!", "success")

    except sqlite3.Error:
        app.logger.exception("Could not add resource")
        flash("Unable to save resource.", "error")

    return redirect(url_for('resources_view'))


@app.route('/resources/<int:resource_id>/update',
           methods=['POST'])
@login_required
def update_resource(resource_id):

    name = request.form.get('resource_name', '').strip()
    category = request.form.get('category', '').strip()
    location = request.form.get('location', '').strip()
    unit = request.form.get('unit', '').strip()

    try:
        total = int(request.form.get('total_qty', 0))
        assigned = int(request.form.get('reserved_qty', 0))
    except ValueError:
        flash("Enter valid quantities.", "error")
        return redirect(url_for('resources_view'))

    if (not name or not location
        or category not in RESOURCE_CATEGORIES
        or unit not in RESOURCE_UNITS
        or total < 0 or assigned < 0 or assigned > total):

        flash("Please check all resource details.", "error")
        return redirect(url_for('resources_view'))

    try:
        with get_db() as conn:

            existing = conn.execute("""
                SELECT id FROM resources WHERE id = ?
            """, (resource_id,)).fetchone()

            if not existing:
                flash("Resource not found.", "error")
                return redirect(url_for('resources_view'))

            depot_id = get_or_create_resource_location(
                conn, location
            )

            conn.execute("""
                UPDATE resources
                SET name = ?,
                    category = ?,
                    depot_id = ?,
                    total_qty = ?,
                    reserved_qty = ?,
                    unit = ?,
                    last_updated = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                name, category, depot_id,
                total, assigned, unit, resource_id
            ))

        flash("Resource updated successfully!", "success")

    except sqlite3.Error:
        app.logger.exception("Resource update failed")
        flash("Unable to update resource.", "error")

    return redirect(url_for('resources_view'))


@app.route('/resources/<int:resource_id>/delete',
           methods=['POST'])
@login_required
def delete_resource(resource_id):

    try:
        with get_db() as conn:

            conn.execute("""
                DELETE FROM resources WHERE id = ?
            """, (resource_id,))

        flash("Resource deleted successfully!", "success")

    except sqlite3.IntegrityError:
        flash(
            "This resource has allocation records and cannot be deleted.",
            "warning"
        )

    except sqlite3.Error:
        app.logger.exception("Resource deletion failed")
        flash("Unable to delete resource.", "error")

    return redirect(url_for('resources_view'))



@app.route('/resource-report')
@login_required
def resource_report():
    with get_db() as conn:
        resources = conn.execute("""
            SELECT
                r.sku AS resource_id,
                r.name AS resource_name,

                CASE LOWER(TRIM(r.category))
                    WHEN 'water' THEN 'Food & Water'
                    WHEN 'food' THEN 'Food & Water'
                    WHEN 'food_water' THEN 'Food & Water'
                    WHEN 'food & water' THEN 'Food & Water'
                    WHEN 'medical' THEN 'Medical Supplies'
                    WHEN 'medical supplies' THEN 'Medical Supplies'
                    WHEN 'rescue' THEN 'Rescue Equipment'
                    WHEN 'rescue equipment' THEN 'Rescue Equipment'
                    WHEN 'shelter' THEN 'Shelter'
                    WHEN 'blankets & clothes' THEN 'Blankets & Clothes'
                    WHEN 'transport' THEN 'Transport'
                    WHEN 'ambulance' THEN 'Ambulance'
                    WHEN 'safety equipment' THEN 'Safety Equipment'
                    WHEN 'hygiene supplies' THEN 'Hygiene Supplies'
                    WHEN 'power' THEN 'Power & Lighting'
                    WHEN 'power & lighting' THEN 'Power & Lighting'
                    WHEN 'communication' THEN 'Communication'
                    WHEN 'baby supplies' THEN 'Baby Supplies'
                    ELSE r.category
                END AS category,
                
                r.sku AS resource_id,
                r.name AS resource_name,
                d.name AS location,
                r.total_qty AS total_stock,
                r.reserved_qty AS assigned_qty,

                MAX(r.total_qty - r.reserved_qty, 0)
                    AS available_qty,

                r.unit AS unit,

                COALESCE(d.name, 'Depot not assigned')
                    AS depot_name,

                COALESCE(d.location, 'Location not recorded')
                    AS depot_location,

                CASE
                    WHEN r.total_qty - r.reserved_qty <= 0
                        THEN 'Out of Stock'
                    WHEN r.total_qty > 0
                         AND (r.total_qty - r.reserved_qty) * 1.0
                             / r.total_qty <= 0.20
                        THEN 'Low Stock'
                    ELSE 'Available'
                END AS status

            FROM resources AS r
            LEFT JOIN depots AS d
                ON r.depot_id = d.id

            ORDER BY
                CASE LOWER(TRIM(r.category))
                    WHEN 'water' THEN 1
                    WHEN 'food' THEN 1
                    WHEN 'medical' THEN 2
                    WHEN 'rescue' THEN 3
                    WHEN 'shelter' THEN 4
                    WHEN 'blankets & clothes' THEN 5
                    WHEN 'transport' THEN 6
                    WHEN 'ambulance' THEN 7
                    WHEN 'safety equipment' THEN 8
                    WHEN 'hygiene supplies' THEN 9
                    WHEN 'power' THEN 10
                    WHEN 'communication' THEN 11
                    WHEN 'baby supplies' THEN 12
                    ELSE 13
                END,
                r.name
        """).fetchall()

    return render_template(
        'resource_report.html',
        resources=resources
    )




@app.route('/profile')
@login_required
def profile():
    with get_db() as conn:
        user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        audit_logs = conn.execute('SELECT * FROM audit_logs WHERE user_id = ? ORDER BY id DESC LIMIT 5', (session['user_id'],)).fetchall()
    return render_template('profile.html', user=user, audit_logs=audit_logs)

@app.route('/profile/update', methods=['POST'])
@login_required
def profile_update():
    display_name = request.form.get('display_name', '').strip()
    contact_radio = request.form.get('contact_radio', '').strip()
    password = request.form.get('password', '')

    with get_db() as conn:
        if password:
            pwd_hash = generate_password_hash(password)
            conn.execute('''
                UPDATE users 
                SET name = ?, radio_freq = ?, password_hash = ?
                WHERE id = ?
            ''', (display_name, contact_radio, pwd_hash, session['user_id']))
        else:
            conn.execute('''
                UPDATE users 
                SET name = ?, radio_freq = ?
                WHERE id = ?
            ''', (display_name, contact_radio, session['user_id']))
        conn.commit()

    session['user_name'] = display_name
    flash('Officer command parameters updated.', 'info')
    return redirect(url_for('profile'))

# ---------------------------------------------------------
# RUNNER
# ---------------------------------------------------------


@app.route("/emergency-request")
def emergency_request():
    return render_template("emergency_request.html")


@app.route("/submit-emergency", methods=["POST"])
def submit_emergency():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    emergency_type = request.form.get("emergency_type", "").strip()
    location = request.form.get("location", "").strip()
    description = request.form.get("description", "").strip()

    try:
        people_affected = int(
            request.form.get("people_affected", "1")
        )
    except (ValueError, TypeError):
        flash("Enter a valid number of people.", "error")
        return redirect(url_for("emergency_request"))

    if not all([
        name, phone, emergency_type, location, description
    ]):
        flash("Please complete all required fields.", "error")
        return redirect(url_for("emergency_request"))

    if not phone.isdigit() or len(phone) != 10:
        flash("Enter a valid 10-digit mobile number.", "error")
        return redirect(url_for("emergency_request"))

    if people_affected < 1:
        flash("People affected must be at least 1.", "error")
        return redirect(url_for("emergency_request"))
    lat, lng = resolve_coordinates(location)
    try:
        with get_db() as conn:
            cursor = conn.execute("""
                INSERT INTO EmergencyRequests (
                    name, phone, emergency_type, location,
                    people_affected, description, status, lat ,lng
                )
                VALUES (?, ?, ?, ?, ?, ?, 'Pending',?,?)
            """, (
                name, phone, emergency_type, location,
                people_affected, description,lat,lng
            ))
            request_id = cursor.lastrowid
            conn.commit()

        flash(
            f"Emergency request #{request_id} submitted successfully!",
            "success"
        )

    except sqlite3.Error:
        app.logger.exception("Emergency request could not be saved")
        flash(
            "Unable to save the request. Please check the server terminal.",
            "error"
        )

    return redirect(url_for("emergency_request"))


with get_db() as conn:
    users = conn.execute(
        'SELECT id, name, email, role FROM users'
    ).fetchall()

    for u in users:
        print(dict(u))

with get_db() as conn:
    conn.execute("""
        UPDATE users
        SET role = 'Admin'
        WHERE email = 'tanvi@reliefnet.org'
    """)

    conn.execute("""
        UPDATE users
        SET role = 'Resource Manager'
        WHERE email = 'aditri@reliefnet.org'
    """)

    conn.commit()


# =========================================================
# MEDICAL TEAMS MANAGEMENT
# =========================================================


# =========================================================
# MEDICAL TEAMS MANAGEMENT
# =========================================================

@app.route('/medical-teams')
@login_required
def medical_teams():

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to view medical teams.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:

        # Fetch all medical teams
        teams = conn.execute("""
            SELECT *
            FROM MedicalTeams
            ORDER BY id DESC
        """).fetchall()

        # Calculate team statistics
        stats = conn.execute("""
            SELECT
                COUNT(*) AS total_teams,

                SUM(
                    CASE
                        WHEN LOWER(TRIM(status)) = 'available'
                        THEN 1 ELSE 0
                    END
                ) AS available_teams,

                SUM(
                    CASE
                        WHEN LOWER(TRIM(status)) IN ('busy', 'assigned')
                        THEN 1 ELSE 0
                    END
                ) AS busy_teams

            FROM MedicalTeams
        """).fetchone()

    return render_template(
        'medical_teams.html',
        teams=teams,
        total_teams=stats['total_teams'] or 0,
        available_teams=stats['available_teams'] or 0,
        busy_teams=stats['busy_teams'] or 0,
        can_manage=(role == 'admin')
    )



# ADD MEDICAL TEAM - ADMIN ONLY
@app.route('/medical-teams/add', methods=['POST'])
@login_required
def add_medical_team():

    role = session.get('user_role', '').strip().lower()

    if role != 'admin':
        flash('Only Admin can add medical teams.', 'error')
        return redirect(url_for('medical_teams'))

    team_name = request.form.get('team_name', '').strip()
    team_leader = request.form.get('team_leader', '').strip()
    contact_number = request.form.get('contact_number', '').strip()
    specialization = request.form.get('specialization', '').strip()

    if not team_name or not team_leader:
        flash('Team name and team leader are required.', 'warning')
        return redirect(url_for('medical_teams'))

    try:
        with get_db() as conn:
            conn.execute("""
                INSERT INTO MedicalTeams
                (team_name, team_leader, contact_number, specialization)
                VALUES (?, ?, ?, ?)
            """, (
                team_name,
                team_leader,
                contact_number,
                specialization
            ))
            conn.commit()

        flash('Medical team added successfully.', 'success')

    except sqlite3.Error:
        app.logger.exception("Medical team creation failed")
        flash('Unable to add medical team.', 'error')

    return redirect(url_for('medical_teams'))


# EDIT MEDICAL TEAM - ADMIN ONLY
@app.route('/medical-teams/edit/<int:team_id>', methods=['POST'])
@login_required
def edit_medical_team(team_id):

    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Only Admin can edit medical teams.', 'error')
        return redirect(url_for('medical_teams'))

    team_name = request.form.get('team_name', '').strip()
    team_leader = request.form.get('team_leader', '').strip()
    contact_number = request.form.get('contact_number', '').strip()
    specialization = request.form.get('specialization', '').strip()
    status = request.form.get('status', 'Available').strip()

    if not team_name or not team_leader:
        flash('Team name and team leader are required.', 'warning')
        return redirect(url_for('medical_teams'))

    if status not in ['Available', 'Assigned', 'Unavailable']:
        flash('Invalid team status.', 'error')
        return redirect(url_for('medical_teams'))

    with get_db() as conn:
        result = conn.execute("""
            UPDATE MedicalTeams
            SET team_name = ?,
                team_leader = ?,
                contact_number = ?,
                specialization = ?,
                status = ?
            WHERE id = ?
        """, (
            team_name,
            team_leader,
            contact_number,
            specialization,
            status,
            team_id
        ))

        conn.commit()

    if result.rowcount:
        flash('Medical team updated successfully.', 'success')
    else:
        flash('Medical team not found.', 'error')

    return redirect(url_for('medical_teams'))


# DELETE MEDICAL TEAM - ADMIN ONLY
@app.route('/medical-teams/delete/<int:team_id>', methods=['POST'])
@login_required
def delete_medical_team(team_id):

    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Only Admin can delete medical teams.', 'error')
        return redirect(url_for('medical_teams'))

    try:
        with get_db() as conn:
            conn.execute("""
                DELETE FROM MedicalTeams
                WHERE id = ?
            """, (team_id,))

            conn.commit()

        flash('Medical team deleted successfully.', 'success')

    except sqlite3.IntegrityError:
        flash(
            'This team is linked to patient records and cannot be deleted.',
            'warning'
        )

    except sqlite3.Error:
        app.logger.exception("Medical team deletion failed")
        flash('Unable to delete medical team.', 'error')

    return redirect(url_for('medical_teams'))


# =========================================================
# MEDICAL CAMPS MANAGEMENT
# =========================================================

@app.route('/medical-camps')
@login_required
def medical_camps():

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to view medical camps.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:
        camps = conn.execute("""
            SELECT
                c.*,
                (SELECT COUNT(*)
                 FROM PatientRecords p
                 WHERE p.medical_camp_id = c.id
                   AND LOWER(p.treatment_status) != 'discharged'
                ) AS current_patients
            FROM MedicalCamps c
            ORDER BY c.id DESC
        """).fetchall()

    return render_template(
        'medical_camps.html',
        camps=camps,
        can_manage=(role == 'admin')
    )


# ADD CAMP - ADMIN ONLY
@app.route('/medical-camps/add', methods=['POST'])
@login_required
def add_medical_camp():

    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Only Admin can register medical camps.', 'error')
        return redirect(url_for('medical_camps'))

    camp_name = request.form.get('camp_name', '').strip()
    area = request.form.get('area', '').strip()
    address = request.form.get('address', '').strip()

    try:
        capacity = int(request.form.get('capacity', '0'))
    except (TypeError, ValueError):
        capacity = -1

    if not camp_name or not area or capacity < 1:
        flash('Enter camp name, area and a valid capacity.', 'warning')
        return redirect(url_for('medical_camps'))

    try:
        with get_db() as conn:
            conn.execute("""
                INSERT INTO MedicalCamps
                (camp_name, area, address, capacity, status)
                VALUES (?, ?, ?, ?, 'Active')
            """, (camp_name, area, address, capacity))

            conn.commit()

        flash('Medical camp registered successfully.', 'success')

    except sqlite3.Error:
        app.logger.exception("Medical camp creation failed")
        flash('Unable to register medical camp.', 'error')

    return redirect(url_for('medical_camps'))


# EDIT CAMP - ADMIN ONLY
@app.route('/medical-camps/edit/<int:camp_id>', methods=['POST'])
@login_required
def edit_medical_camp(camp_id):

    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Only Admin can edit medical camps.', 'error')
        return redirect(url_for('medical_camps'))

    camp_name = request.form.get('camp_name', '').strip()
    area = request.form.get('area', '').strip()
    address = request.form.get('address', '').strip()
    status = request.form.get('status', '').strip()

    try:
        capacity = int(request.form.get('capacity', '0'))
    except (TypeError, ValueError):
        capacity = 0

    if not camp_name or not area or capacity < 1:
        flash('Enter valid camp details and capacity.', 'warning')
        return redirect(url_for('medical_camps'))

    if status not in ['Active', 'Full', 'Inactive']:
        flash('Invalid camp status.', 'error')
        return redirect(url_for('medical_camps'))

    with get_db() as conn:

        current = conn.execute("""
            SELECT COUNT(*) AS total
            FROM PatientRecords
            WHERE medical_camp_id = ?
              AND LOWER(treatment_status) != 'discharged'
        """, (camp_id,)).fetchone()

        if not current:
            flash('Unable to verify camp occupancy.', 'error')
            return redirect(url_for('medical_camps'))

        if capacity < current['total']:
            flash('Capacity cannot be lower than current patient count.', 'warning')
            return redirect(url_for('medical_camps'))

        result = conn.execute("""
            UPDATE MedicalCamps
            SET camp_name = ?,
                area = ?,
                address = ?,
                capacity = ?,
                status = ?
            WHERE id = ?
        """, (
            camp_name, area, address,
            capacity, status, camp_id
        ))

        conn.commit()

    if result.rowcount:
        flash('Medical camp updated successfully.', 'success')
    else:
        flash('Medical camp not found.', 'error')

    return redirect(url_for('medical_camps'))


# DELETE CAMP - ADMIN ONLY
@app.route('/medical-camps/delete/<int:camp_id>', methods=['POST'])
@login_required
def delete_medical_camp(camp_id):

    if session.get('user_role', '').strip().lower() != 'admin':
        flash('Only Admin can delete medical camps.', 'error')
        return redirect(url_for('medical_camps'))

    try:
        with get_db() as conn:

            conn.execute("""
                DELETE FROM MedicalCamps
                WHERE id = ?
            """, (camp_id,))

            conn.commit()

        flash('Medical camp deleted successfully.', 'success')

    except sqlite3.IntegrityError:
        flash(
            'This camp is linked to patient records and cannot be deleted.',
            'warning'
        )

    except sqlite3.Error:
        app.logger.exception("Medical camp deletion failed")
        flash('Unable to delete medical camp.', 'error')

    return redirect(url_for('medical_camps'))


# =========================================================
# STEP 8: MEDICAL ASSIGNMENT AND PATIENT REGISTRATION
# =========================================================

# ADMIN: OPEN MEDICAL ASSIGNMENT PAGE
@app.route('/medical-assignment')
@login_required
def medical_assignment():

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to access medical assignment.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:

        emergency_requests = conn.execute("""
            SELECT *
            FROM EmergencyRequests
            ORDER BY id DESC
        """).fetchall()

        teams = conn.execute("""
            SELECT *
            FROM MedicalTeams
            WHERE status IN ('Available', 'Assigned')
            ORDER BY team_name
        """).fetchall()

        camps = conn.execute("""
            SELECT
                c.*,
                (
                    SELECT COUNT(*)
                    FROM PatientRecords p
                    WHERE p.medical_camp_id = c.id
                    AND LOWER(p.treatment_status) != 'discharged'
                ) AS current_patients
            FROM MedicalCamps c
            WHERE c.status = 'Active'
            ORDER BY c.camp_name
        """).fetchall()

        patient_counts = conn.execute("""
            SELECT emergency_request_id, COUNT(*) AS total
            FROM PatientRecords
            GROUP BY emergency_request_id
        """).fetchall()

        registered_counts = {
            row['emergency_request_id']: row['total']
            for row in patient_counts
        }

    return render_template(
        'medical_assignment.html',
        emergency_requests=emergency_requests,
        teams=teams,
        camps=camps,
        registered_counts=registered_counts
    )


# ADMIN: ASSIGN TEAM, CAMP AND REGISTER PATIENT
@app.route('/medical-assignment/register', methods=['POST'])
@login_required
def register_medical_patient():

    if session.get('user_role', '').strip().lower() not in ['admin', 'medical officer']:
        flash('You are not authorized to register patients.', 'error')
        return redirect(url_for('login'))

    try:
        emergency_id = int(request.form.get('emergency_id', 0))
        team_id = int(request.form.get('team_id', 0))
        camp_id = int(request.form.get('camp_id', 0))
    except (TypeError, ValueError):
        flash('Please select a valid emergency, team and camp.', 'error')
        return redirect(url_for('medical_assignment'))

    patient_name = request.form.get('patient_name', '').strip()
    age_text = request.form.get('age', '').strip()
    treatment_notes = request.form.get('treatment_notes', '').strip()

    if not patient_name:
        flash('Patient name is required.', 'warning')
        return redirect(url_for('medical_assignment'))

    if age_text:
        try:
            age = int(age_text)
            if age < 0 or age > 120:
                raise ValueError
        except ValueError:
            flash('Enter a valid patient age between 0 and 120.', 'warning')
            return redirect(url_for('medical_assignment'))
    else:
        age = None

    try:
        with get_db() as conn:

            # Check emergency request
            emergency = conn.execute("""
                SELECT *
                FROM EmergencyRequests
                WHERE id = ?
            """, (emergency_id,)).fetchone()

            # Check medical team
            team = conn.execute("""
                SELECT *
                FROM MedicalTeams
                WHERE id = ?
            """, (team_id,)).fetchone()

            # Check camp
            camp = conn.execute("""
                SELECT *
                FROM MedicalCamps
                WHERE id = ?
            """, (camp_id,)).fetchone()

            if not emergency or not team or not camp:
                flash('Emergency, medical team or camp not found.', 'error')
                return redirect(url_for('medical_assignment'))

            if team['status'] == 'Unavailable':
                flash('This medical team is unavailable.', 'warning')
                return redirect(url_for('medical_assignment'))

            if camp['status'] != 'Active':
                flash('This medical camp is not accepting patients.', 'warning')
                return redirect(url_for('medical_assignment'))

            # Prevent exceeding the reported number of affected people
            registered = conn.execute("""
                SELECT COUNT(*)
                FROM PatientRecords
                WHERE emergency_request_id = ?
            """, (emergency_id,)).fetchone()[0]

            if registered >= emergency['people_affected']:
                flash(
                    'All reported affected people have already been registered.',
                    'warning'
                )
                return redirect(url_for('medical_assignment'))

            # Check whether team is assigned to another active emergency
            other_assignment = conn.execute("""
                SELECT COUNT(*)
                FROM PatientRecords
                WHERE medical_team_id = ?
                  AND emergency_request_id != ?
                  AND LOWER(treatment_status) != 'discharged'
            """, (team_id, emergency_id)).fetchone()[0]

            if other_assignment > 0:
                flash(
                    'This team is already handling another active emergency.',
                    'warning'
                )
                return redirect(url_for('medical_assignment'))

            # Check camp capacity
            current_patients = conn.execute("""
                SELECT COUNT(*)
                FROM PatientRecords
                WHERE medical_camp_id = ?
                  AND LOWER(treatment_status) != 'discharged'
            """, (camp_id,)).fetchone()[0]

            if current_patients >= camp['capacity']:
                flash('This medical camp has reached its capacity.', 'warning')
                return redirect(url_for('medical_assignment'))

            # Generate unique patient code
            patient_code = (
                f"P-{emergency_id}-"
                f"{datetime.now().strftime('%y%m%d%H%M%S%f')}"
            )

            # Save individual patient
            conn.execute("""
                INSERT INTO PatientRecords (
                    patient_code,
                    emergency_request_id,
                    patient_name,
                    age,
                    medical_team_id,
                    medical_camp_id,
                    health_condition,
                    treatment_status,
                    treatment_notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                patient_code,
                emergency_id,
                patient_name,
                age,
                team_id,
                camp_id,
                'Under Observation',
                'Admitted',
                treatment_notes
            ))

            # Mark medical team as assigned
            conn.execute("""
                UPDATE MedicalTeams
                SET status = 'Assigned'
                WHERE id = ?
            """, (team_id,))

            # Update emergency request
            conn.execute("""
                UPDATE EmergencyRequests
                SET status = 'Assigned'
                WHERE id = ?
            """, (emergency_id,))

            # Update camp status when full
            if current_patients + 1 >= camp['capacity']:
                conn.execute("""
                    UPDATE MedicalCamps
                    SET status = 'Full'
                    WHERE id = ?
                """, (camp_id,))

            conn.commit()

        flash(
            f'Patient {patient_code} registered and medical support assigned successfully.',
            'success'
        )

    except sqlite3.Error:
        app.logger.exception("Patient registration failed")
        flash('Unable to register patient. Check the server terminal.', 'error')
    return redirect(url_for('medical_assignment'))

# =====================================================
# REGISTERED PATIENT RECORDS
# =====================================================

@app.route('/medical-patients')
@login_required
def medical_patients():

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to view patient records.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:
        patients = conn.execute("""
            SELECT
                p.id,
                p.patient_code,
                p.patient_name,
                p.age,
                p.health_condition,
                p.treatment_status,
                p.treatment_notes,
                p.created_at,
                e.id AS emergency_id,
                t.team_name,
                c.camp_name
            FROM PatientRecords p
            LEFT JOIN EmergencyRequests e
                ON p.emergency_request_id = e.id
            LEFT JOIN MedicalTeams t
                ON p.medical_team_id = t.id
            LEFT JOIN MedicalCamps c
                ON p.medical_camp_id = c.id
            ORDER BY p.id DESC
        """).fetchall()

    return render_template(
        'medical_patients.html',
        patients=patients
    )


# =====================================================
# INDIVIDUAL PATIENT MEDICAL CASE
# =====================================================

@app.route('/medical-case/<int:patient_id>')
@login_required
def patient_medical_case(patient_id):

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to view this patient case.', 'error')
        return redirect(url_for('login'))

    with get_db() as conn:

        patient = conn.execute("""
            SELECT
                p.*,
                e.id AS emergency_id,
                e.description AS emergency_description,
                t.team_name,
                t.team_leader,
                c.camp_name,
                c.address AS camp_address
            FROM PatientRecords p
            LEFT JOIN EmergencyRequests e
                ON p.emergency_request_id = e.id
            LEFT JOIN MedicalTeams t
                ON p.medical_team_id = t.id
            LEFT JOIN MedicalCamps c
                ON p.medical_camp_id = c.id
            WHERE p.id = ?
        """, (patient_id,)).fetchone()

        if not patient:
            flash('Patient record not found.', 'error')
            return redirect(url_for('medical_patients'))

        health_updates = conn.execute("""
            SELECT *
            FROM PatientHealthUpdates
            WHERE patient_id = ?
            ORDER BY recorded_at DESC
        """, (patient_id,)).fetchall()

        assignment_history = conn.execute("""
            SELECT
                h.*,
                old_team.team_name AS old_team_name,
                new_team.team_name AS new_team_name,
                old_camp.camp_name AS old_camp_name,
                new_camp.camp_name AS new_camp_name,
                u.name AS changed_by_name
            FROM PatientAssignmentHistory h
            LEFT JOIN MedicalTeams old_team
                ON h.old_team_id = old_team.id
            LEFT JOIN MedicalTeams new_team
                ON h.new_team_id = new_team.id
            LEFT JOIN MedicalCamps old_camp
                ON h.old_camp_id = old_camp.id
            LEFT JOIN MedicalCamps new_camp
                ON h.new_camp_id = new_camp.id
            LEFT JOIN users u
                ON h.changed_by = u.id
            WHERE h.patient_id = ?
            ORDER BY h.changed_at DESC
        """, (patient_id,)).fetchall()
        medical_teams = conn.execute("""
            SELECT id, team_name, team_leader, status
            FROM MedicalTeams
            ORDER BY team_name
        """).fetchall()

        medical_camps = conn.execute("""
            SELECT id, camp_name, area, status
            FROM MedicalCamps
            ORDER BY camp_name
        """).fetchall()

    return render_template(
        'patient_medical_case.html',
        patient=patient,
        health_updates=health_updates,
        medical_teams=medical_teams,
        medical_camps=medical_camps,
        assignment_history=assignment_history
    )



# =====================================================
# UPDATE PATIENT TREATMENT AND MEDICAL TEAM AVAILABILITY
# =====================================================

@app.route('/medical-case/update/<int:patient_id>', methods=['POST'])
@login_required
def update_patient_medical_case(patient_id):

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to update patient records.', 'error')
        return redirect(url_for('login'))

    condition = request.form.get('health_condition', '').strip()
    notes = request.form.get('treatment_notes', '').strip()
    status = request.form.get('treatment_status', '').strip()

    allowed_statuses = ['Admitted', 'Under Treatment', 'Discharged']

    if status not in allowed_statuses:
        flash('Please select a valid treatment status.', 'warning')
        return redirect(url_for('patient_medical_case', patient_id=patient_id))

    def optional_number(field, converter, minimum, maximum):
        value = request.form.get(field, '').strip()

        if not value:
            return None

        try:
            number = converter(value)
            if not minimum <= number <= maximum:
                raise ValueError
            return number
        except (ValueError, TypeError):
            raise ValueError(
                f'Invalid value for {field.replace("_", " ")}.'
            )

    try:
        heart_rate = optional_number('heart_rate', float, 1, 300)
        systolic_bp = optional_number('systolic_bp', int, 1, 300)
        diastolic_bp = optional_number('diastolic_bp', int, 1, 200)
        temperature = optional_number('temperature', float, 25, 45)
        spo2 = optional_number('spo2', float, 0, 100)
        respiratory_rate = optional_number('respiratory_rate', float, 1, 100)

    except ValueError as error:
        flash(str(error), 'warning')
        return redirect(url_for('patient_medical_case', patient_id=patient_id))

    try:
        with get_db() as conn:

            # Get patient and assigned medical team
            patient = conn.execute("""
                SELECT id, medical_team_id
                FROM PatientRecords
                WHERE id = ?
            """, (patient_id,)).fetchone()

            if not patient:
                flash('Patient record not found.', 'error')
                return redirect(url_for('medical_patients'))

            team_id = patient['medical_team_id']

            # Update patient treatment details
            conn.execute("""
                UPDATE PatientRecords
                SET health_condition = ?,
                    treatment_status = ?,
                    treatment_notes = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (condition, status, notes, patient_id))

            # Save patient health monitoring history
            conn.execute("""
                INSERT INTO PatientHealthUpdates (
                    patient_id,
                    heart_rate,
                    systolic_bp,
                    diastolic_bp,
                    temperature,
                    spo2,
                    respiratory_rate,
                    health_condition,
                    treatment_notes,
                    recorded_by
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                patient_id,
                heart_rate,
                systolic_bp,
                diastolic_bp,
                temperature,
                spo2,
                respiratory_rate,
                condition,
                notes,
                session['user_id']
            ))

            # Automatically update medical team availability
            if team_id is not None:

                active_patients = conn.execute("""
                    SELECT COUNT(*)
                    FROM PatientRecords
                    WHERE medical_team_id = ?
                    AND treatment_status IN ('Admitted', 'Under Treatment')
                """, (team_id,)).fetchone()[0]

                team_status = (
                    'Busy' if active_patients > 0 else 'Available'
                )

                conn.execute("""
                    UPDATE MedicalTeams
                    SET status = ?
                    WHERE id = ?
                """, (team_status, team_id))

            conn.commit()

        flash(
            'Patient medical case updated and team availability recalculated.',
            'success'
        )

    except sqlite3.Error:
        app.logger.exception("Patient medical case update failed")
        flash('Unable to update patient medical case.', 'error')

    return redirect(url_for('patient_medical_case', patient_id=patient_id))



# =====================================================
# UPDATE PATIENT ASSIGNMENT, HISTORY AND TEAM STATUS
# =====================================================

@app.route('/medical-case/assignment/<int:patient_id>', methods=['POST'])
@login_required
def update_patient_assignment(patient_id):

    role = session.get('user_role', '').strip().lower()

    if role not in ['admin', 'medical officer']:
        flash('You are not authorized to change patient assignments.', 'error')
        return redirect(url_for('login'))

    team_id = request.form.get('medical_team_id') or None
    camp_id = request.form.get('medical_camp_id') or None

    try:
        team_id = int(team_id) if team_id else None
        camp_id = int(camp_id) if camp_id else None
    except ValueError:
        flash('Invalid team or camp selection.', 'error')
        return redirect(url_for('patient_medical_case', patient_id=patient_id))

    with get_db() as conn:

        patient = conn.execute("""
            SELECT medical_team_id, medical_camp_id
            FROM PatientRecords
            WHERE id = ?
        """, (patient_id,)).fetchone()

        if not patient:
            flash('Patient record not found.', 'error')
            return redirect(url_for('medical_patients'))

        old_team_id = patient['medical_team_id']
        old_camp_id = patient['medical_camp_id']

        if team_id is not None:
            valid_team = conn.execute(
                "SELECT id FROM MedicalTeams WHERE id = ?",
                (team_id,)
            ).fetchone()

            if not valid_team:
                flash('Selected medical team does not exist.', 'error')
                return redirect(url_for('patient_medical_case', patient_id=patient_id))

        if camp_id is not None:
            valid_camp = conn.execute(
                "SELECT id FROM MedicalCamps WHERE id = ?",
                (camp_id,)
            ).fetchone()

            if not valid_camp:
                flash('Selected medical camp does not exist.', 'error')
                return redirect(url_for('patient_medical_case', patient_id=patient_id))

        if old_team_id != team_id or old_camp_id != camp_id:

            # Save assignment history
            conn.execute("""
                INSERT INTO PatientAssignmentHistory (
                    patient_id,
                    old_team_id,
                    new_team_id,
                    old_camp_id,
                    new_camp_id,
                    changed_by
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                patient_id,
                old_team_id,
                team_id,
                old_camp_id,
                camp_id,
                session.get('user_id')
            ))

            # Update patient assignment
            conn.execute("""
                UPDATE PatientRecords
                SET medical_team_id = ?,
                    medical_camp_id = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (team_id, camp_id, patient_id))

            # Update availability of old and new teams
            affected_teams = set(
                team for team in [old_team_id, team_id]
                if team is not None
            )

            for affected_team in affected_teams:

                active_patients = conn.execute("""
                    SELECT COUNT(*)
                    FROM PatientRecords
                    WHERE medical_team_id = ?
                    AND treatment_status IN ('Admitted', 'Under Treatment')
                """, (affected_team,)).fetchone()[0]

                new_status = 'Busy' if active_patients > 0 else 'Available'

                conn.execute("""
                    UPDATE MedicalTeams
                    SET status = ?
                    WHERE id = ?
                """, (new_status, affected_team))

    flash('Patient assignment and team availability updated successfully.', 'success')

    return redirect(url_for('patient_medical_case', patient_id=patient_id))

# Known Dehradun sector coordinates fallback when users type text locations
DEHRADUN_LOCATIONS = {
    "prem nagar": (30.3340, 77.9620),
    "rajpur": (30.3650, 78.0850),
    "rispana": (30.2980, 78.0550),
    "chakrata": (30.3165, 78.0322),
    "clock tower": (30.3244, 78.0418),
    "ballupur": (30.3338, 78.0124),
    "clement town": (30.2686, 78.0071),
    "graphic era": (30.2686, 77.9949)
}

def resolve_coordinates(location_text):
    text = (location_text or "").lower()
    for key, coords in DEHRADUN_LOCATIONS.items():
        if key in text:
            return coords
    # Slight offset around Dehradun center if exact area is unlisted
    offset = (abs(hash(text)) % 40 - 20) * 0.001
    return (round(30.3165 + offset, 5), round(78.0322 + offset, 5))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
