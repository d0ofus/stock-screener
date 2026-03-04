from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import get_session
from app.models import User, Watchlist, WatchlistItem
from app.schemas import (
    WatchlistCreate,
    WatchlistItemBatchCreate,
    WatchlistItemOut,
    WatchlistOut,
    WatchlistUpdate,
)
from app.security import get_current_user

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


@router.get("", response_model=list[WatchlistOut])
async def list_watchlists(
    session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)
) -> list[WatchlistOut]:
    result = await session.execute(
        select(Watchlist)
        .options(selectinload(Watchlist.items))
        .where(Watchlist.user_id == user.id)
        .order_by(Watchlist.updated_at.desc())
    )
    watchlists = result.scalars().all()
    return [WatchlistOut.model_validate(watchlist) for watchlist in watchlists]


@router.post("", response_model=WatchlistOut)
async def create_watchlist(
    payload: WatchlistCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> WatchlistOut:
    watchlist = Watchlist(user_id=user.id, name=payload.name, notes=payload.notes)
    session.add(watchlist)
    await session.commit()
    await session.refresh(watchlist)
    return WatchlistOut.model_validate(watchlist)


@router.get("/{watchlist_id}", response_model=WatchlistOut)
async def get_watchlist(
    watchlist_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> WatchlistOut:
    result = await session.execute(
        select(Watchlist)
        .options(selectinload(Watchlist.items))
        .where(Watchlist.id == watchlist_id, Watchlist.user_id == user.id)
    )
    watchlist = result.scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    return WatchlistOut.model_validate(watchlist)


@router.put("/{watchlist_id}", response_model=WatchlistOut)
async def update_watchlist(
    watchlist_id: int,
    payload: WatchlistUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> WatchlistOut:
    result = await session.execute(
        select(Watchlist).where(Watchlist.id == watchlist_id, Watchlist.user_id == user.id)
    )
    watchlist = result.scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    if payload.name is not None:
        watchlist.name = payload.name
    if payload.notes is not None:
        watchlist.notes = payload.notes
    await session.commit()
    await session.refresh(watchlist)
    return WatchlistOut.model_validate(watchlist)


@router.delete("/{watchlist_id}")
async def delete_watchlist(
    watchlist_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    result = await session.execute(
        select(Watchlist).where(Watchlist.id == watchlist_id, Watchlist.user_id == user.id)
    )
    watchlist = result.scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    await session.delete(watchlist)
    await session.commit()
    return {"ok": True}


@router.post("/{watchlist_id}/items", response_model=list[WatchlistItemOut])
async def add_watchlist_items(
    watchlist_id: int,
    payload: WatchlistItemBatchCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[WatchlistItemOut]:
    result = await session.execute(
        select(Watchlist).where(Watchlist.id == watchlist_id, Watchlist.user_id == user.id)
    )
    watchlist = result.scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")

    for item in payload.items:
        existing = await session.execute(
            select(WatchlistItem).where(
                WatchlistItem.watchlist_id == watchlist_id, WatchlistItem.ticker == item.ticker.upper()
            )
        )
        if existing.scalar_one_or_none():
            continue
        row = WatchlistItem(
            watchlist_id=watchlist_id,
            ticker=item.ticker.upper(),
            company_name=item.company_name,
            exchange=item.exchange,
            tags=item.tags,
        )
        session.add(row)

    await session.commit()
    items_result = await session.execute(
        select(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist_id).order_by(WatchlistItem.ticker)
    )
    rows = items_result.scalars().all()
    return [WatchlistItemOut.model_validate(row) for row in rows]


@router.delete("/{watchlist_id}/items/{item_id}")
async def delete_watchlist_item(
    watchlist_id: int,
    item_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    result = await session.execute(
        select(Watchlist).where(Watchlist.id == watchlist_id, Watchlist.user_id == user.id)
    )
    watchlist = result.scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")

    item_result = await session.execute(
        select(WatchlistItem).where(WatchlistItem.id == item_id, WatchlistItem.watchlist_id == watchlist_id)
    )
    item = item_result.scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    await session.delete(item)
    await session.commit()
    return {"ok": True}
