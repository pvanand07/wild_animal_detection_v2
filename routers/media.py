from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request
from sqlmodel import Session, select
from typing import List, Optional
import os
import uuid
from datetime import datetime

from database import get_session
from models import Event, EventMedia
from schemas import EventMediaResponse

router = APIRouter(prefix="/api/v1/events", tags=["media"])


@router.get("/media/all", response_model=List[EventMediaResponse])
async def list_all_event_media(
    session: Session = Depends(get_session),
):
    """List all events that have media attached."""
    all_media = session.exec(select(EventMedia)).all()
    
    return [
        EventMediaResponse(
            event_id=media.event_id,
            thumbnail=media.thumbnail,
            clips=media.get_clips(),
            uploaded_at=media.uploaded_at
        )
        for media in all_media
    ]


@router.get("/{event_id}/media", response_model=Optional[EventMediaResponse])
async def get_event_media(
    event_id: str,
    session: Session = Depends(get_session),
):
    """Get media for an event. Returns null if no media exists."""
    # Check if event exists
    event = session.get(Event, event_id)
    if not event:
        raise HTTPException(
            status_code=404,
            detail={"error": "Event not found", "code": "NOT_FOUND", "event_id": event_id}
        )
    
    # Get media
    media = session.exec(
        select(EventMedia).where(EventMedia.event_id == event_id)
    ).first()
    
    if not media:
        # Return None instead of 404 - event exists but has no media
        return None
    
    return EventMediaResponse(
        event_id=media.event_id,
        thumbnail=media.thumbnail,
        clips=media.get_clips(),
        uploaded_at=media.uploaded_at
    )


@router.post("/{event_id}/media", response_model=EventMediaResponse, status_code=201)
async def upload_event_media(
    event_id: str,
    request: Request,
    thumbnail: Optional[UploadFile] = File(None, description="Thumbnail image"),
    session: Session = Depends(get_session),
):
    """Upload media files for an event."""
    # Check if event exists
    event = session.get(Event, event_id)
    if not event:
        raise HTTPException(
            status_code=404,
            detail={"error": "Event not found", "code": "NOT_FOUND", "event_id": event_id}
        )
    
    # Ensure static directory exists
    static_dir = "static"
    media_dir = os.path.join(static_dir, event_id)
    os.makedirs(media_dir, exist_ok=True)
    
    thumbnail_url = None
    clip_urls = []
    
    # Save thumbnail
    if thumbnail:
        ext = os.path.splitext(thumbnail.filename)[1] or ".jpg"
        thumbnail_filename = f"thumbnail_{uuid.uuid4().hex[:8]}{ext}"
        thumbnail_path = os.path.join(media_dir, thumbnail_filename)
        
        with open(thumbnail_path, "wb") as f:
            content = await thumbnail.read()
            f.write(content)
        
        thumbnail_url = f"/static/{event_id}/{thumbnail_filename}"
    
    # Handle multiple clips from form data
    form = await request.form()
    clips = form.getlist("clips[]")
    if not clips:
        # Try alternative name
        clips = form.getlist("clips")
    
    # Save clips
    for clip in clips:
        if isinstance(clip, UploadFile):
            ext = os.path.splitext(clip.filename)[1] if clip.filename else ".jpg"
            clip_filename = f"clip_{uuid.uuid4().hex[:8]}{ext}"
            clip_path = os.path.join(media_dir, clip_filename)
            
            with open(clip_path, "wb") as f:
                content = await clip.read()
                f.write(content)
            
            clip_urls.append(f"/static/{event_id}/{clip_filename}")
    
    # Check if media already exists for this event
    existing_media = session.exec(
        select(EventMedia).where(EventMedia.event_id == event_id)
    ).first()
    
    if existing_media:
        # Update existing media
        if thumbnail_url:
            existing_media.thumbnail = thumbnail_url
        if clip_urls:
            existing_clips = existing_media.get_clips()
            existing_clips.extend(clip_urls)
            existing_media.set_clips(existing_clips)
        existing_media.uploaded_at = datetime.utcnow()
        session.add(existing_media)
    else:
        # Create new media entry
        if not thumbnail_url:
            raise HTTPException(
                status_code=400,
                detail={"error": "Thumbnail is required", "code": "VALIDATION_ERROR"}
            )
        
        media = EventMedia(
            event_id=event_id,
            thumbnail=thumbnail_url,
            uploaded_at=datetime.utcnow()
        )
        media.set_clips(clip_urls)
        session.add(media)
    
    session.commit()
    
    # Refresh and return
    if existing_media:
        session.refresh(existing_media)
        return EventMediaResponse(
            event_id=existing_media.event_id,
            thumbnail=existing_media.thumbnail,
            clips=existing_media.get_clips(),
            uploaded_at=existing_media.uploaded_at
        )
    else:
        media = session.exec(
            select(EventMedia).where(EventMedia.event_id == event_id)
        ).first()
        return EventMediaResponse(
            event_id=media.event_id,
            thumbnail=media.thumbnail,
            clips=media.get_clips(),
            uploaded_at=media.uploaded_at
        )


@router.delete("/{event_id}/media", status_code=204)
async def delete_event_media(
    event_id: str,
    session: Session = Depends(get_session),
):
    """Delete media for an event. Note: This only removes the database record, not the actual files."""
    # Check if event exists
    event = session.get(Event, event_id)
    if not event:
        raise HTTPException(
            status_code=404,
            detail={"error": "Event not found", "code": "NOT_FOUND", "event_id": event_id}
        )
    
    # Get media
    media = session.exec(
        select(EventMedia).where(EventMedia.event_id == event_id)
    ).first()
    
    if not media:
        raise HTTPException(
            status_code=404,
            detail={"error": "Event media not found", "code": "NOT_FOUND", "event_id": event_id}
        )
    
    session.delete(media)
    session.commit()
    return None


@router.get("/{event_id}/media/stats")
async def get_event_media_stats(
    event_id: str,
    session: Session = Depends(get_session),
):
    """Get statistics about event media (frame count, file sizes, etc.)."""
    # Check if event exists
    event = session.get(Event, event_id)
    if not event:
        raise HTTPException(
            status_code=404,
            detail={"error": "Event not found", "code": "NOT_FOUND", "event_id": event_id}
        )
    
    # Get media
    media = session.exec(
        select(EventMedia).where(EventMedia.event_id == event_id)
    ).first()
    
    if not media:
        return {
            "event_id": event_id,
            "has_media": False,
            "frame_count": 0,
            "clips": []
        }
    
    clips = media.get_clips()
    
    return {
        "event_id": event_id,
        "has_media": True,
        "frame_count": len(clips),
        "thumbnail": media.thumbnail,
        "clips": clips,
        "uploaded_at": media.uploaded_at
    }

