from datetime import datetime, timezone
from threading import RLock
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import Incident
from app.orm_models import IncidentORM


class IncidentRepositoryProtocol(Protocol):
    def create(self, incident: Incident) -> Incident: ...

    def get_by_id(self, incident_id: UUID) -> Incident | None: ...

    def list(self, offset: int, limit: int) -> tuple[list[Incident], int]: ...

    def update(self, incident: Incident) -> Incident | None: ...

    def delete(self, incident_id: UUID) -> bool: ...


class InMemoryIncidentRepository:
    def __init__(self) -> None:
        self._incidents: dict[UUID, Incident] = {}
        self._lock = RLock()

    def create(self, incident: Incident) -> Incident:
        with self._lock:
            self._incidents[incident.id] = incident.model_copy(deep=True)
            return incident.model_copy(deep=True)

    def get(self, incident_id: UUID) -> Incident | None:
        with self._lock:
            incident = self._incidents.get(incident_id)
            return incident.model_copy(deep=True) if incident else None

    def get_by_id(self, incident_id: UUID) -> Incident | None:
        return self.get(incident_id)

    def list(self, offset: int, limit: int) -> tuple[list[Incident], int]:
        with self._lock:
            incidents = sorted(
                self._incidents.values(),
                key=lambda incident: incident.created_at,
                reverse=True,
            )
            total = len(incidents)
            page = incidents[offset : offset + limit]
            return [incident.model_copy(deep=True) for incident in page], total

    def replace(self, incident: Incident) -> Incident | None:
        with self._lock:
            if incident.id not in self._incidents:
                return None
            self._incidents[incident.id] = incident.model_copy(deep=True)
            return incident.model_copy(deep=True)

    def update(self, incident: Incident) -> Incident | None:
        return self.replace(incident)

    def delete(self, incident_id: UUID) -> bool:
        with self._lock:
            return self._incidents.pop(incident_id, None) is not None


class IncidentRepository:
    def __init__(
        self,
        session_factory: sessionmaker[Session] | None = None,
    ) -> None:
        if session_factory is None:
            from app.database import SessionFactory

            session_factory = SessionFactory
        self._session_factory = session_factory

    def create(self, incident: Incident) -> Incident:
        record = IncidentORM(
            id=incident.id,
            title=incident.title,
            description=incident.description,
            severity=incident.severity,
            status=incident.status,
            created_at=incident.created_at,
            updated_at=incident.updated_at,
        )
        with self._session_factory.begin() as session:
            session.add(record)
            session.flush()
            return self._to_incident(record)

    def get_by_id(self, incident_id: UUID) -> Incident | None:
        with self._session_factory() as session:
            record = session.get(IncidentORM, incident_id)
            return self._to_incident(record) if record is not None else None

    def list(self, offset: int, limit: int) -> tuple[list[Incident], int]:
        with self._session_factory() as session:
            total = session.scalar(select(func.count()).select_from(IncidentORM))
            records = session.scalars(
                select(IncidentORM)
                .order_by(IncidentORM.created_at.desc())
                .offset(offset)
                .limit(limit)
            ).all()
            return [self._to_incident(record) for record in records], total or 0

    def update(self, incident: Incident) -> Incident | None:
        with self._session_factory.begin() as session:
            record = session.get(IncidentORM, incident.id)
            if record is None:
                return None
            record.title = incident.title
            record.description = incident.description
            record.severity = incident.severity
            record.status = incident.status
            record.updated_at = incident.updated_at
            session.flush()
            return self._to_incident(record)

    def delete(self, incident_id: UUID) -> bool:
        with self._session_factory.begin() as session:
            record = session.get(IncidentORM, incident_id)
            if record is None:
                return False
            session.delete(record)
            return True

    @staticmethod
    def _to_incident(record: IncidentORM) -> Incident:
        return Incident(
            id=record.id,
            title=record.title,
            description=record.description,
            severity=record.severity,
            status=record.status,
            created_at=IncidentRepository._as_utc(record.created_at),
            updated_at=IncidentRepository._as_utc(record.updated_at),
        )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
