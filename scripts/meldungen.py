#!/usr/bin/env python3
"""Import-Störungen als GitHub-Issues melden und nach der Behebung wieder schließen.

Läuft nach jedem Import (Workflow mittag.yml). Für jede anhaltende Störung gibt es genau ein offenes Issue mit dem
Etikett "import-stoerung"; GitHub benachrichtigt die Betreuer per E-Mail. Ist die Störung weg, wird es geschlossen.

Gemeldet wird:
- Leser scheitert an einer Karte ("error", kein reiner Netzfehler).
- Ab Dienstag 8 Uhr: ein Lokal ganz ohne Gerichte für die Woche ("Noch nicht veröffentlicht" ist montags normal).
- Westpol (Karte ohne Datum): Die Karte ist über einen Wochenwechsel unverändert geblieben; die Seite zeigt dann
  keine Gerichte, obwohl Daten vorliegen.
Die Kantine nicht: Ihr Plan wird von Hand eingefügt.

Aufruf: python scripts/meldungen.py [--dry-run]
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "menus.json"
LABEL = "import-stoerung"
NETWORK = ("OSError", "ConnectionError", "Timeout", "HTTPError", "ReadTimeout", "ConnectTimeout", "SSLError",
           "ChunkedEncodingError", "TooManyRedirects")
SILENT = ("Für diese Woche steht noch keine Karte auf der Seite. Entweder hat das Lokal noch nichts "
          "veröffentlicht, oder die Karte wird nicht erkannt.")


def missing_since_week_start(days, now):
    if now.weekday() > 4 or now.weekday() == 0 or (now.weekday() == 1 and now.hour < 8):
        return False
    return bool(days) and not any(days.values())


def problems(data, now=None):
    found = {}
    this_week = now is not None and data.get("weekStart") == (now.date() - timedelta(days=now.weekday())).isoformat()
    for row in data.get("restaurants", []):
        if row.get("id") == "kantine":
            continue
        record = row.get("import") or {}
        state, message = record.get("state"), str(record.get("message") or "")
        if state == "error" and not message.startswith(NETWORK):
            detail = "Das Lokal wird ohne Karte angezeigt." if not any(row.get("days", {}).values()) else \
                     "Der zuletzt gelesene Stand dieser Woche bleibt sichtbar."
        elif row.get("menuHintState") == "stale" and this_week and now.weekday() >= 1:
            detail, message = "Die Karte ohne Datum ist seit über einer Woche unverändert; die Seite zeigt keine Gerichte.", \
                              row.get("menuHint") or "Karte veraltet"
        elif this_week and missing_since_week_start(row.get("days") or {}, now):
            detail, message = SILENT, message or "keine Karte gelesen"
        else:
            continue
        found[row["id"]] = {"name": row.get("name") or row["id"], "url": row.get("url") or "",
                            "message": message or "ohne Angabe", "detail": detail}
    return found


def marker(key):
    return f"<!-- import-stoerung:{key} -->"


def issue_body(key, problem):
    return "\n".join([
        marker(key),
        f"Die Karte von **{problem['name']}** lässt sich gerade nicht richtig lesen.",
        "",
        f"- Meldung: `{problem['message'][:300]}`",
        f"- Stand: {problem['detail']}",
        f"- Quelle: {problem['url']}" if problem["url"] else "- Quelle: siehe scripts/mittag.py",
        "",
        "Dieses Issue schließt sich von selbst, sobald die Karte wieder gelesen wird.",
    ])


def api(method, path, fields=None):
    command = ["gh", "api", "-X", method, f"repos/{{owner}}/{{repo}}/{path}"]
    for key, value in (fields or {}).items():
        command += ["-f", f"{key}={value}"]
    done = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    return json.loads(done) if done.strip() else None


def sync(found, run=api, dry_run=False):
    listed = run("GET", f"issues?labels={LABEL}&state=open&per_page=100") or []
    open_keys = {}
    for issue in listed:
        body = issue.get("body") or ""
        start = body.find("<!-- import-stoerung:")
        if start >= 0 and "pull_request" not in issue:
            open_keys[body[start + 21:body.find(" -->", start)]] = issue["number"]
    created, closed = [], []
    for key, problem in found.items():
        if key in open_keys:
            continue
        created.append(key)
        if not dry_run:
            run("POST", "issues", {"title": f"Import-Störung: {problem['name']}", "body": issue_body(key, problem), "labels[]": LABEL})
    for key, number in open_keys.items():
        if key not in found:
            closed.append(key)
            if not dry_run:
                run("POST", f"issues/{number}/comments", {"body": "Die Karte wird wieder gelesen – Störung behoben."})
                run("PATCH", f"issues/{number}", {"state": "closed"})
    return created, closed


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    now = datetime.now(ZoneInfo("Europe/Vienna"))
    found = problems(json.loads(DATA.read_text(encoding="utf-8")), now)
    print("Störungen:", ", ".join(f"{k} ({v['message'][:80]})" for k, v in found.items()) or "keine")
    if not args.dry_run and found:
        try:
            api("POST", "labels", {"name": LABEL, "color": "D93F0B", "description": "Karte eines Lokals wird nicht gelesen"})
        except subprocess.CalledProcessError:
            pass
    created, closed = sync(found, dry_run=args.dry_run)
    print("Neu gemeldet:", ", ".join(created) or "nichts", "| Geschlossen:", ", ".join(closed) or "nichts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
