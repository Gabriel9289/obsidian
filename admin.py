from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List

from database import get_db
from models import User, Content, Episode, Genre, ContentGenre, ContentType, ContentStatus, SubPlan
from auth import get_admin_user

router = APIRouter(prefix="/admin", tags=["Admin"])


# --- Schemas ||||||||||||||-------------

class ContentCreate(BaseModel):
    title:        str
    description:  Optional[str]  = None
    content_type: str             # "movie" or "series"
    status:       Optional[str]  = "ended"
    poster_url:   Optional[str]  = None
    backdrop_url: Optional[str]  = None
    trailer_url:  Optional[str]  = None
    video_url:    Optional[str]  = None
    release_year: Optional[int]  = None
    duration:     Optional[int]  = None
    rating:       Optional[str]  = None
    min_plan:     Optional[str]  = "free"
    is_featured:  Optional[bool] = False
    genres:       Optional[List[str]] = []

class ContentUpdate(BaseModel):
    title:        Optional[str]  = None
    description:  Optional[str]  = None
    status:       Optional[str]  = None
    poster_url:   Optional[str]  = None
    backdrop_url: Optional[str]  = None
    trailer_url:  Optional[str]  = None
    video_url:    Optional[str]  = None
    release_year: Optional[int]  = None
    duration:     Optional[int]  = None
    rating:       Optional[str]  = None
    min_plan:     Optional[str]  = None
    is_featured:  Optional[bool] = None

class EpisodeCreate(BaseModel):
    season:       int
    episode_num:  int
    title:        str
    description:  Optional[str] = None
    video_url:    Optional[str] = None
    thumbnail_url:Optional[str] = None
    duration:     Optional[int] = None

class EpisodeUpdate(BaseModel):
    title:        Optional[str] = None
    description:  Optional[str] = None
    video_url:    Optional[str] = None
    thumbnail_url:Optional[str] = None
    duration:     Optional[int] = None

class GenreCreate(BaseModel):
    name: str


# --- Genre helpers ||||||||||||||-------

def attach_genres(content: Content, genre_names: List[str], db: Session):
    # Remove existing
    db.query(ContentGenre).filter(ContentGenre.content_id == content.id).delete()

    for name in genre_names:
        name = name.strip().title()
        genre = db.query(Genre).filter(Genre.name == name).first()
        if not genre:
            genre = Genre(name=name)
            db.add(genre)
            db.flush()
        db.add(ContentGenre(content_id=content.id, genre_id=genre.id))


# --- Content management ||||||||||||||--

@router.post("/content", status_code=201)
def add_content(
    data:       ContentCreate,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    if data.content_type not in ["movie", "series"]:
        raise HTTPException(status_code=400, detail="content_type must be movie or series")

    # Sanitize optional string fields
    poster_url   = None if data.poster_url   in [None, "", "string"] else data.poster_url
    backdrop_url = None if data.backdrop_url in [None, "", "string"] else data.backdrop_url
    trailer_url  = None if data.trailer_url  in [None, "", "string"] else data.trailer_url
    video_url    = None if data.video_url    in [None, "", "string"] else data.video_url

    content = Content(
        title        = data.title.strip(),
        description  = data.description,
        content_type = ContentType(data.content_type),
        status       = ContentStatus(data.status or "ended"),
        poster_url   = poster_url,
        backdrop_url = backdrop_url,
        trailer_url  = trailer_url,
        video_url    = video_url,
        release_year = data.release_year,
        duration     = data.duration,
        rating       = data.rating,
        min_plan     = SubPlan(data.min_plan or "free"),
        is_featured  = data.is_featured or False,
    )
    db.add(content)
    db.commit()
    db.refresh(content)

    if data.genres:
        attach_genres(content, data.genres, db)
        db.commit()
        db.refresh(content)

    return {
        "id":           content.id,
        "title":        content.title,
        "content_type": content.content_type,
        "genres":       [cg.genre.name for cg in content.genres],
        "min_plan":     content.min_plan,
    }


@router.patch("/content/{content_id}")
def update_content(
    content_id: int,
    data:       ContentUpdate,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    if data.title        is not None: content.title        = data.title.strip()
    if data.description  is not None: content.description  = data.description
    if data.status       is not None: content.status       = ContentStatus(data.status)
    if data.poster_url   is not None: content.poster_url   = data.poster_url
    if data.backdrop_url is not None: content.backdrop_url = data.backdrop_url
    if data.trailer_url  is not None: content.trailer_url  = data.trailer_url
    if data.video_url    is not None: content.video_url    = data.video_url
    if data.release_year is not None: content.release_year = data.release_year
    if data.duration     is not None: content.duration     = data.duration
    if data.rating       is not None: content.rating       = data.rating
    if data.min_plan     is not None: content.min_plan     = SubPlan(data.min_plan)
    if data.is_featured  is not None: content.is_featured  = data.is_featured

    db.commit()
    db.refresh(content)
    return {"id": content.id, "title": content.title, "updated": True}


@router.delete("/content/{content_id}", status_code=204)
def delete_content(
    content_id: int,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    db.delete(content)
    db.commit()


@router.post("/content/{content_id}/genres")
def update_genres(
    content_id:  int,
    genre_names: List[str],
    admin_user:  User    = Depends(get_admin_user),
    db:          Session = Depends(get_db)
):
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    attach_genres(content, genre_names, db)
    db.commit()
    db.refresh(content)
    return {"genres": [cg.genre.name for cg in content.genres]}


@router.post("/content/{content_id}/feature")
def toggle_feature(
    content_id: int,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    content.is_featured = not content.is_featured
    db.commit()
    return {"is_featured": content.is_featured, "title": content.title}


# --- Episode management ||||||||||||||--

@router.post("/content/{content_id}/episodes", status_code=201)
def add_episode(
    content_id: int,
    data:       EpisodeCreate,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    if content.content_type != "series":
        raise HTTPException(status_code=400, detail="Episodes only for series")

    video_url     = None if data.video_url     in [None, "", "string"] else data.video_url
    thumbnail_url = None if data.thumbnail_url in [None, "", "string"] else data.thumbnail_url

    episode = Episode(
        content_id    = content_id,
        season        = data.season,
        episode_num   = data.episode_num,
        title         = data.title.strip(),
        description   = data.description,
        video_url     = video_url,
        thumbnail_url = thumbnail_url,
        duration      = data.duration,
    )
    db.add(episode)
    db.commit()
    db.refresh(episode)

    return {
        "id":          episode.id,
        "season":      episode.season,
        "episode_num": episode.episode_num,
        "title":       episode.title,
    }


@router.patch("/episodes/{episode_id}")
def update_episode(
    episode_id: int,
    data:       EpisodeUpdate,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    if data.title         is not None: episode.title         = data.title.strip()
    if data.description   is not None: episode.description   = data.description
    if data.video_url     is not None: episode.video_url     = data.video_url
    if data.thumbnail_url is not None: episode.thumbnail_url = data.thumbnail_url
    if data.duration      is not None: episode.duration      = data.duration

    db.commit()
    db.refresh(episode)
    return {"id": episode.id, "title": episode.title, "updated": True}


@router.delete("/episodes/{episode_id}", status_code=204)
def delete_episode(
    episode_id: int,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    episode = db.query(Episode).filter(Episode.id == episode_id).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    db.delete(episode)
    db.commit()


# --- Genre management ||||||||||||||----

@router.post("/genres", status_code=201)
def create_genre(
    data:       GenreCreate,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    name = data.name.strip().title()
    if db.query(Genre).filter(Genre.name == name).first():
        raise HTTPException(status_code=400, detail="Genre already exists")

    genre = Genre(name=name)
    db.add(genre)
    db.commit()
    db.refresh(genre)
    return {"id": genre.id, "name": genre.name}


@router.delete("/genres/{genre_id}", status_code=204)
def delete_genre(
    genre_id:   int,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    genre = db.query(Genre).filter(Genre.id == genre_id).first()
    if not genre:
        raise HTTPException(status_code=404, detail="Genre not found")
    db.delete(genre)
    db.commit()


# --- Make user admin ||||||||||||||-----

@router.post("/make-admin/{user_id}")
def make_admin(
    user_id:    int,
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_admin = True
    db.commit()
    return {"message": f"User {user.email} is now admin"}


# --- Stats ||||||||||||||---------------

@router.get("/stats")
def get_stats(
    admin_user: User    = Depends(get_admin_user),
    db:         Session = Depends(get_db)
):
    from models import Subscription, SubPlan as SP
    return {
        "total_content":   db.query(Content).count(),
        "total_movies":    db.query(Content).filter(Content.content_type == "movie").count(),
        "total_series":    db.query(Content).filter(Content.content_type == "series").count(),
        "total_episodes":  db.query(Episode).count(),
        "total_users":     db.query(User).count(),
        "total_genres":    db.query(Genre).count(),
        "subs_free":       db.query(Subscription).filter(Subscription.plan == SP.free).count(),
        "subs_basic":      db.query(Subscription).filter(Subscription.plan == SP.basic).count(),
        "subs_standard":   db.query(Subscription).filter(Subscription.plan == SP.standard).count(),
        "subs_premium":    db.query(Subscription).filter(Subscription.plan == SP.premium).count(),
    }