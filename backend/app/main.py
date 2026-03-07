from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.models import User
from app.routers import alerts, auth, export, meta, notes, presets, scans, tradingview, watchlists
from app.security import hash_password
from app.services.seeds import seed_default_presets

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=getattr(settings, "cors_origin_regex", None),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(presets.router)
app.include_router(scans.router)
app.include_router(watchlists.router)
app.include_router(export.router)
app.include_router(notes.router)
app.include_router(alerts.router)
app.include_router(meta.router)
app.include_router(tradingview.router)


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


@app.on_event("startup")
async def startup() -> None:
    await init_db()
    if settings.single_user_mode:
        async with SessionLocal() as session:
            existing = await session.execute(select(User).where(User.email == settings.single_user_email))
            if existing.scalar_one_or_none() is None:
                user = User(
                    email=settings.single_user_email,
                    password_hash=hash_password(settings.single_user_password),
                )
                session.add(user)
                await session.flush()
                await seed_default_presets(session, user.id)
                await session.commit()

