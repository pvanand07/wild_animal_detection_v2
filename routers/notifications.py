from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from typing import Optional

from database import get_session
from models import Notification
from schemas import NotificationResponse, NotificationListResponse

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse)
async def get_notifications(
    status: Optional[str] = Query(None, description="Filter by status: active, dismissed, or all"),
    variant: Optional[str] = Query(None, description="Filter by variant: default or destructive"),
    session: Session = Depends(get_session),
):
    """Get all notifications with optional filtering."""
    query = select(Notification)
    
    # Apply filters
    if status == "active":
        query = query.where(Notification.open == True)
    elif status == "dismissed":
        query = query.where(Notification.open == False)
    # If status is "all" or None, show all
    
    if variant:
        query = query.where(Notification.variant == variant)
    
    notifications = session.exec(query).all()
    total = len(notifications)
    
    return NotificationListResponse(
        notifications=[NotificationResponse.model_validate(notif) for notif in notifications],
        total=total
    )


@router.delete("/{notification_id}", status_code=204)
async def delete_notification(
    notification_id: str,
    session: Session = Depends(get_session),
):
    """Delete a notification by ID."""
    notification = session.get(Notification, notification_id)
    if not notification:
        raise HTTPException(
            status_code=404,
            detail={"error": "Notification not found", "code": "NOT_FOUND", "notification_id": notification_id}
        )
    session.delete(notification)
    session.commit()
    return None







