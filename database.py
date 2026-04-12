import json
from pathlib import Path
from models import db, Trip

def save_trip(user, trip):
    db.session.add(Trip(username=user, trip_text=trip))
    db.session.commit()

def get_user_trips(user):
    trips = (
        Trip.query.filter_by(username=user)
        .order_by(Trip.created_at.desc())
        .all()
    )

    return [{"user": trip.username, "trip": trip.trip_text} for trip in trips]


def migrate_legacy_trips():
    legacy_file = Path("data/trips.json")
    if not legacy_file.exists():
        return

    if Trip.query.first():
        return

    try:
        with legacy_file.open() as file:
            legacy_trips = json.load(file)
    except Exception:
        return

    if not isinstance(legacy_trips, list):
        return

    for item in legacy_trips:
        username = (item.get("user") or "guest").strip().lower() or "guest"
        trip_text = item.get("trip") or ""
        if not trip_text:
            continue

        db.session.add(Trip(username=username, trip_text=trip_text))

    db.session.commit()