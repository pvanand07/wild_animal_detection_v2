from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from typing import Optional
from datetime import datetime

from database import get_session
from models import Event
from schemas import EventResponse, EventListResponse

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("", response_model=EventListResponse)
async def get_events(
    event_type: Optional[str] = Query(None, alias="type", description="Filter by event type"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    camera: Optional[str] = Query(None, description="Filter by camera identifier"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of events"),
    offset: int = Query(0, ge=0, description="Number of events to skip"),
    start_date: Optional[str] = Query(None, description="ISO 8601 start date"),
    end_date: Optional[str] = Query(None, description="ISO 8601 end date"),
    session: Session = Depends(get_session),
):
    """Get all events with optional filtering."""
    query = select(Event)
    
    # Apply filters
    if event_type:
        query = query.where(Event.type == event_type)
    if severity:
        query = query.where(Event.severity == severity)
    if camera:
        query = query.where(Event.camera == camera)
    if start_date:
        try:
            start_dt = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            query = query.where(Event.start_timestamp >= start_dt)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={"error": "Invalid start_date format", "code": "INVALID_DATE"}
            ) from exc
    if end_date:
        try:
            end_dt = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
            query = query.where(Event.end_timestamp <= end_dt)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={"error": "Invalid end_date format", "code": "INVALID_DATE"}
            ) from exc
    
    # Get total count (execute same query without pagination)
    total = len(session.exec(query).all())
    
    # Order by start_timestamp descending (most recent first)
    query = query.order_by(Event.start_timestamp.desc())
    
    # Apply pagination
    events = session.exec(query.offset(offset).limit(limit)).all()
    
    return EventListResponse(
        events=[EventResponse.model_validate(event) for event in events],
        total=total,
        limit=limit,
        offset=offset
    )


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: str,
    session: Session = Depends(get_session),
):
    """Get a specific event by ID."""
    event = session.get(Event, event_id)
    if not event:
        raise HTTPException(
            status_code=404,
            detail={"error": "Event not found", "code": "NOT_FOUND", "event_id": event_id}
        )
    return EventResponse.model_validate(event)


@router.delete("/{event_id}", status_code=204)
async def delete_event(
    event_id: str,
    session: Session = Depends(get_session),
):
    """Delete an event by ID."""
    event = session.get(Event, event_id)
    if not event:
        raise HTTPException(
            status_code=404,
            detail={"error": "Event not found", "code": "NOT_FOUND", "event_id": event_id}
        )
    session.delete(event)
    session.commit()
    return None

