from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional

from database import get_db
from models import (
    User, Content, Episode, Genre, ContentGenre,
    WatchHistory, Watchlist, Rating, SubPlan
)
from auth import get_current_user, get_user_plan, can_access, serialize_profile

router = APIRouter(prefix="/content", tags=["Content"])


# --- Serializers ||||||||||||||---------

def serialize_content(
    content: Content,
    db: Session,
    profile_id: int = None,
    user_plan: SubPlan = SubPlan.free,
    full: bool = False
) -> dict:
    genres     = [cg.genre.name for cg in content.genres]
    avg_rating = db.query(func.avg(Rating.score)).filter(
        Rating.content_id == content.id
    ).scalar()
    rating_count = db.query(Rating).filter(Rating.content_id == content.id).count()

    in_watchlist = False
    my_progress  = None
    my_rating    = None
    accessible   = can_access(user_plan, content.min_plan)

    if profile_id:
        in_watchlist = db.query(Watchlist).filter(
            Watchlist.profile_id == profile_id,
            Watchlist.content_id == content.id
        ).first() is not None

        history = db.query(WatchHistory).filter(
            WatchHistory.profile_id == profile_id,
            WatchHistory.content_id == content.id
        ).first()
        if history:
            my_progress = history.progress

        my_r = db.query(Rating).filter(
            Rating.profile_id == profile_id,
            Rating.content_id == content.id
        ).first()
        if my_r:
            my_rating = my_r.score

    data = {
        "id":           content.id,
        "title":        content.title,
        "description":  content.description,
        "content_type": content.content_type,
        "status":       content.status,
        "poster_url":   content.poster_url,
        "backdrop_url": content.backdrop_url,
        "trailer_url":  content.trailer_url,
        "release_year": content.release_year,
        "duration":     content.duration,
        "rating":       content.rating,
        "min_plan":     content.min_plan,
        "is_featured":  content.is_featured,
        "genres":       genres,
        "avg_rating":   round(float(avg_rating), 1) if avg_rating else None,
        "rating_count": rating_count,
        "in_watchlist": in_watchlist,
        "my_progress":  my_progress,
        "my_rating":    my_rating,
        "accessible":   accessible,
    }

    # Only expose video URL if user has access
    if full and accessible:
        data["video_url"] = content.video_url
    elif full:
        data["video_url"] = None

    if full and content.content_type == "series":
        seasons = {}
        for ep in sorted(content.episodes, key=lambda e: (e.season, e.episode_num)):
            if ep.season not in seasons:
                seasons[ep.season] = []
            seasons[ep.season].append(serialize_episode(ep))
        data["seasons"] = seasons

    return data


def serialize_episode(ep: Episode) -> dict:
    return {
        "id":           ep.id,
        "season":       ep.season,
        "episode_num":  ep.episode_num,
        "title":        ep.title,
        "description":  ep.description,
        "video_url":    ep.video_url,
        "thumbnail_url":ep.thumbnail_url,
        "duration":     ep.duration,
    }


# --- Routes ||||||||||||||--------------

@router.get("/")
def browse(
    content_type: Optional[str] = None,
    genre:        Optional[str] = None,
    search:       Optional[str] = None,
    year:         Optional[int] = None,
    profile_id:   Optional[int] = None,
    skip:         int           = 0,
    limit:        int           = 20,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    user_plan = get_user_plan(current_user)
    query     = db.query(Content)

    if content_type:
        query = query.filter(Content.content_type == content_type)
    if year:
        query = query.filter(Content.release_year == year)
    if search:
        query = query.filter(Content.title.ilike(f"%{search}%"))
    if genre:
        query = query.join(ContentGenre).join(Genre).filter(
            Genre.name.ilike(f"%{genre}%")
        )

    contents = query.order_by(Content.created_at.desc()).offset(skip).limit(limit).all()
    return [serialize_content(c, db, profile_id, user_plan) for c in contents]


@router.get("/featured")
def get_featured(
    profile_id:   Optional[int] = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    user_plan = get_user_plan(current_user)
    featured  = db.query(Content).filter(Content.is_featured == True).limit(10).all()
    return [serialize_content(c, db, profile_id, user_plan) for c in featured]


@router.get("/new-releases")
def new_releases(
    profile_id:   Optional[int] = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    user_plan = get_user_plan(current_user)
    contents  = (
        db.query(Content)
        .order_by(Content.created_at.desc())
        .limit(20)
        .all()
    )
    return [serialize_content(c, db, profile_id, user_plan) for c in contents]


@router.get("/genres")
def get_genres(db: Session = Depends(get_db)):
    genres = db.query(Genre).order_by(Genre.name).all()
    return [{"id": g.id, "name": g.name} for g in genres]


@router.get("/by-genre/{genre_name}")
def content_by_genre(
    genre_name:   str,
    profile_id:   Optional[int] = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    user_plan = get_user_plan(current_user)
    genre     = db.query(Genre).filter(Genre.name.ilike(genre_name)).first()
    if not genre:
        return []

    contents = [cg.content for cg in genre.content]
    return [serialize_content(c, db, profile_id, user_plan) for c in contents]


@router.get("/{content_id}")
def get_content(
    content_id:   int,
    profile_id:   Optional[int] = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    user_plan = get_user_plan(current_user)
    return serialize_content(content, db, profile_id, user_plan, full=True)