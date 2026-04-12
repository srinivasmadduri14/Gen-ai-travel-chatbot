def _normalize_option(value):
    return (value or "").strip().lower()


def generate_itinerary(destination, budget=None, style=None):
    destination = (destination or "your destination").strip().title() or "Your Destination"
    budget_key = _normalize_option(budget)
    style_key = _normalize_option(style)

    style_theme = {
        "adventure": "active exploration",
        "romantic": "slow, scenic moments",
        "family": "easy pacing with shared activities",
        "solo": "flexible discovery time",
        "luxury": "premium experiences",
        "business": "efficient, high-value stops",
        "beach": "relaxed coastal energy",
        "cultural": "history and local culture",
    }.get(style_key, "balanced exploration")

    budget_theme = {
        "budget": "smart, affordable choices",
        "mid": "comfort-first planning",
        "medium": "comfort-first planning",
        "luxury": "upscale experiences",
    }.get(budget_key, "balanced spending")

    day_one = f"Day 1: Arrive in {destination}, settle in, and do a gentle city-center walk focused on {style_theme}"
    day_two = f"Day 2: Visit landmark attractions in {destination} with {budget_theme}"
    day_three = f"Day 3: Try signature food, markets, and a flexible afternoon built around {style_theme}"
    day_four = f"Day 4: Slow morning, final shopping, and departure from {destination} with a final {budget_theme} stop"

    return [
        day_one,
        day_two,
        day_three,
        day_four,
    ]