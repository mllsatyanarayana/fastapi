from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status

from app.models import Incident
from app.schemas import IncidentCreate, IncidentInput, IncidentListResponse
from app.services import IncidentService

router = APIRouter(prefix="/api/v1/incidents", tags=["incidents"])


def get_service(request: Request) -> IncidentService:
    return request.app.state.incident_service


@router.post(
    "",
    response_model=Incident,
    status_code=status.HTTP_201_CREATED,
    summary="Create an incident",
)
def create_incident(payload: IncidentCreate, request: Request) -> Incident:
    return get_service(request).create(payload)


@router.get(
    "",
    response_model=IncidentListResponse,
    summary="List incidents",
)
def list_incidents(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> IncidentListResponse:
    items, total = get_service(request).list(offset=offset, limit=limit)
    return IncidentListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get(
    "/{incident_id}",
    response_model=Incident,
    summary="Get an incident",
)
def get_incident(incident_id: UUID, request: Request) -> Incident:
    return get_service(request).get(incident_id)


@router.put(
    "/{incident_id}",
    response_model=Incident,
    summary="Replace an incident",
)
def replace_incident(
    incident_id: UUID,
    payload: IncidentInput,
    request: Request,
) -> Incident:
    return get_service(request).replace(incident_id, payload)


@router.delete(
    "/{incident_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an incident",
)
def delete_incident(incident_id: UUID, request: Request) -> Response:
    get_service(request).delete(incident_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
