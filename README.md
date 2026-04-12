# AI Travel Assistant

Production-oriented Flask travel assistant with AI planning, weather, maps, hotels, food recommendations, and user authentication.

## Tech Stack
- Flask
- Flask-SQLAlchemy
- Groq API
- OpenWeather API
- OpenRouteService API

## Dependency Policy
- `requirements.txt` is intentionally lean and includes only production runtime packages used by this Flask app.
- Transitive packages (installed automatically by pip) are not pinned here unless directly imported in project code.

## Environment Variables
Create a `.env` file in project root:

- `FLASK_SECRET_KEY=change-this-in-production`
- `FLASK_DEBUG=false`
- `PORT=5001`
- `DATABASE_URL=sqlite:///travel_ai.db` (local default) or PostgreSQL URL on Render
- `RATELIMIT_STORAGE_URI=memory://` (local) or Redis URL in production
- `REDIS_URL=redis://localhost:6379/0` (optional; enables shared hotel search cache across app instances)
- `GROQ_API_KEY=...`
- `OPENWEATHER_API_KEY=...`
- `ORS_API_KEY=...`

## Install
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run (Local)
```bash
python app.py
```

## Run (Production style)
```bash
gunicorn app:app --bind 0.0.0.0:5001
```

## Deployment (Render)
`Procfile` uses:
```text
web: gunicorn app:app --bind 0.0.0.0:$PORT
```

## Database Notes
- On startup, app creates tables automatically.
- Legacy JSON data from `data/users.json` and `data/trips.json` is migrated once into SQL tables.

## API (`/api/v1`)
All API responses use a consistent JSON envelope with `success`, `message`/`error`, and `data`.

### Endpoints
- `GET /api/v1/health`
- `GET /api/v1/openapi.json`
- `POST /api/v1/auth/signup`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/token`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `POST /api/v1/chat`
- `POST /api/v1/trip`
- `GET /api/v1/trips?user=<username>`
- `GET|POST /api/v1/hotels` (alias: `GET|POST /api/v1/hotel`)
- `GET|POST /api/v1/food` (alias: `GET|POST /api/v1/foods`)
- `GET|POST /api/v1/itinerary` (alias: `GET|POST /api/v1/itineraries`)
- `POST /api/v1/map`

### Example Requests
```bash
curl -X GET http://localhost:5001/api/v1/health

curl -X POST http://localhost:5001/api/v1/auth/signup \
	-H "Content-Type: application/json" \
	-d '{"username":"apiuser","password":"secret123"}'

curl -X POST http://localhost:5001/api/v1/auth/token \
	-H "Content-Type: application/json" \
	-d '{"username":"apiuser","password":"secret123"}'

curl -X POST http://localhost:5001/api/v1/chat \
	-H "Content-Type: application/json" \
	-d '{"message":"Plan 3 days in Tokyo"}'

curl -X GET "http://localhost:5001/api/v1/hotels?city=Tokyo"

curl -X POST http://localhost:5001/api/v1/hotel \
	-H "Content-Type: application/json" \
	-d '{"city":"Tokyo"}'

curl -X GET "http://localhost:5001/api/v1/food?city=Delhi"

curl -X POST http://localhost:5001/api/v1/foods \
	-H "Content-Type: application/json" \
	-d '{"city":"Delhi"}'

curl -X GET "http://localhost:5001/api/v1/itinerary?destination=Paris"

curl -X POST http://localhost:5001/api/v1/itineraries \
	-H "Content-Type: application/json" \
	-d '{"destination":"Paris"}'

curl -X POST http://localhost:5001/api/v1/map \
	-H "Content-Type: application/json" \
	-d '{"origin":"hyderabad","destination":"mumbai"}'
```

## Contract Tests
Run API contract tests with:
```bash
python -m unittest tests/test_api_contract.py
```
# Gen-ai-travel-chatbot
