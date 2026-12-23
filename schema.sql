
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS EmergencyRequests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    description TEXT NOT NULL,
    category TEXT,
    priority TEXT,
    priority_score INTEGER DEFAULT 0,
    people_affected INTEGER NOT NULL CHECK (people_affected > 0),
    required_resource_type TEXT NOT NULL,
    latitude REAL NOT NULL CHECK (latitude >= -90 AND latitude <= 90),
    longitude REAL NOT NULL CHECK (longitude >= -180 AND longitude <= 180),
    status TEXT NOT NULL DEFAULT 'Pending',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS Resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    availability TEXT NOT NULL DEFAULT 'Available',
    status TEXT NOT NULL DEFAULT 'Available',
    latitude REAL NOT NULL CHECK (latitude >= -90 AND latitude <= 90),
    longitude REAL NOT NULL CHECK (longitude >= -180 AND longitude <= 180)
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
