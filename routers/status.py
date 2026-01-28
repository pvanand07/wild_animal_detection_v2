from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from datetime import datetime

from database import get_session
from models import SystemStatus
from schemas import SystemStatusResponse, SystemStatusUpdate, ConnectivityInfo, CamerasInfo

router = APIRouter(prefix="/api/v1/status", tags=["status"])


@router.get("", response_model=SystemStatusResponse)
async def get_system_status(
    session: Session = Depends(get_session),
):
    """Get current system status."""
    # Get the latest status (assuming single status record or most recent)
    status = session.exec(select(SystemStatus).order_by(SystemStatus.last_updated.desc())).first()
    
    if not status:
        # Return default status if none exists
        return SystemStatusResponse(
            alert_level="normal",
            battery_level=100,
            location=None,
            connectivity=ConnectivityInfo(
                wifi=False,
                lte=False,
                signal_strength=0
            ),
            cameras=CamerasInfo(
                active=0,
                total=0,
                status="offline"
            ),
            last_updated=datetime.utcnow()
        )
    
    return SystemStatusResponse(
        alert_level=status.alert_level,
        battery_level=status.battery_level,
        location=status.location,
        connectivity=ConnectivityInfo(
            wifi=status.connectivity_wifi,
            lte=status.connectivity_lte,
            signal_strength=status.connectivity_signal_strength
        ),
        cameras=CamerasInfo(
            active=status.cameras_active,
            total=status.cameras_total,
            status=status.cameras_status
        ),
        last_updated=status.last_updated
    )


@router.put("", response_model=SystemStatusResponse)
async def update_system_status(
    status_update: SystemStatusUpdate,
    session: Session = Depends(get_session),
):
    """Update system status."""
    # Get existing status or create new one
    status = session.exec(select(SystemStatus).order_by(SystemStatus.last_updated.desc())).first()
    
    if not status:
        # Create new status with defaults
        status = SystemStatus(
            alert_level="normal",
            battery_level=100,
            location=None,
            connectivity_wifi=False,
            connectivity_lte=False,
            connectivity_signal_strength=0,
            cameras_active=0,
            cameras_total=0,
            cameras_status="offline"
        )
    
    # Update fields
    if status_update.alert_level is not None:
        if status_update.alert_level not in ["normal", "warning", "danger"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "Validation failed",
                    "code": "VALIDATION_ERROR",
                    "details": {
                        "field": "alert_level",
                        "message": "Alert level must be one of: normal, warning, danger"
                    }
                }
            )
        status.alert_level = status_update.alert_level
    
    if status_update.battery_level is not None:
        status.battery_level = status_update.battery_level
    
    if status_update.location is not None:
        status.location = status_update.location
    
    status.last_updated = datetime.utcnow()
    
    session.add(status)
    session.commit()
    session.refresh(status)
    
    return SystemStatusResponse(
        alert_level=status.alert_level,
        battery_level=status.battery_level,
        location=status.location,
        connectivity=ConnectivityInfo(
            wifi=status.connectivity_wifi,
            lte=status.connectivity_lte,
            signal_strength=status.connectivity_signal_strength
        ),
        cameras=CamerasInfo(
            active=status.cameras_active,
            total=status.cameras_total,
            status=status.cameras_status
        ),
        last_updated=status.last_updated
    )







