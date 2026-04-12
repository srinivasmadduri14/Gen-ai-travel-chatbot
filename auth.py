import json
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User

LEGACY_USERS_FILE = Path("data/users.json")


def _load_legacy_users():
    try:
        with LEGACY_USERS_FILE.open() as file:
            users = json.load(file)
        return users if isinstance(users, list) else []
    except Exception:
        return []


def migrate_legacy_users():
    legacy_users = _load_legacy_users()
    if not legacy_users:
        return

    for user in legacy_users:
        username = (user.get("username") or "").strip().lower()
        password_value = user.get("password") or ""

        if not username or not password_value:
            continue

        exists = User.query.filter_by(username=username).first()
        if exists:
            continue

        if password_value.startswith("pbkdf2:") or password_value.startswith("scrypt:"):
            password_hash = password_value
        else:
            password_hash = generate_password_hash(password_value)

        db.session.add(User(username=username, password_hash=password_hash))

    db.session.commit()

def signup(username, password):
    normalized_username = (username or "").strip().lower()
    if not normalized_username or not password:
        return False, "Username and password are required"

    existing_user = User.query.filter_by(username=normalized_username).first()
    if existing_user:
        return False, "Username already exists"

    db.session.add(
        User(
            username=normalized_username,
            password_hash=generate_password_hash(password),
        )
    )
    db.session.commit()

    return True, "Account created"

def login(username, password):
    normalized_username = (username or "").strip().lower()
    if not normalized_username or not password:
        return False

    user = User.query.filter_by(username=normalized_username).first()
    if not user:
        migrate_legacy_users()
        user = User.query.filter_by(username=normalized_username).first()

    if not user:
        return False

    return check_password_hash(user.password_hash, password)