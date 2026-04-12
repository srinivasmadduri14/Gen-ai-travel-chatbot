from flask import Blueprint, jsonify, request, session

from auth import signup as create_user, login as login_user
from booking import search_hotels
from chatbot import get_response
from database import get_user_trips, save_trip
from extensions import limiter
from itinerary import generate_itinerary
from map import get_distance_eta
from recommendation import food_recommendations
from security import generate_access_token, get_request_identity
from validators import password_value, required_text, username_value
from weather import get_weather


api_v1_bp = Blueprint("api_v1", __name__, url_prefix="/api/v1")


def sanitize_chat_history(history, latest_message=None):
    if not isinstance(history, list):
        return []

    normalized = []
    for item in history:
        if not isinstance(item, dict):
            continue

        role = (item.get("role") or "").strip().lower()
        if role not in {"user", "assistant"}:
            continue

        content = (item.get("content") or "").strip()
        if not content:
            continue

        normalized.append({"role": role, "content": content[:1200]})

    deduped = []
    for item in normalized:
        if deduped and deduped[-1]["role"] == item["role"] and deduped[-1]["content"] == item["content"]:
            continue
        deduped.append(item)

    if latest_message:
        latest = latest_message.strip().lower()
        if deduped and deduped[-1]["role"] == "user" and deduped[-1]["content"].strip().lower() == latest:
            deduped.pop()

    return deduped[-8:]


def json_success(data=None, message="ok", status=200):
    return jsonify({
        "success": True,
        "message": message,
        "data": data or {},
    }), status


def json_error(message, code="bad_request", status=400, details=None):
    payload = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
        },
    }
    if details:
        payload["error"]["details"] = details
    return jsonify(payload), status


def parse_json_body():
    if not request.is_json:
        return None, json_error(
            "Expected application/json request body",
            code="invalid_content_type",
            status=415,
        )

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, json_error(
            "Invalid JSON payload",
            code="invalid_json",
            status=400,
        )

    return body, None


def read_text_field(name, label, max_length=120):
    if request.method == "GET":
        raw_value = request.args.get(name)
    elif request.is_json:
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return None, json_error(
                "Invalid JSON payload",
                code="invalid_json",
                status=400,
            )
        raw_value = body.get(name)
    else:
        raw_value = request.form.get(name) or request.values.get(name)

    value, validation_error = required_text(raw_value, label, max_length=max_length)
    if validation_error:
        return None, json_error(validation_error, code="validation_error", status=422)

    return value, None


def read_optional_text(name, max_length=120):
    if request.method == "GET":
        raw_value = request.args.get(name)
    elif request.is_json:
        body = request.get_json(silent=True)
        raw_value = body.get(name) if isinstance(body, dict) else None
    else:
        raw_value = request.form.get(name) or request.values.get(name)

    if raw_value is None:
        return None

    value = str(raw_value).strip()
    if not value:
        return None

    return value[:max_length]


@api_v1_bp.route("/health", methods=["GET"])
def health():
    return json_success({"status": "healthy", "version": "v1"})


@api_v1_bp.route("/openapi.json", methods=["GET"])
def openapi_spec():
    spec = {
        "openapi": "3.0.3",
        "info": {
            "title": "AI Travel Assistant API",
            "version": "1.0.0",
        },
        "servers": [{"url": "/api/v1"}],
        "components": {
            "schemas": {
                "ChatRequest": {
                    "type": "object",
                    "required": ["message"],
                    "properties": {
                        "message": {"type": "string", "example": "Plan 3 days in Tokyo"},
                        "history": {
                            "type": "array",
                            "items": {"$ref": "#/components/schemas/ChatTurn"},
                        },
                    },
                },
                "ChatTurn": {
                    "type": "object",
                    "properties": {
                        "role": {"type": "string", "enum": ["user", "assistant"]},
                        "content": {"type": "string"},
                    },
                },
                "TripRequest": {
                    "type": "object",
                    "required": ["query"],
                    "properties": {
                        "query": {"type": "string", "example": "Plan a 2 day Goa trip"},
                        "save": {"type": "boolean", "default": True},
                    },
                },
                "PlaceLookupRequest": {
                    "type": "object",
                    "required": ["city"],
                    "properties": {
                        "city": {"type": "string", "example": "Tokyo"},
                        "budget": {"type": "string", "example": "luxury"},
                        "style": {"type": "string", "example": "romantic"},
                    },
                },
                "ItineraryRequest": {
                    "type": "object",
                    "required": ["destination"],
                    "properties": {
                        "destination": {"type": "string", "example": "Paris"},
                        "budget": {"type": "string", "example": "mid"},
                        "style": {"type": "string", "example": "family"},
                    },
                },
                "MapRequest": {
                    "type": "object",
                    "required": ["origin", "destination"],
                    "properties": {
                        "origin": {"type": "string", "example": "Hyderabad"},
                        "destination": {"type": "string", "example": "Mumbai"},
                    },
                },
                "SuccessEnvelope": {
                    "type": "object",
                    "properties": {
                        "success": {"type": "boolean"},
                        "message": {"type": "string"},
                        "data": {"type": "object"},
                    },
                },
            }
        },
        "paths": {
            "/health": {
                "get": {
                    "summary": "Health check",
                    "responses": {"200": {"description": "Service healthy", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/SuccessEnvelope"}}}}},
                }
            },
            "/auth/signup": {"post": {"summary": "Create user account"}},
            "/auth/login": {"post": {"summary": "Login with session"}},
            "/auth/token": {"post": {"summary": "Issue JWT access token"}},
            "/auth/me": {"get": {"summary": "Get current identity (Bearer token or session)"}},
            "/chat": {
                "post": {
                    "summary": "Travel chat completion",
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ChatRequest"}}},
                    },
                    "responses": {"200": {"description": "Chat response", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/SuccessEnvelope"}}}}},
                }
            },
            "/trip": {
                "post": {
                    "summary": "Generate trip plan",
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/TripRequest"}}},
                    },
                    "responses": {"200": {"description": "Trip result", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/SuccessEnvelope"}}}}},
                }
            },
            "/trips": {"get": {"summary": "List saved trips"}},
            "/hotels": {
                "get": {
                    "summary": "Search hotels",
                    "parameters": [{"name": "city", "in": "query", "required": True, "schema": {"type": "string"}}],
                },
                "post": {
                    "summary": "Search hotels",
                    "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/PlaceLookupRequest"}}}},
                },
            },
            "/hotel": {
                "get": {"summary": "Search hotels (alias)"},
                "post": {"summary": "Search hotels (alias)"},
            },
            "/food": {
                "get": {
                    "summary": "Get food recommendations",
                    "parameters": [{"name": "city", "in": "query", "required": True, "schema": {"type": "string"}}],
                },
                "post": {
                    "summary": "Get food recommendations",
                    "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/PlaceLookupRequest"}}}},
                },
            },
            "/foods": {
                "get": {"summary": "Get food recommendations (alias)"},
                "post": {"summary": "Get food recommendations (alias)"},
            },
            "/itinerary": {
                "get": {
                    "summary": "Generate itinerary",
                    "parameters": [{"name": "destination", "in": "query", "required": True, "schema": {"type": "string"}}],
                },
                "post": {
                    "summary": "Generate itinerary",
                    "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ItineraryRequest"}}}},
                },
            },
            "/itineraries": {
                "get": {"summary": "Generate itinerary (alias)"},
                "post": {"summary": "Generate itinerary (alias)"},
            },
            "/map": {
                "post": {
                    "summary": "Get route distance and ETA",
                    "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/MapRequest"}}}},
                }
            },
        },
    }
    return jsonify(spec)


@api_v1_bp.route("/auth/signup", methods=["POST"])
@limiter.limit("5 per minute")
def api_signup():
    body, error = parse_json_body()
    if error:
        return error

    username, username_error = username_value(body.get("username"))
    password, password_error = password_value(body.get("password"))
    if username_error or password_error:
        return json_error(username_error or password_error, code="validation_error", status=422)

    ok, message = create_user(username, password)
    if not ok:
        return json_error(message, code="signup_failed", status=409)

    session["username"] = username
    return json_success({"username": username}, message="Account created", status=201)


@api_v1_bp.route("/auth/login", methods=["POST"])
@limiter.limit("10 per minute")
def api_login():
    body, error = parse_json_body()
    if error:
        return error

    username, username_error = username_value(body.get("username"))
    password, password_error = password_value(body.get("password"))
    if username_error or password_error:
        return json_error(username_error or password_error, code="validation_error", status=422)

    if not login_user(username, password):
        return json_error("Invalid username or password", code="auth_failed", status=401)

    session["username"] = username
    return json_success({"username": username}, message="Logged in")


@api_v1_bp.route("/auth/token", methods=["POST"])
@limiter.limit("10 per minute")
def api_token():
    body, error = parse_json_body()
    if error:
        return error

    username, username_error = username_value(body.get("username"))
    password, password_error = password_value(body.get("password"))
    if username_error or password_error:
        return json_error(username_error or password_error, code="validation_error", status=422)

    if not login_user(username, password):
        return json_error("Invalid username or password", code="auth_failed", status=401)

    token = generate_access_token(username)
    return json_success({"access_token": token, "token_type": "Bearer"}, message="Token issued")


@api_v1_bp.route("/auth/logout", methods=["POST"])
def api_logout():
    session.pop("username", None)
    return json_success(message="Logged out")


@api_v1_bp.route("/auth/me", methods=["GET"])
def api_me():
    username = get_request_identity() or session.get("username")
    if not username:
        return json_error("Not authenticated", code="not_authenticated", status=401)

    return json_success({"username": username})


@api_v1_bp.route("/chat", methods=["POST"])
@limiter.limit("20 per minute")
def api_chat():
    body, error = parse_json_body()
    if error:
        return error

    message, validation_error = required_text(body.get("message"), "Message", max_length=1000)
    if validation_error:
        return json_error(validation_error, code="validation_error", status=422)

    history = sanitize_chat_history(body.get("history"), latest_message=message)
    response = get_response(message, history=history)
    return json_success({"response": response})


@api_v1_bp.route("/trip", methods=["POST"])
@limiter.limit("10 per minute")
def api_trip():
    body, error = parse_json_body()
    if error:
        return error

    query, validation_error = required_text(body.get("query"), "Trip query", max_length=500)
    if validation_error:
        return json_error(validation_error, code="validation_error", status=422)

    result = get_response(f"Create a concise travel plan for: {query}")
    weather = get_weather(query)

    should_save = body.get("save", True)
    if should_save:
        username = get_request_identity() or session.get("username", "guest")
        save_trip(username, result)

    return json_success({
        "query": query,
        "result": result,
        "weather": weather,
        "saved": bool(should_save),
    })


@api_v1_bp.route("/trips", methods=["GET"])
def api_trips():
    username = (
        request.args.get("user")
        or get_request_identity()
        or session.get("username")
        or "guest"
    ).strip().lower()
    trips = get_user_trips(username)
    return json_success({"user": username, "count": len(trips), "trips": trips})


@api_v1_bp.route("/hotels", methods=["GET", "POST"])
@api_v1_bp.route("/hotel", methods=["GET", "POST"])
def api_hotels():
    city, error = read_text_field("city", "City", max_length=120)
    if error:
        return error

    budget = read_optional_text("budget", max_length=40)
    style = read_optional_text("style", max_length=40)

    hotels = search_hotels(city, budget=budget, style=style)
    return json_success({"city": city, "count": len(hotels), "hotels": hotels})


@api_v1_bp.route("/food", methods=["GET", "POST"])
@api_v1_bp.route("/foods", methods=["GET", "POST"])
def api_food():
    city, error = read_text_field("city", "City", max_length=120)
    if error:
        return error

    budget = read_optional_text("budget", max_length=40)
    style = read_optional_text("style", max_length=40)

    foods = food_recommendations(city, budget=budget, style=style)
    return json_success({"city": city, "foods": foods})


@api_v1_bp.route("/itinerary", methods=["GET", "POST"])
@api_v1_bp.route("/itineraries", methods=["GET", "POST"])
def api_itinerary():
    destination, error = read_text_field("destination", "Destination", max_length=120)
    if error:
        return error

    budget = read_optional_text("budget", max_length=40)
    style = read_optional_text("style", max_length=40)

    plan = generate_itinerary(destination, budget=budget, style=style)
    return json_success({"destination": destination, "plan": plan})


@api_v1_bp.route("/map", methods=["POST"])
def api_map():
    body, error = parse_json_body()
    if error:
        return error

    origin, origin_error = required_text(body.get("origin"), "Origin", max_length=120)
    destination, destination_error = required_text(body.get("destination"), "Destination", max_length=120)
    validation_error = origin_error or destination_error
    if validation_error:
        return json_error(validation_error, code="validation_error", status=422)

    distance, eta = get_distance_eta(origin, destination)
    if distance is None or eta is None:
        return json_error(
            "Unable to calculate route for the provided locations",
            code="route_unavailable",
            status=404,
        )

    return json_success({
        "origin": origin,
        "destination": destination,
        "distance_km": distance,
        "eta_hours": eta,
    })
