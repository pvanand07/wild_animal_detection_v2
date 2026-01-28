from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select, or_
from typing import List
import uuid

from database import get_session
from models import Wildlife, WildlifeStats
from schemas import (
    WildlifeResponse,
    WildlifeStatsResponse,
    WildlifeSearchResponse,
    WildlifeSearchItem,
    WildlifeCreate,
    ConservationInfo,
)

router = APIRouter(prefix="/api/v1/wildlife", tags=["wildlife"])


@router.get("/{wildlife_id}", response_model=WildlifeResponse)
async def get_wildlife(
    wildlife_id: str,
    session: Session = Depends(get_session),
):
    """Get wildlife information by ID."""
    wildlife = session.get(Wildlife, wildlife_id)
    if not wildlife:
        raise HTTPException(
            status_code=404,
            detail={"error": "Wildlife not found", "code": "NOT_FOUND", "wildlife_id": wildlife_id}
        )
    return WildlifeResponse.model_validate(wildlife)


@router.get("/{wildlife_id}/stats", response_model=WildlifeStatsResponse)
async def get_wildlife_stats(
    wildlife_id: str,
    session: Session = Depends(get_session),
):
    """Get wildlife statistics by ID."""
    # Check if wildlife exists
    wildlife = session.get(Wildlife, wildlife_id)
    if not wildlife:
        raise HTTPException(
            status_code=404,
            detail={"error": "Wildlife not found", "code": "NOT_FOUND", "wildlife_id": wildlife_id}
        )
    
    # Get stats
    stats = session.exec(
        select(WildlifeStats).where(WildlifeStats.wildlife_id == wildlife_id)
    ).first()
    
    if not stats:
        raise HTTPException(
            status_code=404,
            detail={"error": "Wildlife stats not found", "code": "NOT_FOUND", "wildlife_id": wildlife_id}
        )
    
    return WildlifeStatsResponse(
        wildlife_id=stats.wildlife_id,
        threatLevel=stats.threatLevel,
        proximityScore=stats.proximityScore,
        accuracy=stats.accuracy,
        conservation=ConservationInfo(
            label=stats.conservation_label,
            colorClass=stats.conservation_colorClass
        ),
        lastUpdated=stats.lastUpdated
    )


@router.get("/by-class/{detected_class}", response_model=List[WildlifeResponse])
async def get_wildlife_by_detected_class(
    detected_class: str,
    session: Session = Depends(get_session),
):
    """
    Get all wildlife entries for a given detected class, sorted alphabetically by scientificName.
    Useful for debugging and understanding which wildlife maps to each YOLO detection class.
    """
    query = select(Wildlife).where(
        Wildlife.detected_class == detected_class
    ).order_by(Wildlife.scientificName)
    
    results = session.exec(query).all()
    
    if not results:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "No wildlife found for this detected class",
                "code": "NOT_FOUND",
                "detected_class": detected_class
            }
        )
    
    return [WildlifeResponse.model_validate(w) for w in results]


@router.get("/search", response_model=WildlifeSearchResponse)
async def search_wildlife(
    q: str = Query(..., description="Search query"),
    limit: int = Query(20, ge=1, le=100, description="Maximum results"),
    session: Session = Depends(get_session),
):
    """Search wildlife by common name or scientific name."""
    if not q or len(q.strip()) == 0:
        raise HTTPException(
            status_code=400,
            detail={"error": "Search query is required", "code": "INVALID_QUERY"}
        )
    
    search_term = f"%{q.strip()}%"
    query = select(Wildlife).where(
        or_(
            Wildlife.commonName.ilike(search_term),
            Wildlife.scientificName.ilike(search_term)
        )
    ).limit(limit)
    
    results = session.exec(query).all()
    
    return WildlifeSearchResponse(
        results=[WildlifeSearchItem.model_validate(w) for w in results],
        total=len(results)
    )


@router.post("", response_model=WildlifeResponse, status_code=201)
async def create_wildlife(
    wildlife_data: WildlifeCreate,
    session: Session = Depends(get_session),
):
    """Create a new wildlife entry."""
    # Validate conservation status
    valid_statuses = ["LC", "NT", "VU", "EN", "CR"]
    if wildlife_data.conservationStatus not in valid_statuses:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "Validation failed",
                "code": "VALIDATION_ERROR",
                "details": {
                    "field": "conservationStatus",
                    "message": f"Conservation status must be one of: {', '.join(valid_statuses)}"
                }
            }
        )
    
    # Generate ID
    wildlife_id = f"wildlife-{uuid.uuid4().hex[:8]}"
    
    wildlife = Wildlife(
        id=wildlife_id,
        **wildlife_data.model_dump()
    )
    
    session.add(wildlife)
    session.commit()
    session.refresh(wildlife)
    
    return WildlifeResponse.model_validate(wildlife)







