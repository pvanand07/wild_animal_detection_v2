from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# Event Schemas
class EventCreate(BaseModel):
    """Schema for creating an event."""
    type: str = Field(..., description="Event type: detection, alert, or system")
    severity: str = Field(..., description="Severity: info, warning, or danger")
    title: str
    description: str
    camera: Optional[str] = None
    objectId: Optional[str] = None


class EventResponse(BaseModel):
    """Schema for event response."""
    id: str
    start_timestamp: datetime
    end_timestamp: datetime
    type: str
    severity: str
    title: str
    description: str
    camera: Optional[str] = None
    objectId: Optional[str] = None

    class Config:
        from_attributes = True


class EventListResponse(BaseModel):
    """Schema for event list response."""
    events: List[EventResponse]
    total: int
    limit: int
    offset: int


# Notification Schemas
class NotificationResponse(BaseModel):
    """Schema for notification response."""
    id: str
    variant: str
    title: Optional[str] = None
    description: Optional[str] = None
    open: bool
    created_at: datetime
    dismissed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class NotificationListResponse(BaseModel):
    """Schema for notification list response."""
    notifications: List[NotificationResponse]
    total: int


# Wildlife Schemas
class WildlifeCreate(BaseModel):
    """Schema for creating wildlife entry."""
    detected_class: str = Field(..., description="YOLO detection class name (e.g., buffalo, elephant)")
    commonName: str
    scientificName: str
    description: str
    habitat: str
    behavior: str
    safetyInfo: str
    conservationStatus: str = Field(..., description="LC, NT, VU, EN, or CR")
    isDangerous: bool = False
    imageUrl: Optional[str] = None


class WildlifeResponse(BaseModel):
    """Schema for wildlife response."""
    id: str
    detected_class: str
    commonName: str
    scientificName: str
    description: str
    habitat: str
    behavior: str
    safetyInfo: str
    conservationStatus: str
    isDangerous: bool
    imageUrl: Optional[str] = None

    class Config:
        from_attributes = True


class ConservationInfo(BaseModel):
    """Conservation information schema."""
    label: str
    colorClass: str


class WildlifeStatsResponse(BaseModel):
    """Schema for wildlife stats response."""
    wildlife_id: str
    threatLevel: int
    proximityScore: int
    accuracy: int
    conservation: ConservationInfo
    lastUpdated: datetime

    class Config:
        from_attributes = True


class WildlifeSearchItem(BaseModel):
    """Schema for wildlife search result item."""
    id: str
    detected_class: str
    commonName: str
    scientificName: str
    isDangerous: bool
    conservationStatus: str

    class Config:
        from_attributes = True


class WildlifeSearchResponse(BaseModel):
    """Schema for wildlife search response."""
    results: List[WildlifeSearchItem]
    total: int


# Event Media Schemas
class EventMediaResponse(BaseModel):
    """Schema for event media response."""
    event_id: str
    thumbnail: str
    clips: List[str]
    uploaded_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# System Status Schemas
class ConnectivityInfo(BaseModel):
    """Connectivity information schema."""
    wifi: bool
    lte: bool
    signal_strength: int


class CamerasInfo(BaseModel):
    """Cameras information schema."""
    active: int
    total: int
    status: str


class SystemStatusResponse(BaseModel):
    """Schema for system status response."""
    alert_level: str
    battery_level: int
    location: Optional[str] = None
    connectivity: ConnectivityInfo
    cameras: CamerasInfo
    last_updated: datetime

    class Config:
        from_attributes = True


class SystemStatusUpdate(BaseModel):
    """Schema for updating system status."""
    alert_level: Optional[str] = None
    battery_level: Optional[int] = Field(None, ge=0, le=100)
    location: Optional[str] = None


# Error Schemas
class ErrorResponse(BaseModel):
    """Schema for error response."""
    error: str
    code: str
    details: Optional[dict] = None







