from __future__ import annotations

from collections import defaultdict
from typing import Any

from .graph import GraphClient
from .models import ApplicationRecord


def build_inventory(client: GraphClient) -> list[ApplicationRecord]:
    applications = client.applications()
    service_principals = client.service_principals()
    by_app: dict[str, dict[str, Any]] = {str(item.get("appId")): item for item in applications if item.get("appId")}
    by_service: dict[str, dict[str, Any]] = {
        str(item.get("appId")): item for item in service_principals if item.get("appId")
    }
    app_ids = sorted(set(by_app) | set(by_service))
    results: list[ApplicationRecord] = []
    for app_id in app_ids:
        application = by_app.get(app_id)
        service = by_service.get(app_id)
        owners: list[str] = []
        if application and application.get("id"):
            owners.extend(client.owners("applications", str(application["id"])))
        if service and service.get("id"):
            owners.extend(client.owners("servicePrincipals", str(service["id"])))
        results.append(ApplicationRecord.from_graph_objects(application, service, owners))
    return results

