
from flask import Blueprint, request, jsonify

from database.db import get_db
from services.priority_service import calculate_priority
from services.classification_service import classify_emergency


request_bp = Blueprint("request_routes", __name__)


@request_bp.route("/api/requests", methods=["POST"])
def create_request():
    """Validate and save a new emergency request."""

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Send a valid JSON object."}), 400

    required_fields = [
        "description",
        "people_affected",
        "required_resource_type",
        "latitude",
        "longitude"
    ]

    for field in required_fields:
        if field not in data or data[field] in (None, ""):
            return jsonify({"error": f"{field} is required."}), 400

    description = str(data["description"]).strip()
    resource_type = str(data["required_resource_type"]).strip()

    if not description or not resource_type:
        return jsonify({
            "error": "Description and resource type cannot be empty."
        }), 400

    try:
        people = int(data["people_affected"])
        latitude = float(data["latitude"])
        longitude = float(data["longitude"])
    except (TypeError, ValueError):
        return jsonify({
            "error": "People count and coordinates must be numeric."
        }), 400

    if people < 1:
        return jsonify({
            "error": "People affected must be at least 1."
        }), 400

    if not -90 <= latitude <= 90:
        return jsonify({"error": "Invalid latitude."}), 400

    if not -180 <= longitude <= 180:
        return jsonify({"error": "Invalid longitude."}), 400

    # Predict the emergency category using the ML classifier.
    try:
        prediction = classify_emergency(description)
        category = prediction["category"]
    except (FileNotFoundError, ValueError):
        # Allow request submission if the trained model is unavailable.
        category = "Unclassified"

    # Calculate the demonstration priority score.
    priority_score, priority_level = calculate_priority(
        description,
        people
    )

    db = get_db()

    cursor = db.execute(
        """
        INSERT INTO EmergencyRequests (
            description,
            category,
            priority,
            priority_score,
            people_affected,
            required_resource_type,
            latitude,
            longitude,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            description,
            category,
            priority_level,
            priority_score,
            people,
            resource_type,
            latitude,
            longitude,
            "Pending"
        )
    )

    db.commit()

    return jsonify({
        "message": "Emergency request created successfully.",
        "request_id": cursor.lastrowid,
        "category": category,
        "priority": priority_level,
        "priority_score": priority_score,
        "status": "Pending"
    }), 201


@request_bp.route("/api/requests", methods=["GET"])
def list_requests():
    """Return emergency requests as JSON."""

    db = get_db()

    rows = db.execute(
        """
        SELECT *
        FROM EmergencyRequests
        ORDER BY priority_score DESC, id DESC
        """
    ).fetchall()

    return jsonify([dict(row) for row in rows])
