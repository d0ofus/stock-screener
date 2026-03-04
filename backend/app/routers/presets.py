from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Preset, User
from app.schemas import PresetCreate, PresetOut, PresetUpdate
from app.security import get_current_user
from app.services.preset_logic import validate_preset_fields

router = APIRouter(prefix="/presets", tags=["presets"])


@router.get("", response_model=list[PresetOut])
async def list_presets(
    session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)
) -> list[PresetOut]:
    result = await session.execute(select(Preset).where(Preset.user_id == user.id).order_by(Preset.updated_at.desc()))
    presets = result.scalars().all()
    return [PresetOut.model_validate(preset) for preset in presets]


@router.post("", response_model=PresetOut)
async def create_preset(
    payload: PresetCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> PresetOut:
    validate_preset_fields(payload)
    preset = Preset(
        user_id=user.id,
        name=payload.name,
        description=payload.description,
        universe=payload.universe,
        columns=payload.columns,
        filters=payload.filters.model_dump(mode="json"),
        sorts=[sort.model_dump(mode="json") for sort in payload.sorts],
        post_filters=[post.model_dump(mode="json") for post in payload.post_filters],
    )
    session.add(preset)
    await session.commit()
    await session.refresh(preset)
    return PresetOut.model_validate(preset)


@router.get("/{preset_id}", response_model=PresetOut)
async def get_preset(
    preset_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> PresetOut:
    result = await session.execute(select(Preset).where(Preset.id == preset_id, Preset.user_id == user.id))
    preset = result.scalar_one_or_none()
    if preset is None:
        raise HTTPException(status_code=404, detail="Preset not found")
    return PresetOut.model_validate(preset)


@router.put("/{preset_id}", response_model=PresetOut)
async def update_preset(
    preset_id: int,
    payload: PresetUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> PresetOut:
    result = await session.execute(select(Preset).where(Preset.id == preset_id, Preset.user_id == user.id))
    preset = result.scalar_one_or_none()
    if preset is None:
        raise HTTPException(status_code=404, detail="Preset not found")

    data = payload.model_dump(exclude_none=True, mode="json")
    merged = {
        "name": data.get("name", preset.name),
        "description": data.get("description", preset.description),
        "universe": data.get("universe", preset.universe),
        "columns": data.get("columns", preset.columns),
        "filters": data.get("filters", preset.filters),
        "sorts": data.get("sorts", preset.sorts),
        "post_filters": data.get("post_filters", preset.post_filters),
    }
    validate_preset_fields(PresetCreate(**merged))

    for key, value in data.items():
        setattr(preset, key, value)

    await session.commit()
    await session.refresh(preset)
    return PresetOut.model_validate(preset)


@router.delete("/{preset_id}")
async def delete_preset(
    preset_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    result = await session.execute(select(Preset).where(Preset.id == preset_id, Preset.user_id == user.id))
    preset = result.scalar_one_or_none()
    if preset is None:
        raise HTTPException(status_code=404, detail="Preset not found")
    await session.delete(preset)
    await session.commit()
    return {"ok": True}

