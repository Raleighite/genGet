# GenGet

Find areas where athletic activity is high but real estate prices are still low. GenGet overlays Strava segment data with Zillow home value data to surface "opportunity zones" for active lifestyle buyers and investors.

## Features

- **Strava OAuth2** login and segment exploration
- **Interactive Leaflet.js map** centered on Raleigh, NC with draw-to-select
- **Independent layers** — view Strava activity, home prices, or combined scores separately
- **Opportunity scoring** — weighted composite of athletic activity and affordability
- **Dashboard** — ranked table of top opportunity zones by state
- **MongoDB** caching of Strava segments with 7-day TTL
- **Rate limit handling** — proactive throttling within Strava's 100/15min and 1000/day limits

## Architecture

```
Flask (Python) ──> MongoDB
    ├── Strava API (OAuth2, segment explorer)
    ├── Zillow ZHVI CSV (home values by ZIP)
    └── Leaflet.js + Bootstrap 5 (frontend)
```

### Scoring Algorithm

For each ZIP code with both Strava and real estate data:

1. **Activity metric** = `total_efforts + (total_athletes * 2)`
2. **Strava Score** (0–1) = min-max normalized activity
3. **Affordability Score** (0–1) = inverse min-max normalized home value
4. **Opportunity Score** = `strava_weight * strava_score + re_weight * affordability_score`

## Quick Start

### Prerequisites

- Python 3.12+
- MongoDB (local, Docker, or Atlas)
- Strava API application ([register here](https://www.strava.com/settings/api))

### Local Setup

```bash
# Clone
git clone https://github.com/Raleighite/genGet.git
cd genGet

# Virtual environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env with your Strava Client ID, Client Secret, and MongoDB URI

# Start MongoDB (Docker)
docker run -d --name genget-mongo -p 27017:27017 mongo:7

# Import Zillow data (download ZHVI CSV from https://www.zillow.com/research/data/)
# Place CSV in data/ directory, then:
python -m scripts.import_zillow

# Run
python run.py
# Open http://localhost:5000
```

### Docker Compose (recommended)

```bash
cp .env.example .env
# Edit .env with your Strava credentials

docker compose up --build
# Open http://localhost:5000
```

This starts both the Flask app and MongoDB together.

## Project Structure

```
genGet/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── config.py            # Configuration classes
│   ├── extensions.py        # MongoDB connection + indexes
│   ├── routes/
│   │   ├── auth.py          # Strava OAuth2 login/callback/logout
│   │   ├── map.py           # Map and dashboard views
│   │   └── api.py           # REST API (segments, prices, analysis)
│   ├── services/
│   │   ├── strava.py        # Strava API client, rate limiting, caching
│   │   ├── real_estate.py   # Zillow data queries
│   │   ├── scoring.py       # Opportunity scoring algorithm
│   │   └── geocoding.py     # ZIP <-> lat/lng via pgeocode + MongoDB
│   ├── static/              # CSS, JS
│   └── templates/           # Jinja2 templates
├── scripts/
│   └── import_zillow.py     # CLI: import Zillow CSV into MongoDB
├── tests/                   # pytest unit tests
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Strava API Setup

1. Go to https://www.strava.com/settings/api
2. Create an application:
   - **Website**: `http://localhost`
   - **Authorization Callback Domain**: `localhost`
3. Copy **Client ID** and **Client Secret** into your `.env` file

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/auth/login` | Strava OAuth login page |
| `GET` | `/auth/callback` | OAuth callback handler |
| `GET` | `/map/` | Interactive map view |
| `GET` | `/map/dashboard` | Opportunity zones dashboard |
| `POST` | `/api/segments` | Fetch Strava segments for bounds |
| `GET` | `/api/real-estate` | Get home prices within bounds |
| `POST` | `/api/analyze` | Run combined Strava + RE analysis |
| `GET` | `/api/top-opportunities` | Get ranked opportunity zones |

## Testing

```bash
pip install -r requirements-test.txt
pytest
```

Tests use mongomock to avoid requiring a real MongoDB instance.

## CI/CD

GitHub Actions runs on every push and PR:
- Linting with flake8
- Unit tests with pytest
- Docker image build verification

## License

MIT
