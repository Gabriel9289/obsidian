from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from database import Base, engine
import models  # noqa

from auth import router as auth_router
from subscriptions import router as subscriptions_router
from content import router as content_router
from admin import router as admin_router
from watchlist import router as watchlist_router
from recommendations import router as recommendations_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Obsidian API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/app", StaticFiles(directory="frontend", html=True), name="frontend")

app.include_router(auth_router)
app.include_router(subscriptions_router)
app.include_router(content_router)
app.include_router(admin_router)
app.include_router(watchlist_router)
app.include_router(recommendations_router)

@app.get("/")
def root():
    return {"message": "Obsidian API is running"}