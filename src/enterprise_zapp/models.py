from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


@dataclass(frozen=True)
class Credential:
    kind: str
    end_date: datetime | None
    display_name: str = ""


@dataclass
class ApplicationRecord:
    app_id: str
    display_name: str
    registration_object_id: str | None = None
    enterprise_object_id: str | None = None
    created_at: datetime | None = None
    sign_in_audience: str = "Unknown"
    enabled: bool | None = None
    owners: list[str] = field(default_factory=list)
    credentials: list[Credential] = field(default_factory=list)
    sources: set[str] = field(default_factory=set)

    @classmethod
    def from_graph_objects(
        cls,
        application: dict[str, Any] | None,
        service_principal: dict[str, Any] | None,
        owners: list[str],
    ) -> ApplicationRecord:
        app = application or {}
        service = service_principal or {}
        app_id = str(app.get("appId") or service.get("appId") or "unknown")
        credentials: list[Credential] = []
        for source, kind in ((app, "application"), (service, "enterprise application")):
            for key, label in (("passwordCredentials", "client secret"), ("keyCredentials", "certificate")):
                for credential in source.get(key) or []:
                    credentials.append(
                        Credential(
                            kind=label,
                            end_date=parse_datetime(credential.get("endDateTime")),
                            display_name=str(credential.get("displayName") or ""),
                        )
                    )

        created = parse_datetime(app.get("createdDateTime")) or parse_datetime(
            service.get("createdDateTime")
        )
        sources = set()
        if application:
            sources.add("App registration")
        if service_principal:
            sources.add("Enterprise application")
        return cls(
            app_id=app_id,
            display_name=str(app.get("displayName") or service.get("displayName") or "Unnamed app"),
            registration_object_id=app.get("id"),
            enterprise_object_id=service.get("id"),
            created_at=created,
            sign_in_audience=str(app.get("signInAudience") or "Unknown"),
            enabled=service.get("accountEnabled"),
            owners=sorted(set(owners)),
            credentials=credentials,
            sources=sources,
        )


@dataclass(frozen=True)
class RiskFinding:
    code: str
    title: str
    points: int
    detail: str


@dataclass(frozen=True)
class RiskAssessment:
    app: ApplicationRecord
    score: int
    severity: str
    findings: list[RiskFinding]

