from sqlmodel import SQLModel, Field
from typing import Optional, List
from datetime import datetime
import json


class Event(SQLModel, table=True):
    """Event log model."""
    id: Optional[str] = Field(default=None, primary_key=True)
    start_timestamp: datetime = Field(default_factory=datetime.utcnow)
    end_timestamp: datetime = Field(default_factory=datetime.utcnow)
    type: str = Field(description="Event type: detection, alert, or system")
    severity: str = Field(description="Severity: info, warning, or danger")
    title: str
    description: str
    camera: Optional[str] = None
    objectId: Optional[str] = None


class Notification(SQLModel, table=True):
    """Notification/toast model."""
    id: Optional[str] = Field(default=None, primary_key=True)
    variant: str = Field(description="Variant: default or destructive")
    title: Optional[str] = None
    description: Optional[str] = None
    open: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    dismissed_at: Optional[datetime] = None


class Wildlife(SQLModel, table=True):
    """Wildlife information model."""
    id: Optional[str] = Field(default=None, primary_key=True)
    detected_class: str = Field(description="YOLO detection class name (e.g., buffalo, elephant)")
    commonName: str
    scientificName: str
    description: str
    habitat: str
    behavior: str
    safetyInfo: str
    conservationStatus: str = Field(description="LC, NT, VU, EN, or CR")
    isDangerous: bool = Field(default=False)
    imageUrl: Optional[str] = None


class WildlifeStats(SQLModel, table=True):
    """Wildlife statistics model."""
    id: Optional[int] = Field(default=None, primary_key=True)
    wildlife_id: str = Field(foreign_key="wildlife.id")
    threatLevel: int = Field(ge=0, le=100, description="Threat level percentage")
    proximityScore: int = Field(description="Proximity score in meters")
    accuracy: int = Field(ge=0, le=100, description="Detection accuracy percentage")
    conservation_label: str = Field(description="Human-readable conservation label")
    conservation_colorClass: str = Field(description="CSS color class")
    lastUpdated: datetime = Field(default_factory=datetime.utcnow)


class EventMedia(SQLModel, table=True):
    """Event media model."""
    id: Optional[int] = Field(default=None, primary_key=True)
    event_id: str = Field(foreign_key="event.id")
    thumbnail: str = Field(description="URL to thumbnail image")
    clips: str = Field(description="JSON array of clip/image URLs")
    uploaded_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    
    def get_clips(self) -> List[str]:
        """Parse clips JSON string to list."""
        return json.loads(self.clips) if self.clips else []
    
    def set_clips(self, clips: List[str]) -> None:
        """Set clips as JSON string."""
        self.clips = json.dumps(clips)


class SystemStatus(SQLModel, table=True):
    """System status model."""
    id: Optional[int] = Field(default=None, primary_key=True)
    alert_level: str = Field(description="normal, warning, or danger")
    battery_level: int = Field(ge=0, le=100, description="Battery percentage")
    location: Optional[str] = None
    connectivity_wifi: bool = Field(default=False)
    connectivity_lte: bool = Field(default=False)
    connectivity_signal_strength: int = Field(ge=0, le=5, default=0)
    cameras_active: int = Field(ge=0, default=0)
    cameras_total: int = Field(ge=0, default=0)
    cameras_status: str = Field(default="operational", description="operational, degraded, or offline")
    last_updated: datetime = Field(default_factory=datetime.utcnow)

