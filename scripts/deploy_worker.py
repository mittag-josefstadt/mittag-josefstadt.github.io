"""Veröffentlicht die Seite als Cloudflare-Worker (mit Passwortschutz, siehe worker/worker.js).

Die Dateien der Seite werden in den Worker eingebettet; kantine.txt und die Skripte gehören nicht dazu.
Braucht CLOUDFLARE_API_TOKEN (Recht „Workers Scripts: Edit“) und CLOUDFLARE_ACCOUNT_ID.
Die Secrets des Workers (Passwort, Cookie-Schlüssel) bleiben bei jedem Deploy unverändert erhalten.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
NAME = "mittag-josefstadt"
API = "https://api.cloudflare.com/client/v4"

# Modulname im Worker → (Datei, Art des Moduls)
MODULES = {
    "worker.js": ("worker/worker.js", "application/javascript+module"),
    "index.html": ("index.html", "text/plain"),
    "impressum.html": ("impressum.html", "text/plain"),
    "menus.json.txt": ("menus.json", "text/plain"),
    "streets.json.txt": ("streets.json", "text/plain"),
    "blaetter.webp": ("blaetter.webp", "application/octet-stream"),
}

METADATA = {
    "main_module": "worker.js",
    "compatibility_date": "2025-01-01",
    "bindings": [
        # Bremse gegen Ausprobieren: höchstens 5 Anmeldeversuche je IP-Adresse und Minute.
        {"type": "ratelimit", "name": "LOGIN_LIMIT", "namespace_id": "1001", "simple": {"limit": 5, "period": 60}},
    ],
    "keep_bindings": ["secret_text"],
}


def call(method, path, token, **kwargs):
    response = requests.request(method, API + path, headers={"Authorization": f"Bearer {token}"}, timeout=60, **kwargs)
    body = response.json()
    if not body.get("success"):
        raise SystemExit(f"Cloudflare: {method} {path} fehlgeschlagen: {body.get('errors')}")
    return body["result"]


def main():
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    if not token or not account:
        print("::warning::CLOUDFLARE_API_TOKEN oder CLOUDFLARE_ACCOUNT_ID fehlt – die Seite wurde nicht aktualisiert.")
        return 0
    files = {"metadata": (None, json.dumps(METADATA), "application/json")}
    for module, (source, kind) in MODULES.items():
        files[module] = (module, (ROOT / source).read_bytes(), kind)
    base = f"/accounts/{account}/workers/scripts/{NAME}"
    call("PUT", base, token, files=files)
    call("POST", base + "/subdomain", token, json={"enabled": True, "previews_enabled": False})
    print(f"Worker {NAME} veröffentlicht.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
