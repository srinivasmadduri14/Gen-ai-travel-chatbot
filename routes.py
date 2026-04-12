from flask import Blueprint, render_template, request, redirect, url_for, session, current_app

from auth import signup as create_user, login as login_user
from booking import search_hotels_with_meta
from chatbot import get_response
from database import save_trip
from itinerary import generate_itinerary
from map import get_distance_eta
from recommendation import food_recommendations
from validators import required_text, username_value, password_value
from weather import get_weather


main_bp = Blueprint("main", __name__)


@main_bp.route("/", endpoint="home")
def home():
    return render_template("index.html")


@main_bp.route("/chat", methods=["GET", "POST"], endpoint="chat")
def chat():
    response = None
    error = None
    user_message = ""
    history = session.get("chat_history", [])

    if request.method == "POST":
        user_input, error = required_text(request.form.get("message"), "Message", max_length=1000)
        user_message = user_input

        if not error:
            response = get_response(user_input, history=history)
            history.append({"role": "user", "content": user_input})
            history.append({"role": "assistant", "content": response})
            history = history[-12:]
            session["chat_history"] = history

    if request.method == "GET" and request.args.get("clear") == "1":
        session.pop("chat_history", None)
        history = []

    return render_template(
        "chat.html",
        response=response,
        error=error,
        user_message=user_message,
        history=history,
    )


@main_bp.route("/signup", methods=["GET", "POST"], endpoint="signup")
def signup():
    error = None

    if request.method == "POST":
        username, username_error = username_value(request.form.get("username"))
        password, password_error = password_value(request.form.get("password"))

        if username_error or password_error:
            error = username_error or password_error
            return render_template("signup.html", error=error)

        ok, message = create_user(username, password)
        if ok:
            session["username"] = username.lower()
            return redirect(url_for("main.home"))

        error = message

    return render_template("signup.html", error=error)


@main_bp.route("/login", methods=["GET", "POST"], endpoint="login")
def login():
    error = None

    if request.method == "POST":
        username, username_error = username_value(request.form.get("username"))
        password, password_error = password_value(request.form.get("password"))

        if username_error or password_error:
            error = username_error or password_error
            return render_template("login.html", error=error)

        if login_user(username, password):
            session["username"] = username.lower()
            return redirect(url_for("main.home"))

        error = "Invalid username or password"

    return render_template("login.html", error=error)


@main_bp.route("/logout", endpoint="logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("main.home"))


@main_bp.route("/trip", methods=["GET", "POST"], endpoint="trip")
def trip():
    result = None
    weather = None
    query = ""
    error = None

    if request.method == "POST":
        query, error = required_text(request.form.get("query"), "Trip query", max_length=500)
        if not error:
            result = get_response(f"Create a concise travel plan for: {query}")
            weather = get_weather(query)
            trip_user = session.get("username", "guest")
            save_trip(trip_user, result)

    return render_template("trip.html", result=result, weather=weather, query=query, error=error)


@main_bp.route("/booking", methods=["GET", "POST"], endpoint="booking")
def booking():
    hotels = []
    city, error = required_text(request.values.get("city"), "City", max_length=120)
    budget = (request.values.get("budget") or "").strip() or None
    style = (request.values.get("style") or "").strip() or None
    search_status = None
    search_meta = None

    if request.method == "POST" and error:
        search_status = error

    if city and not error:
        hotels, meta = search_hotels_with_meta(city, budget=budget, style=style)
        search_meta = meta
        if not meta.get("ok"):
            search_status = meta.get("message")
        elif meta.get("from_cache"):
            search_status = meta.get("message")

    return render_template(
        "booking.html",
        hotels=hotels,
        city=city,
        budget=budget,
        style=style,
        search_status=search_status,
        search_meta=search_meta,
        booking_debug=current_app.debug,
    )


@main_bp.route("/food", methods=["GET", "POST"], endpoint="food")
def food():
    city = ""
    foods = []
    error = None
    budget = None
    style = None

    if request.method == "POST":
        city, error = required_text(request.form.get("city"), "City", max_length=120)
        if not error:
            budget = (request.form.get("budget") or "").strip() or None
            style = (request.form.get("style") or "").strip() or None
            foods = food_recommendations(city, budget=budget, style=style)

    return render_template("food.html", city=city, foods=foods, error=error, budget=budget, style=style)


@main_bp.route("/itinerary", methods=["GET", "POST"], endpoint="itinerary")
def itinerary():
    destination = ""
    plan = []
    error = None
    budget = None
    style = None

    if request.method == "POST":
        destination, error = required_text(request.form.get("destination"), "Destination", max_length=120)
        if not error:
            budget = (request.form.get("budget") or "").strip() or None
            style = (request.form.get("style") or "").strip() or None
            plan = generate_itinerary(destination, budget=budget, style=style)

    return render_template("itinerary.html", destination=destination, plan=plan, error=error, budget=budget, style=style)


@main_bp.route("/map", methods=["GET", "POST"], endpoint="route_map")
def route_map():
    origin = ""
    destination = ""
    distance = None
    eta = None
    error = None

    if request.method == "POST":
        origin, origin_error = required_text(request.form.get("origin"), "Origin", max_length=120)
        destination, destination_error = required_text(request.form.get("destination"), "Destination", max_length=120)
        error = origin_error or destination_error

        if not error:
            distance, eta = get_distance_eta(origin, destination)

            if distance is None or eta is None:
                error = "Unable to calculate route for the provided locations"

    return render_template(
        "map.html",
        origin=origin,
        destination=destination,
        distance=distance,
        eta=eta,
        error=error,
    )
