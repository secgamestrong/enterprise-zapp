from __future__ import annotations

import csv
import html
from pathlib import Path

from .models import RiskAssessment


def _csv_safe(value: str) -> str:
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def write_csv(assessments: list[RiskAssessment], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["display_name", "application_id", "app_registration_id", "enterprise_application_id", "owners", "enabled", "audience", "risk_score", "severity", "findings"]
        )
        for item in assessments:
            app = item.app
            writer.writerow(
                [
                    _csv_safe(app.display_name),
                    app.app_id,
                    app.registration_object_id or "",
                    app.enterprise_object_id or "",
                    _csv_safe("; ".join(app.owners)),
                    "unknown" if app.enabled is None else str(app.enabled).lower(),
                    app.sign_in_audience,
                    item.score,
                    item.severity,
                    _csv_safe("; ".join(finding.title for finding in item.findings)),
                ]
            )


def write_html(assessments: list[RiskAssessment], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    counts = {name: sum(item.severity == name for item in assessments) for name in ("Critical", "High", "Medium", "Low")}
    rows = []
    for item in assessments:
        findings = "<br>".join(html.escape(finding.title) for finding in item.findings) or "No risk signals from enabled checks"
        owners = ", ".join(item.app.owners) or "Unassigned"
        rows.append(
            "<tr>"
            f"<td><strong>{html.escape(item.app.display_name)}</strong><small>{html.escape(item.app.app_id)}</small></td>"
            f"<td><span class='severity {item.severity.lower()}'>{item.severity}</span><b>{item.score}</b></td>"
            f"<td>{html.escape(owners)}</td>"
            f"<td>{html.escape(item.app.sign_in_audience)}</td>"
            f"<td>{findings}</td></tr>"
        )
    summary = "".join(
        f"<div class='tile'><span>{name}</span><strong>{count}</strong></div>" for name, count in counts.items()
    )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';">
<title>Enterprise-Zapp risk summary</title><style>
:root{{color-scheme:dark;--bg:#090e10;--surface:#111a1d;--line:#28383c;--text:#e2e8f0;--muted:#9aaeb3;--teal:#2dd4bf}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}}
main{{max-width:1200px;margin:auto;padding:40px 24px}}h1{{font-size:clamp(28px,5vw,42px);margin:0}}p,small{{color:var(--muted)}}header{{display:flex;justify-content:space-between;gap:20px;align-items:start;border-bottom:1px solid var(--line);padding-bottom:24px}}
.wordmark{{color:var(--teal);font:600 12px ui-monospace,monospace;letter-spacing:.12em;text-transform:uppercase}}
.tiles{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:24px 0}}.tile{{border:1px solid var(--line);background:var(--surface);padding:16px;border-radius:10px;display:flex;justify-content:space-between;gap:8px}}.tile span{{color:var(--muted)}}.tile strong{{font-size:22px}}
.table-wrap{{overflow:auto;border:1px solid var(--line);border-radius:10px}}table{{width:100%;border-collapse:collapse;min-width:780px}}th,td{{text-align:left;vertical-align:top;padding:13px 14px;border-bottom:1px solid var(--line)}}th{{font:11px ui-monospace,monospace;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}}td small{{display:block;font:11px ui-monospace,monospace;overflow-wrap:anywhere}}.severity{{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;margin-right:8px;background:#26343a}}.severity.critical,.severity.high{{color:#fda4af;background:#4b2028}}.severity.medium{{color:#fcd34d;background:#403819}}.severity.low{{color:var(--teal);background:#103833}}td b{{font:600 13px ui-monospace,monospace}}
footer{{margin-top:20px;color:var(--muted);font-size:12px}}@media(max-width:600px){{main{{padding:24px 14px}}.tiles{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
</style></head><body><main><header><div><span class="wordmark">Enterprise-Zapp / Inventory review</span><h1>Application risk summary</h1><p>Read-only inventory · scores are prioritization signals, not exploitability findings.</p></div><p>{len(assessments)} applications assessed</p></header>
<section class="tiles" aria-label="Risk summary">{summary}</section><div class="table-wrap"><table><thead><tr><th>Application</th><th>Risk</th><th>Owners</th><th>Audience</th><th>Signals</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<footer>Generated locally by Enterprise-Zapp. No data was uploaded by the report generator. Confirm each signal with the application owner before changing tenant configuration.</footer></main></body></html>"""
    path.write_text(document, encoding="utf-8")


def write_pdf(assessments: list[RiskAssessment], path: Path) -> None:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as error:
        raise RuntimeError("PDF export requires the optional extra: pip install enterprise-zapp[pdf]") from error

    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    rows = [["Application", "Score", "Level", "Owner", "Top signals"]]
    for item in assessments:
        findings = ", ".join(f.title for f in item.findings[:2]) or "No configured signals"
        rows.append(
            [
                Paragraph(html.escape(item.app.display_name), styles["BodyText"]),
                str(item.score),
                item.severity,
                Paragraph(html.escape(", ".join(item.app.owners) or "Unassigned"), styles["BodyText"]),
                Paragraph(html.escape(findings), styles["BodyText"]),
            ]
        )
    table = Table(rows, repeatRows=1, colWidths=[150, 50, 65, 140, 280])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102a2c")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2dd4bf")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    document = SimpleDocTemplate(
        str(path),
        pagesize=landscape(letter),
        title="Enterprise-Zapp risk summary",
        leftMargin=36,
        rightMargin=36,
    )
    document.build([Paragraph("Enterprise-Zapp · Application Risk Summary", styles["Title"]), Spacer(1, 14), table])

