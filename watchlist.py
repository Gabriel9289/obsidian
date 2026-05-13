from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from database import get_db
from models import (
    User, Profile, Content, WatchHistory,
    Watchlist, Rating, SubPlan
)
from auth import get_current_user, get_user_plan
from content import serialize_content

router = APIRouter(prefix="/me", tags=["Watchlist & History"])


# --- Schemas ||||||||||||||-------------

class ProgressUpdate(BaseModel):
    profile_id:  int
    progress:    float          # 0.0 to 100.0
    episode_id:  Optional[int] = None

class RatingCreate(BaseModel):
    profile_id: int
    score:      int             # 1 to 5
    review:     Optional[str]  = None


# --- Profile ownership guard ---------------------

def get_profile(profile_id: int, user: User, db: Session) -> Profile:
    profile = db.query(Profile).filter(
        Profile.id      == profile_id,
        Profile.user_id == user.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


# --- Watch history ||||||||||||||-------

@router.post("/content/{content_id}/progress")
def update_progress(
    content_id:   int,
    data:         ProgressUpdate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile = get_profile(data.profile_id, current_user, db)
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    if data.progress < 0 or data.progress > 100:
        raise HTTPException(status_code=400, detail="Progress must be 0–100")

    existing = db.query(WatchHistory).filter(
        WatchHistory.profile_id == profile.id,
        WatchHistory.content_id == content_id
    ).first()

    if existing:
        existing.progress   = data.progress
        existing.episode_id = data.episode_id
    else:
        db.add(WatchHistory(
            profile_id = profile.id,
            content_id = content_id,
            episode_id = data.episode_id,
            progress   = data.progress,
        ))

    db.commit()
    return {"progress": data.progress, "content_id": content_id}


@router.get("/continue-watching")
def continue_watching(
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile   = get_profile(profile_id, current_user, db)
    user_plan = get_user_plan(current_user)

    # Progress > 0 and < 95 — not finished
    history = (
        db.query(WatchHistory)
        .filter(
            WatchHistory.profile_id == profile.id,
            WatchHistory.progress   > 0,
            WatchHistory.progress   < 95,
        )
        .order_by(WatchHistory.watched_at.desc())
        .limit(10)
        .all()
    )

    return [
        {
            **serialize_content(h.content, db, profile.id, user_plan),
            "progress":   h.progress,
            "episode_id": h.episode_id,
        }
        for h in history
    ]


@router.get("/watch-history")
def get_history(
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile   = get_profile(profile_id, current_user, db)
    user_plan = get_user_plan(current_user)

    history = (
        db.query(WatchHistory)
        .filter(WatchHistory.profile_id == profile.id)
        .order_by(WatchHistory.watched_at.desc())
        .limit(30)
        .all()
    )

    return [
        {
            **serialize_content(h.content, db, profile.id, user_plan),
            "progress":  h.progress,
            "watched_at":h.watched_at.isoformat(),
        }
        for h in history
    ]


@router.delete("/content/{content_id}/history", status_code=204)
def remove_from_history(
    content_id:   int,
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile = get_profile(profile_id, current_user, db)
    history = db.query(WatchHistory).filter(
        WatchHistory.profile_id == profile.id,
        WatchHistory.content_id == content_id
    ).first()
    if not history:
        raise HTTPException(status_code=404, detail="Not in history")
    db.delete(history)
    db.commit()


# --- Watchlist ||||||||||||||-----------

@router.post("/content/{content_id}/watchlist")
def toggle_watchlist(
    content_id:   int,
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile = get_profile(profile_id, current_user, db)
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    existing = db.query(Watchlist).filter(
        Watchlist.profile_id == profile.id,
        Watchlist.content_id == content_id
    ).first()

    if existing:
        db.delete(existing)
        added = False
    else:
        db.add(Watchlist(profile_id=profile.id, content_id=content_id))
        added = True

    db.commit()
    return {"in_watchlist": added, "content_id": content_id}


@router.get("/watchlist")
def get_watchlist(
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile   = get_profile(profile_id, current_user, db)
    user_plan = get_user_plan(current_user)

    items = (
        db.query(Watchlist)
        .filter(Watchlist.profile_id == profile.id)
        .order_by(Watchlist.added_at.desc())
        .all()
    )
    return [serialize_content(i.content, db, profile.id, user_plan) for i in items]


# --- Ratings ||||||||||||||-------------

@router.post("/content/{content_id}/rate")
def rate_content(
    content_id:   int,
    data:         RatingCreate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile = get_profile(data.profile_id, current_user, db)
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    if data.score < 1 or data.score > 5:
        raise HTTPException(status_code=400, detail="Score must be 1–5")

    existing = db.query(Rating).filter(
        Rating.profile_id == profile.id,
        Rating.content_id == content_id
    ).first()

    if existing:
        existing.score  = data.score
        existing.review = data.review
    else:
        db.add(Rating(
            profile_id = profile.id,
            content_id = content_id,
            score      = data.score,
            review     = data.review,
        ))

    db.commit()
    return {"score": data.score, "content_id": content_id}


@router.get("/content/{content_id}/ratings")
def get_ratings(
    content_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    ratings = (
        db.query(Rating)
        .filter(Rating.content_id == content_id)
        .order_by(Rating.created_at.desc())
        .all()
    )
    return [
        {
            "score":      r.score,
            "review":     r.review,
            "created_at": r.created_at.isoformat(),
            "profile":    r.profile.name,
        }
        for r in ratings
    ]