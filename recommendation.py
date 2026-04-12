def _normalize_option(value):
    return (value or "").strip().lower()


def food_recommendations(city, budget=None, style=None):
    city_key = (city or "").strip().lower()
    budget_key = _normalize_option(budget)
    style_key = _normalize_option(style)

    city_food_map = {
        "delhi": ["Chole Bhature", "Parathas", "Kebabs", "Kulfi"],
        "mumbai": ["Vada Pav", "Pav Bhaji", "Bombil Fry", "Modak"],
        "hyderabad": ["Hyderabadi Biryani", "Haleem", "Qubani Ka Meetha", "Irani Chai"],
        "tokyo": ["Sushi", "Ramen", "Tempura", "Mochi"],
        "paris": ["Croissants", "Crêpes", "Coq au Vin", "Éclairs"],
        "bali": ["Nasi Goreng", "Satay", "Babi Guling", "Dadar Gulung"],
    }

    style_food_map = {
        "adventure": ["Street snacks", "Local spice platter"],
        "romantic": ["Dessert tasting", "Fine dining special"],
        "family": ["Comfort meals", "Shared platter"],
        "solo": ["Quick local bowl", "Coffee stop"],
        "luxury": ["Chef tasting menu", "Premium dessert"],
        "business": ["Express lunch", "Healthy bowl"],
        "beach": ["Seafood grill", "Fresh tropical fruit"],
        "cultural": ["Heritage recipe", "Traditional tea"],
    }

    budget_food_map = {
        "budget": ["Budget street bites", "Local snack combo"],
        "mid": ["Popular local restaurant", "Regional specialty"],
        "medium": ["Popular local restaurant", "Regional specialty"],
        "luxury": ["Fine dining course", "Premium tasting menu"],
    }

    city_items = city_food_map.get(city_key, [
        f"{city.title()} signature dish" if city else "Local signature dish",
        "Popular street food",
        "Top-rated regional specialty",
        "Must-try dessert",
    ])

    base_items = style_food_map.get(style_key, []) + budget_food_map.get(budget_key, []) + city_items

    items = []
    seen = set()
    for item in base_items:
        cleaned = item.strip()
        if cleaned and cleaned.lower() not in seen:
            items.append(cleaned)
            seen.add(cleaned.lower())

    while len(items) < 4:
        items.append("Local tasting recommendation")

    return items[:4]