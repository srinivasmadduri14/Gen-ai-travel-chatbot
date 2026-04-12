def normalized_text(value, *, max_length=200):
    text = (value or "").strip()
    if not text:
        return ""
    return text[:max_length]


def required_text(value, field_name, *, max_length=200):
    text = normalized_text(value, max_length=max_length)
    if not text:
        return "", f"{field_name} is required"
    return text, None


def username_value(value):
    username = normalized_text(value, max_length=80).lower()
    if not username:
        return "", "Username is required"
    return username, None


def password_value(value):
    password = (value or "").strip()
    if not password:
        return "", "Password is required"
    if len(password) < 6:
        return "", "Password must be at least 6 characters"
    return password, None