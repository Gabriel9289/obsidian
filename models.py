from sqlalchemy import (
    Column, Integer, String, Text, Boolean,
    ForeignKey, DateTime, Float, Enum, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import enum


# --- Enums ||||||||||||||---------------

class ContentType(str, enum.Enum):
    movie  = "movie"
    series = "series"

class ContentStatus(str, enum.Enum):
    ongoing  = "ongoing"
    ended    = "ended"
    upcoming = "upcoming"

class SubPlan(str, enum.Enum):
    free     = "free"
    basic    = "basic"
    standard = "standard"
    premium  = "premium"

class SubStatus(str, enum.Enum):
    active   = "active"
    expired  = "expired"
    cancelled = "cancelled"


# --- User ||||||||||||||----------------

class User(Base):
    __tablename__ = "users"

    id              = Column(Integer, primary_key=True, index=True)
    email           = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_admin        = Column(Boolean, default=False)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())

    profiles     = relationship("Profile",      back_populates="user",   cascade="all, delete-orphan")
    subscription = relationship("Subscription", back_populates="user",   uselist=False, cascade="all, delete-orphan")


# --- Profile ||||||||||||||-------------
# One account can have up to 5 profiles — kids, adults, etc.
# Watch history, ratings and watchlists belong to a profile, not the account.

class Profile(Base):
    __tablename__ = "profiles"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name       = Column(String(50),  nullable=False)
    avatar_url = Column(String(500), nullable=True)
    is_kids    = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user         = relationship("User",         back_populates="profiles")
    watch_history= relationship("WatchHistory", back_populates="profile",  cascade="all, delete-orphan")
    watchlist    = relationship("Watchlist",    back_populates="profile",  cascade="all, delete-orphan")
    ratings      = relationship("Rating",       back_populates="profile",  cascade="all, delete-orphan")


# --- Subscription ||||||||||||||--------

class Subscription(Base):
    __tablename__ = "subscriptions"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    plan       = Column(Enum(SubPlan),    default=SubPlan.free,    nullable=False)
    status     = Column(Enum(SubStatus),  default=SubStatus.active, nullable=False)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="subscription")


# --- Genre ||||||||||||||---------------

class Genre(Base):
    __tablename__ = "genres"

    id   = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)

    content = relationship("ContentGenre", back_populates="genre", cascade="all, delete-orphan")


# --- Content ||||||||||||||-------------

class Content(Base):
    __tablename__ = "content"

    id           = Column(Integer, primary_key=True, index=True)
    title        = Column(String(255), nullable=False, index=True)
    description  = Column(Text,        nullable=True)
    content_type = Column(Enum(ContentType), nullable=False)
    status       = Column(Enum(ContentStatus), default=ContentStatus.ended)
    poster_url   = Column(String(500), nullable=True)
    backdrop_url = Column(String(500), nullable=True)
    trailer_url  = Column(String(500), nullable=True)
    video_url    = Column(String(500), nullable=True)   # for movies
    release_year = Column(Integer,     nullable=True)
    duration     = Column(Integer,     nullable=True)   # minutes, for movies
    rating       = Column(String(10),  nullable=True)   # "PG", "PG-13", "R", "TV-MA"
    min_plan     = Column(Enum(SubPlan), default=SubPlan.free)  # minimum plan to watch
    is_featured  = Column(Boolean, default=False)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())

    genres        = relationship("ContentGenre",  back_populates="content",  cascade="all, delete-orphan")
    episodes      = relationship("Episode",       back_populates="content",  cascade="all, delete-orphan")
    watch_history = relationship("WatchHistory",  back_populates="content")
    watchlist     = relationship("Watchlist",     back_populates="content",  cascade="all, delete-orphan")
    ratings       = relationship("Rating",        back_populates="content",  cascade="all, delete-orphan")


# --- ContentGenre ||||||||||||||--------

class ContentGenre(Base):
    __tablename__ = "content_genres"
    __table_args__ = (UniqueConstraint("content_id", "genre_id", name="unique_content_genre"),)

    id         = Column(Integer, primary_key=True, index=True)
    content_id = Column(Integer, ForeignKey("content.id",  ondelete="CASCADE"), nullable=False)
    genre_id   = Column(Integer, ForeignKey("genres.id",   ondelete="CASCADE"), nullable=False)

    content = relationship("Content", back_populates="genres")
    genre   = relationship("Genre",   back_populates="content")


# --- Episode ||||||||||||||-------------

class Episode(Base):
    __tablename__ = "episodes"

    id          = Column(Integer, primary_key=True, index=True)
    content_id  = Column(Integer, ForeignKey("content.id", ondelete="CASCADE"), nullable=False)
    season      = Column(Integer, nullable=False, default=1)
    episode_num = Column(Integer, nullable=False)
    title       = Column(String(255), nullable=False)
    description = Column(Text,        nullable=True)
    video_url   = Column(String(500), nullable=True)
    thumbnail_url = Column(String(500), nullable=True)
    duration    = Column(Integer, nullable=True)   # minutes
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    content = relationship("Content", back_populates="episodes")


# --- WatchHistory ||||||||||||||--------
# Tracks progress — powers "Continue Watching".
# progress is percentage watched (0–100).

class WatchHistory(Base):
    __tablename__ = "watch_history"
    __table_args__ = (UniqueConstraint("profile_id", "content_id", name="unique_watch"),)

    id          = Column(Integer, primary_key=True, index=True)
    profile_id  = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    content_id  = Column(Integer, ForeignKey("content.id",  ondelete="CASCADE"), nullable=False)
    episode_id  = Column(Integer, ForeignKey("episodes.id", ondelete="SET NULL"), nullable=True)
    progress    = Column(Float, default=0.0)   # 0.0 to 100.0
    watched_at  = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    profile = relationship("Profile", back_populates="watch_history")
    content = relationship("Content", back_populates="watch_history")
    episode = relationship("Episode")


# --- Watchlist ||||||||||||||-----------

class Watchlist(Base):
    __tablename__ = "watchlist"
    __table_args__ = (UniqueConstraint("profile_id", "content_id", name="unique_watchlist"),)

    id         = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    content_id = Column(Integer, ForeignKey("content.id",  ondelete="CASCADE"), nullable=False)
    added_at   = Column(DateTime(timezone=True), server_default=func.now())

    profile = relationship("Profile", back_populates="watchlist")
    content = relationship("Content", back_populates="watchlist")


# --- Rating ||||||||||||||--------------

class Rating(Base):
    __tablename__ = "ratings"
    __table_args__ = (UniqueConstraint("profile_id", "content_id", name="unique_rating"),)

    id         = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False)
    content_id = Column(Integer, ForeignKey("content.id",  ondelete="CASCADE"), nullable=False)
    score      = Column(Integer, nullable=False)   # 1–5 stars
    review     = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    profile = relationship("Profile", back_populates="ratings")
    content = relationship("Content", back_populates="ratings")