from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import TickerNote, User
from app.schemas import NoteCreate, NoteOut, NoteUpdate
from app.security import get_current_user

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("", response_model=list[NoteOut])
async def list_notes(
    ticker: str | None = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[NoteOut]:
    stmt = select(TickerNote).where(TickerNote.user_id == user.id)
    if ticker:
        stmt = stmt.where(TickerNote.ticker == ticker.upper())
    result = await session.execute(stmt.order_by(TickerNote.updated_at.desc()))
    notes = result.scalars().all()
    return [NoteOut.model_validate(note) for note in notes]


@router.post("", response_model=NoteOut)
async def create_note(
    payload: NoteCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> NoteOut:
    note = TickerNote(user_id=user.id, ticker=payload.ticker.upper(), body=payload.body)
    session.add(note)
    await session.commit()
    await session.refresh(note)
    return NoteOut.model_validate(note)


@router.put("/{note_id}", response_model=NoteOut)
async def update_note(
    note_id: int,
    payload: NoteUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> NoteOut:
    result = await session.execute(select(TickerNote).where(TickerNote.id == note_id, TickerNote.user_id == user.id))
    note = result.scalar_one_or_none()
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    note.body = payload.body
    await session.commit()
    await session.refresh(note)
    return NoteOut.model_validate(note)


@router.delete("/{note_id}")
async def delete_note(
    note_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    result = await session.execute(select(TickerNote).where(TickerNote.id == note_id, TickerNote.user_id == user.id))
    note = result.scalar_one_or_none()
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    await session.delete(note)
    await session.commit()
    return {"ok": True}

