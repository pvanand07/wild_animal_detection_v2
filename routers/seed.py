from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from datetime import datetime, timedelta
import uuid
import json
import os

from database import get_session
from models import Event, Notification, Wildlife, WildlifeStats, SystemStatus
from schemas import EventResponse, NotificationResponse, WildlifeResponse

router = APIRouter(prefix="/seed", tags=["seed"])


def _seed_events(session: Session):
    """Internal function to seed events."""
    """Seed sample events."""
    sample_events = [
        {
            "id": "evt-1",
            "start_timestamp": datetime.utcnow() - timedelta(hours=2, minutes=10),
            "end_timestamp": datetime.utcnow() - timedelta(hours=2),
            "type": "detection",
            "severity": "danger",
            "title": "Black Bear Detected",
            "description": "A black bear was detected near the perimeter. Proceed with caution.",
            "camera": "front-cam-01",
            "objectId": "obj-123"
        },
        {
            "id": "evt-2",
            "start_timestamp": datetime.utcnow() - timedelta(hours=5, minutes=15),
            "end_timestamp": datetime.utcnow() - timedelta(hours=5),
            "type": "detection",
            "severity": "warning",
            "title": "Coyote Detected",
            "description": "A coyote was spotted in the area.",
            "camera": "rear-cam-01",
            "objectId": "obj-124"
        },
        {
            "id": "evt-3",
            "start_timestamp": datetime.utcnow() - timedelta(days=1),
            "end_timestamp": datetime.utcnow() - timedelta(days=1),
            "type": "system",
            "severity": "info",
            "title": "System Check Complete",
            "description": "All systems operational.",
            "camera": None,
            "objectId": None
        },
        {
            "id": "evt-4",
            "start_timestamp": datetime.utcnow() - timedelta(hours=1, minutes=5),
            "end_timestamp": datetime.utcnow() - timedelta(hours=1),
            "type": "alert",
            "severity": "warning",
            "title": "Motion Detected",
            "description": "Unusual motion detected in sector 7.",
            "camera": "side-cam-02",
            "objectId": None
        }
    ]
    
    for event_data in sample_events:
        # Check if event already exists
        existing = session.get(Event, event_data["id"])
        if not existing:
            event = Event(**event_data)
            session.add(event)
    
    session.commit()
    return {"message": f"Seeded {len(sample_events)} events", "count": len(sample_events)}


@router.post("/events", status_code=201)
async def seed_events(session: Session = Depends(get_session)):
    """Seed sample events."""
    return _seed_events(session)


def _seed_wildlife(session: Session):
    """Internal function to seed wildlife from JSON file."""
    # Load wildlife data from JSON file
    json_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "wildlife_seed_data.json")
    
    if not os.path.exists(json_path):
        return {
            "error": f"Wildlife seed data file not found at {json_path}",
            "wildlife_count": 0,
            "stats_count": 0
        }
    
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            seed_data = json.load(f)
    except Exception as e:
        return {
            "error": f"Failed to load wildlife seed data: {str(e)}",
            "wildlife_count": 0,
            "stats_count": 0
        }
    
    sample_wildlife = seed_data.get("wildlife", [])
    sample_stats = seed_data.get("wildlife_stats", [])
    
    wildlife_added = 0
    stats_added = 0
    
    for wildlife_data in sample_wildlife:
        existing = session.get(Wildlife, wildlife_data["id"])
        if not existing:
            wildlife = Wildlife(**wildlife_data)
            session.add(wildlife)
            wildlife_added += 1
    
    for stats_data in sample_stats:
        existing = session.exec(
            select(WildlifeStats).where(WildlifeStats.wildlife_id == stats_data["wildlife_id"])
        ).first()
        if not existing:
            stats = WildlifeStats(**stats_data)
            session.add(stats)
            stats_added += 1
    
    session.commit()
    return {
        "message": f"Seeded {wildlife_added} wildlife entries and {stats_added} stats from JSON",
        "wildlife_count": wildlife_added,
        "stats_count": stats_added
    }


@router.post("/wildlife", status_code=201)
async def seed_wildlife(session: Session = Depends(get_session)):
    """Seed sample wildlife data."""
    return _seed_wildlife(session)


def _seed_notifications(session: Session):
    """Internal function to seed notifications."""
    """Seed sample notifications."""
    sample_notifications = [
        {
            "id": "notif-1",
            "variant": "destructive",
            "title": "High Alert",
            "description": "Dangerous wildlife detected nearby",
            "open": True,
            "created_at": datetime.utcnow() - timedelta(minutes=30),
            "dismissed_at": None
        },
        {
            "id": "notif-2",
            "variant": "default",
            "title": "System Update",
            "description": "Camera system updated successfully",
            "open": True,
            "created_at": datetime.utcnow() - timedelta(hours=2),
            "dismissed_at": None
        },
        {
            "id": "notif-3",
            "variant": "default",
            "title": "Motion Detected",
            "description": "Motion detected in sector 5",
            "open": False,
            "created_at": datetime.utcnow() - timedelta(hours=5),
            "dismissed_at": datetime.utcnow() - timedelta(hours=4)
        }
    ]
    
    for notif_data in sample_notifications:
        existing = session.get(Notification, notif_data["id"])
        if not existing:
            notification = Notification(**notif_data)
            session.add(notification)
    
    session.commit()
    return {"message": f"Seeded {len(sample_notifications)} notifications", "count": len(sample_notifications)}


@router.post("/notifications", status_code=201)
async def seed_notifications(session: Session = Depends(get_session)):
    """Seed sample notifications."""
    return _seed_notifications(session)


def _seed_status(session: Session):
    """Internal function to seed system status."""
    """Seed system status."""
    existing = session.exec(select(SystemStatus).order_by(SystemStatus.last_updated.desc())).first()
    
    if not existing:
        status = SystemStatus(
            alert_level="normal",
            battery_level=85,
            location="Wildlife Preserve - Sector 7",
            connectivity_wifi=True,
            connectivity_lte=False,
            connectivity_signal_strength=4,
            cameras_active=4,
            cameras_total=4,
            cameras_status="operational"
        )
        session.add(status)
        session.commit()
        return {"message": "Seeded system status", "count": 1}
    
    return {"message": "System status already exists", "count": 0}


@router.post("/status", status_code=201)
async def seed_status(session: Session = Depends(get_session)):
    """Seed system status."""
    return _seed_status(session)


@router.post("/all", status_code=201)
async def seed_all(session: Session = Depends(get_session)):
    """Seed all data types."""
    results = {}
    
    # Seed events
    try:
        events_result = _seed_events(session)
        results["events"] = events_result
    except Exception as e:
        results["events"] = {"error": str(e)}
    
    # Seed wildlife
    try:
        wildlife_result = _seed_wildlife(session)
        results["wildlife"] = wildlife_result
    except Exception as e:
        results["wildlife"] = {"error": str(e)}
    
    # Seed notifications
    try:
        notifications_result = _seed_notifications(session)
        results["notifications"] = notifications_result
    except Exception as e:
        results["notifications"] = {"error": str(e)}
    
    # Seed status
    try:
        status_result = _seed_status(session)
        results["status"] = status_result
    except Exception as e:
        results["status"] = {"error": str(e)}
    
    return {"message": "Seeding completed", "results": results}

