from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import httpx
import msal

GRAPH_ROOT = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPE = "https://graph.microsoft.com/Application.Read.All"


class GraphAPIError(RuntimeError):
    """A safe-to-display Microsoft Graph request error."""


def acquire_device_token(tenant_id: str, client_id: str) -> str:
    authority = f"https://login.microsoftonline.com/{tenant_id}"
    app = msal.PublicClientApplication(client_id=client_id, authority=authority)
    flow = app.initiate_device_flow(scopes=[GRAPH_SCOPE])
    if "user_code" not in flow:
        raise GraphAPIError(str(flow.get("error_description") or "Could not start device sign-in."))
    print(flow["message"])
    result = app.acquire_token_by_device_flow(flow)
    token = result.get("access_token")
    if not token:
        reason = result.get("error_description") or result.get("error") or "Sign-in was not completed."
        raise GraphAPIError(str(reason))
    return str(token)


class GraphClient:
    def __init__(self, access_token: str, timeout: float = 30.0) -> None:
        self._client = httpx.Client(
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
            timeout=timeout,
        )

    def close(self) -> None:
        self._client.close()

    def _get(self, url: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        for attempt in range(5):
            try:
                response = self._client.get(url, params=params)
            except httpx.HTTPError as error:
                raise GraphAPIError(f"Microsoft Graph request failed: {error}") from error
            if response.status_code in (429, 502, 503, 504) and attempt < 4:
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = min(float(retry_after), 60) if retry_after else min(2**attempt, 30)
                except ValueError:
                    delay = min(2**attempt, 30)
                time.sleep(delay)
                continue
            if response.is_error:
                try:
                    detail = response.json().get("error", {}).get("message", response.reason_phrase)
                except ValueError:
                    detail = response.reason_phrase
                raise GraphAPIError(f"Microsoft Graph returned HTTP {response.status_code}: {detail}")
            return response.json()
        raise GraphAPIError("Microsoft Graph retry limit reached.")

    def _pages(self, path: str, select: str) -> Iterator[dict[str, Any]]:
        url = f"{GRAPH_ROOT}/{path}"
        params: dict[str, str] | None = {"$select": select, "$top": "100"}
        while url:
            page = self._get(url, params=params)
            params = None
            yield from page.get("value", [])
            url = str(page.get("@odata.nextLink") or "")

    def applications(self) -> list[dict[str, Any]]:
        fields = "id,appId,displayName,createdDateTime,signInAudience,passwordCredentials,keyCredentials"
        return list(self._pages("applications", fields))

    def service_principals(self) -> list[dict[str, Any]]:
        fields = "id,appId,displayName,createdDateTime,accountEnabled,passwordCredentials,keyCredentials"
        return list(self._pages("servicePrincipals", fields))

    def owners(self, collection: str, object_id: str | None) -> list[str]:
        if not object_id:
            return []
        path = f"{collection}/{quote(object_id, safe='')}/owners"
        fields = "id,displayName,userPrincipalName"
        return [
            str(owner.get("displayName") or owner.get("userPrincipalName") or owner.get("id"))
            for owner in self._pages(path, fields)
        ]


