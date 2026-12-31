from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.models import Incident
from app.repository import IncidentRepositoryProtocol
from app.schemas import IncidentCreate, IncidentInput


class IncidentNotFoundError(Exception):
    def __init__(self, incident_id: UUID) -> None:
        self.incident_id = incident_id
        super().__init__(f"Incident {incident_id} not found")


class IncidentService:
    def __init__(self, repository: IncidentRepositoryProtocol) -> None:
        self._repository = repository

    def create(self, payload: IncidentCreate) -> Incident:
        now = datetime.now(timezone.utc)
        incident = Incident(
            id=uuid4(),
            created_at=now,
            updated_at=now,
            **payload.model_dump(),
        )
        return self._repository.create(incident)

    def get(self, incident_id: UUID) -> Incident:
        incident = self._repository.get_by_id(incident_id)
        if incident is None:
            raise IncidentNotFoundError(incident_id)
        return incident

    def list(self, offset: int, limit: int) -> tuple[list[Incident], int]:
        return self._repository.list(offset=offset, limit=limit)

    def replace(self, incident_id: UUID, payload: IncidentInput) -> Incident:
        existing = self.get(incident_id)
        incident = Incident(
            id=existing.id,
            created_at=existing.created_at,
            updated_at=datetime.now(timezone.utc),
            **payload.model_dump(),
        )
        updated = self._repository.update(incident)
        if updated is None:
            raise IncidentNotFoundError(incident_id)
        return updated

    def delete(self, incident_id: UUID) -> None:
        if not self._repository.delete(incident_id):
            raise IncidentNotFoundError(incident_id)
