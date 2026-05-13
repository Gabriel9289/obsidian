# Obsidian 🎬

A full-stack Netflix-inspired streaming platform with ML recommendations, built with FastAPI and PostgreSQL.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.4-f7931e)

## Features

- Email-only auth — no username, Netflix style
- Multiple profiles per account (up to 5)
- Subscription tiers — Free / Basic / Standard / Premium
- Content access gated by subscription plan
- Video URL served only to users with sufficient plan
- Movie and TV series with seasons and episodes
- Watch history with progress tracking (0–100%)
- Continue Watching row — items between 0–95% progress
- Watchlist (My List) per profile
- 1–5 star ratings with written reviews
- ML recommendations — TF-IDF cosine similarity on genres
- "Because you watched" — similar content engine
- Trending — most watched content
- Top Rated — highest average score
- Admin panel — add/edit/delete content, manage genres
- Browse with search, genre, type and plan filters
- Dark theme with Netflix-style UI

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy ORM |
| Database | PostgreSQL |
| ML Engine | scikit-learn — TF-IDF + cosine similarity |
| Auth | JWT, bcrypt |
| Frontend | HTML5, CSS3, Vanilla JavaScript |

## Project Structure

```
obsidian/
├── main.py
├── database.py
├── models.py            # 11 models
├── auth.py              # Register, login, profile management
├── subscriptions.py     # Plans, subscribe, cancel
├── content.py           # Browse, search, filter, genres
├── admin.py             # Content & episode management
├── watchlist.py         # History, watchlist, ratings
├── recommendations.py   # TF-IDF ML engine
└── frontend/
    ├── index.html       # Profile selector + home rows
    ├── login.html
    ├── watch.html       # Player + episodes + ratings
    └── browse.html      # Search + filter grid
```

## How ML Recommendations Work

Each content item's genres are converted to a TF-IDF vector.
Cosine similarity is computed between all items.
Based on a profile's watch history, the engine finds the most similar unwatched content.
New profiles with no history fall back to featured content.

```python
# Simplified
vectorizer    = TfidfVectorizer()
tfidf_matrix  = vectorizer.fit_transform(genre_strings)
scores        = cosine_similarity(watched_avg_vector, tfidf_matrix)
recommendations = top_n_unseen(scores)
```

## Subscription Plans

| Plan | Price | Quality | Screens |
|---|---|---|---|
| Free | R0 | 480p | 1 |
| Basic | R99/mo | 720p | 1 |
| Standard | R149/mo | 1080p | 2 |
| Premium | R199/mo | 4K | 4 |

## Getting Started

```bash
git clone https://github.com/Gabriel9289/obsidian.git
cd obsidian/backend
python -m venv venv && venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# CREATE DATABASE obsidian; in PostgreSQL
uvicorn main:app --reload
```

Make yourself admin:
```sql
UPDATE users SET is_admin = true WHERE id = 1;
```

Open `http://127.0.0.1:8000/app/login.html`

## Database Models

`User` · `Profile` · `Subscription` · `Genre` · `Content` · `ContentGenre` · `Episode` · `WatchHistory` · `Watchlist` · `Rating`

## Author

**Gabriel** — Pretoria, South Africa
[GitHub](https://github.com/Gabriel9289)