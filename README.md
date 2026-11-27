# Enterprise-Zapp

Read-only inventory and risk triage for Microsoft Entra ID app registrations and enterprise applications. Enterprise-Zapp is designed to help an identity or security team find applications with ownership and credential-lifecycle signals that deserve review.

## What it does

- Reads app registrations and service principals through Microsoft Graph.
- Correlates registrations and enterprise applications by application ID.
- Checks visible owners, sign-in audience, and credential expiry dates.
- Produces a prioritized 0–100 triage score with the reasons shown for every score.
- Exports a self-contained HTML report and a spreadsheet-friendly CSV; PDF is optional.
- Uses delegated device-code authentication and makes only `GET` requests.

The score is a transparent prioritization heuristic, not a finding of exploitability or a substitute for reviewing granted permissions, sign-in activity, or business ownership.

## Quick start

Requires Python 3.11+ and an Entra tenant. Register a public-client application in your own tenant and grant the delegated Microsoft Graph permission `Application.Read.All` with the tenant's required consent. Enable public client flows for device-code sign-in. Enterprise-Zapp never asks for or stores a client secret.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e .
enterprise-zapp --tenant-id YOUR_TENANT_ID --client-id YOUR_PUBLIC_CLIENT_ID --output-dir reports
```

For optional PDF output:

```bash
python -m pip install -e ".[pdf]"
enterprise-zapp --tenant-id YOUR_TENANT_ID --client-id YOUR_PUBLIC_CLIENT_ID --pdf
```

The device-code flow prints a Microsoft sign-in URL and one-time code. Sign in with an account authorized to read the tenant directory. The access token remains in process memory for the run; MSAL token caching is not enabled.

## Risk model

The current model adds capped weights for an application with no visible owner, a broad sign-in audience, a service principal without a matching registration, and credentials that are expired or nearing expiry. Scores are capped at 100 and mapped to Critical / High / Medium / Low. Every contributing signal is included in the report. Weighting is intentionally visible in `src/enterprise_zapp/risk.py` so teams can review and tune it before operational use.

## Data handling and safety

- Read-only by design: the Graph client sends `GET` requests only.
- No passwords, client secrets, refresh tokens, or tenant data are written to disk by the scanner.
- Reports are generated locally. Protect them as directory data; they include tenant app names and IDs.
- Owner information can be limited by Graph's directory-object visibility rules. An empty owner list means no owner was returned to this run, not necessarily that no owner exists.
- Start with a test tenant and review the permission consent screen before scanning production.

## Graph permissions and endpoints

The scanner uses Microsoft Graph v1.0 list endpoints for applications and service principals and their owner relationships. `Application.Read.All` is the least-privileged delegated permission documented for these reads; Microsoft Entra role requirements still apply.

- [List applications](https://learn.microsoft.com/graph/api/application-list?view=graph-rest-1.0)
- [List service principals](https://learn.microsoft.com/graph/api/serviceprincipal-list?view=graph-rest-1.0)
- [List application owners](https://learn.microsoft.com/graph/api/application-list-owners?view=graph-rest-1.0)
- [List service principal owners](https://learn.microsoft.com/graph/api/serviceprincipal-list-owners?view=graph-rest-1.0)

## License

Copyright (c) 2026 SecurityGameStrong. All rights reserved. Public visibility does not grant permission to reuse, modify, or redistribute this code.

