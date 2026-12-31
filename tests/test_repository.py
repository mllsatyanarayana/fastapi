from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models import Incident, IncidentStatus, Severity
from app.orm_models import Base
from app.repository import IncidentRepository


@pytest.fixture
def repository() -> Iterator[IncidentRepository]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(
        bind=engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )
    yield IncidentRepository(session_factory)
    engine.dispose()


def make_incident(
    *,
    created_at: datetime | None = None,
    title: str = "Database unavailable",
) -> Incident:
    now = created_at or datetime.now(timezone.utc)
    return Incident(
        id=uuid4(),
        title=title,
        description="Requests are failing.",
        severity=Severity.P1,
        status=IncidentStatus.OPEN,
        created_at=now,
        updated_at=now,
    )


def test_create_and_get_by_id(repository: IncidentRepository) -> None:
    incident = make_incident()

    created = repository.create(incident)
    retrieved = repository.get_by_id(incident.id)

    assert created == incident
    assert retrieved == incident


def test_list_orders_by_created_at_and_paginates(
    repository: IncidentRepository,
) -> None:
    oldest = make_incident(created_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
    newest = make_incident(created_at=datetime(2026, 1, 3, tzinfo=timezone.utc))
    middle = make_incident(created_at=datetime(2026, 1, 2, tzinfo=timezone.utc))
    for incident in (oldest, newest, middle):
        repository.create(incident)

    page, total = repository.list(offset=1, limit=1)

    assert total == 3
    assert [incident.id for incident in page] == [middle.id]


def test_update_preserves_identity_and_creation_time(
    repository: IncidentRepository,
) -> None:
    original = make_incident()
    repository.create(original)
    updated_at = original.updated_at + timedelta(minutes=5)
    replacement = original.model_copy(
        update={
            "created_at": original.created_at + timedelta(days=1),
            "title": "Database recovered",
            "severity": Severity.P2,
            "status": IncidentStatus.RESOLVED,
            "updated_at": updated_at,
        }
    )

    updated = repository.update(replacement)

    assert updated is not None
    assert updated.id == original.id
    assert updated.created_at == original.created_at
    assert updated.updated_at == updated_at
    assert updated.title == "Database recovered"
    assert updated.severity is Severity.P2
    assert updated.status is IncidentStatus.RESOLVED
    assert repository.update(make_incident()) is None


def test_delete_returns_false_for_missing_and_removes_existing(
    repository: IncidentRepository,
) -> None:
    incident = make_incident()

    assert repository.delete(incident.id) is False
    repository.create(incident)

    assert repository.delete(incident.id) is True
    assert repository.get_by_id(incident.id) is None
