from __future__ import annotations

from datetime import datetime, timezone

from .models import ApplicationRecord, RiskAssessment, RiskFinding


def classify(score: int) -> str:
    if score >= 80:
        return "Critical"
    if score >= 60:
        return "High"
    if score >= 35:
        return "Medium"
    return "Low"


def assess(app: ApplicationRecord, now: datetime | None = None) -> RiskAssessment:
    current = now or datetime.now(timezone.utc)
    findings: list[RiskFinding] = []
    if not app.owners:
        findings.append(
            RiskFinding(
                "NO_OWNER",
                "No visible owner",
                25,
                "No owner object was returned for this registration or enterprise application.",
            )
        )
    if app.sign_in_audience in {"AzureADMultipleOrgs", "AzureADandPersonalMicrosoftAccount"}:
        findings.append(
            RiskFinding(
                "MULTI_TENANT",
                "Broader sign-in audience",
                12,
                f"The app accepts a broader audience ({app.sign_in_audience}). Confirm this is required.",
            )
        )
    if app.registration_object_id is None and app.enterprise_object_id:
        findings.append(
            RiskFinding(
                "NO_REGISTRATION",
                "Enterprise app has no visible registration",
                15,
                "The service principal has no matching app registration in this tenant's inventory.",
            )
        )

    credential_findings: list[RiskFinding] = []
    for index, credential in enumerate(app.credentials, start=1):
        if credential.end_date is None:
            credential_findings.append(
                RiskFinding(
                    f"CREDENTIAL_DATE_UNKNOWN_{index}",
                    "Credential expiry is unavailable",
                    10,
                    f"A {credential.kind} does not expose a parseable end date.",
                )
            )
            continue
        days_left = (credential.end_date - current).total_seconds() / 86_400
        if days_left < 0:
            credential_findings.append(
                RiskFinding(
                    f"EXPIRED_CREDENTIAL_{index}",
                    "Credential is expired",
                    30,
                    f"A {credential.kind} expired on {credential.end_date.date().isoformat()}.",
                )
            )
        elif days_left <= 30:
            credential_findings.append(
                RiskFinding(
                    f"EXPIRING_CREDENTIAL_{index}",
                    "Credential expires within 30 days",
                    20,
                    f"A {credential.kind} expires on {credential.end_date.date().isoformat()}.",
                )
            )
        elif days_left <= 90:
            credential_findings.append(
                RiskFinding(
                    f"EXPIRING_CREDENTIAL_{index}",
                    "Credential expires within 90 days",
                    10,
                    f"A {credential.kind} expires on {credential.end_date.date().isoformat()}.",
                )
            )
    findings.extend(credential_findings[:3])
    score = min(100, sum(finding.points for finding in findings))
    return RiskAssessment(app=app, score=score, severity=classify(score), findings=findings)


def assess_all(apps: list[ApplicationRecord]) -> list[RiskAssessment]:
    return sorted((assess(app) for app in apps), key=lambda item: (-item.score, item.app.display_name.casefold()))

