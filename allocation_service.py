
from database.db import get_db


def allocate_resource(request_id, resource_id):
    """
    Allocate an available resource to a pending emergency request.

    Returns:
        tuple: (success: bool, message: str)
    """

    db = get_db()

    try:
        # Start a transaction so allocation changes stay consistent.
        db.execute("BEGIN IMMEDIATE")

        emergency = db.execute(
            """
            SELECT *
            FROM EmergencyRequests
            WHERE id = ?
            """,
            (request_id,)
        ).fetchone()

        resource = db.execute(
            """
            SELECT *
            FROM Resources
            WHERE id = ?
            """,
            (resource_id,)
        ).fetchone()

        if emergency is None:
            db.rollback()
            return False, "Emergency request not found."

        if resource is None:
            db.rollback()
            return False, "Resource not found."

        if emergency["status"] != "Pending":
            db.rollback()
            return False, "This request is no longer pending."

        if (
            resource["status"] != "Available"
            or resource["availability"] != "Available"
        ):
            db.rollback()
            return False, "This resource is not available."

        if resource["resource_type"] != emergency["required_resource_type"]:
            db.rollback()
            return False, "Resource type does not match."

        people_needed = int(emergency["people_affected"])

        if int(resource["capacity"]) < people_needed:
            db.rollback()
            return False, "Resource capacity is insufficient."

        # Record the allocation.
        db.execute(
            """
            INSERT INTO Allocations (request_id, resource_id)
            VALUES (?, ?)
            """,
            (request_id, resource_id)
        )

        # Mark the request as allocated.
        db.execute(
            """
            UPDATE EmergencyRequests
            SET status = 'Allocated'
            WHERE id = ?
            """,
            (request_id,)
        )

        # Mark the resource as busy.
        db.execute(
            """
            UPDATE Resources
            SET status = 'Busy',
                availability = 'Unavailable'
            WHERE id = ?
            """,
            (resource_id,)
        )

        db.commit()

        return True, "Resource allocated successfully."

    except Exception:
        db.rollback()
        return False, "Allocation failed. Please check the database and try again."
