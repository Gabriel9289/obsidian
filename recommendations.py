from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import numpy as np

from database import get_db
from models import User, Profile, Content, WatchHistory, ContentGenre, Genre
from auth import get_current_user, get_user_plan
from content import serialize_content

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


# --- Build content feature strings --------------

def build_feature_string(content: Content) -> str:
    genres = [cg.genre.name for cg in content.genres]
    # Repeat genres to give them more weight,
    # add content type and rating for extra signal
    parts = genres * 2
    if content.content_type:
        parts.append(content.content_type)
    if content.rating:
        parts.append(content.rating)
    return " ".join(parts).lower()


# --- TF-IDF similarity engine --------------------

def get_similar_content(
    target_ids:   List[int],
    all_content:  List[Content],
    top_n:        int = 10,
    exclude_ids:  set = None
) -> List[Content]:
    if not all_content or not target_ids:
        return []

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
    except ImportError:
        return []

    exclude_ids = exclude_ids or set()

    # Build feature strings for all content
    features = [build_feature_string(c) for c in all_content]
    id_to_idx = {c.id: i for i, c in enumerate(all_content)}

    # TF-IDF matrix
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        tfidf_matrix = vectorizer.fit_transform(features)
    except Exception:
        return []

    # Average the vectors of all target content (what the user has watched)
    target_vectors = []
    for tid in target_ids:
        if tid in id_to_idx:
            target_vectors.append(tfidf_matrix[id_to_idx[tid]])

    if not target_vectors:
        return []

    # Stack and average
    import scipy.sparse as sp
    avg_vector = sp.csr_matrix(
        np.mean([v.toarray() for v in target_vectors], axis=0)
    )

    # Compute similarity against all content
    scores = cosine_similarity(avg_vector, tfidf_matrix).flatten()

    # Sort by score, exclude already watched and target content
    ranked = sorted(
        enumerate(scores),
        key=lambda x: x[1],
        reverse=True
    )

    results = []
    for idx, score in ranked:
        c = all_content[idx]
        if c.id in target_ids:
            continue
        if c.id in exclude_ids:
            continue
        results.append(c)
        if len(results) >= top_n:
            break

    return results


# --- Routes ||||||||||||||--------------

@router.get("/for-you")
def get_recommendations(
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    # Validate profile belongs to user
    profile = db.query(Profile).filter(
        Profile.id      == profile_id,
        Profile.user_id == current_user.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    user_plan = get_user_plan(current_user)

    # Get what this profile has watched
    history = db.query(WatchHistory).filter(
        WatchHistory.profile_id == profile.id,
        WatchHistory.progress   > 10   # at least 10% in
    ).all()

    # If no watch history — return featured + new releases
    if not history:
        fallback = (
            db.query(Content)
            .filter(Content.is_featured == True)
            .limit(10)
            .all()
        )
        if not fallback:
            fallback = db.query(Content).order_by(Content.created_at.desc()).limit(10).all()
        return [serialize_content(c, db, profile.id, user_plan) for c in fallback]

    watched_ids    = {h.content_id for h in history}
    all_content    = db.query(Content).all()

    recommendations = get_similar_content(
        target_ids  = list(watched_ids),
        all_content = all_content,
        top_n       = 12,
        exclude_ids = watched_ids
    )

    return [serialize_content(c, db, profile.id, user_plan) for c in recommendations]


@router.get("/because-you-watched/{content_id}")
def because_you_watched(
    content_id:   int,
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    profile = db.query(Profile).filter(
        Profile.id      == profile_id,
        Profile.user_id == current_user.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    content = db.query(Content).filter(Content.id == content_id).first()
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    user_plan   = get_user_plan(current_user)
    all_content = db.query(Content).all()

    similar = get_similar_content(
        target_ids  = [content_id],
        all_content = all_content,
        top_n       = 8,
        exclude_ids = {content_id}
    )

    return {
        "because_you_watched": content.title,
        "recommendations": [
            serialize_content(c, db, profile.id, user_plan)
            for c in similar
        ]
    }


@router.get("/top-rated")
def top_rated(
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    from sqlalchemy import func
    from models import Rating

    profile   = db.query(Profile).filter(
        Profile.id      == profile_id,
        Profile.user_id == current_user.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    user_plan = get_user_plan(current_user)

    # Content with at least 1 rating, ordered by avg score
    top = (
        db.query(Content, func.avg(Rating.score).label("avg_score"))
        .join(Rating, Rating.content_id == Content.id)
        .group_by(Content.id)
        .having(func.count(Rating.id) >= 1)
        .order_by(func.avg(Rating.score).desc())
        .limit(20)
        .all()
    )

    return [
        serialize_content(c, db, profile.id, user_plan)
        for c, _ in top
    ]


@router.get("/trending")
def trending(
    profile_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    from sqlalchemy import func

    profile   = db.query(Profile).filter(
        Profile.id      == profile_id,
        Profile.user_id == current_user.id
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    user_plan = get_user_plan(current_user)

    # Most watched in history = trending
    popular = (
        db.query(Content, func.count(WatchHistory.id).label("watch_count"))
        .join(WatchHistory, WatchHistory.content_id == Content.id)
        .group_by(Content.id)
        .order_by(func.count(WatchHistory.id).desc())
        .limit(20)
        .all()
    )

    # Fallback to newest if no history
    if not popular:
        fallback = db.query(Content).order_by(Content.created_at.desc()).limit(20).all()
        return [serialize_content(c, db, profile.id, user_plan) for c in fallback]

    return [
        serialize_content(c, db, profile.id, user_plan)
        for c, _ in popular
    ]