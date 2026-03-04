from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Alert, User
from app.schemas import AlertCreate, AlertOut, AlertUpdate
from app.security import get_current_user

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)
) -> list[AlertOut]:
    result = await session.execute(select(Alert).where(Alert.user_id == user.id).order_by(Alert.created_at.desc()))
    alerts = result.scalars().all()
    return [AlertOut.model_validate(alert) for alert in alerts]


@router.post("", response_model=AlertOut)
async def create_alert(
    payload: AlertCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> AlertOut:
    alert = Alert(
        user_id=user.id,
        ticker=payload.ticker.upper(),
        rule_type=payload.rule_type,
        threshold=payload.threshold,
        is_active=payload.is_active,
    )
    session.add(alert)
    await session.commit()
    await session.refresh(alert)
    return AlertOut.model_validate(alert)


@router.put("/{alert_id}", response_model=AlertOut)
async def update_alert(
    alert_id: int,
    payload: AlertUpdate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> AlertOut:
    result = await session.execute(select(Alert).where(Alert.id == alert_id, Alert.user_id == user.id))
    alert = result.scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    if payload.threshold is not None:
        alert.threshold = payload.threshold
    if payload.is_active is not None:
        alert.is_active = payload.is_active
    await session.commit()
    await session.refresh(alert)
    return AlertOut.model_validate(alert)


@router.delete("/{alert_id}")
async def delete_alert(
    alert_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> dict:
    result = await session.execute(select(Alert).where(Alert.id == alert_id, Alert.user_id == user.id))
    alert = result.scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    await session.delete(alert)
    await session.commit()
    return {"ok": True}

