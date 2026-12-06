"""Kleine Hilfsfunktionen für den Import: Abruf, Text aus HTML und PDF, Datum, Gerichte."""
from __future__ import annotations

import re
from datetime import date, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Vienna")
BOT_NAME = "mittag-josefstadt-bot"
CONTACT = "https://mittag-josefstadt.marco-752.workers.dev"
USER_AGENT = f"{BOT_NAME}/1.0 (+{CONTACT})"


class NotThisWeek(Exception):
    """Die Quelle ist erreichbar, zeigt aber (noch) nicht die gesuchte Woche."""


class NotAllowed(Exception):
    """Die robots.txt der Webseite verbietet den automatischen Abruf – dann wird nichts abgerufen."""


def target_week(now):
    """Montag der angezeigten Woche – am Wochenende schon die kommende."""
    today = now.astimezone(TZ).date()
    if today.weekday() >= 5:
        return today + timedelta(days=7 - today.weekday())
    return today - timedelta(days=today.weekday())


def week_dates(monday):
    return [monday + timedelta(days=offset) for offset in range(5)]


def clean(text):
    text = re.sub(r"[​‌‍⁠﻿]", "", str(text or ""))
    return re.sub(r"\s+", " ", text.replace("\xa0", " ").replace(" ", " ")).strip(" \t\n·")


def lines_of(text):
    return [line for line in (clean(raw) for raw in str(text).splitlines()) if line]


def html_text(raw):
    """Sichtbarer Text einer Seite, ein Blockelement je Zeile."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, "html.parser")
    for element in soup(["script", "style", "noscript", "svg", "template"]):
        element.decompose()
    return "\n".join(lines_of(soup.get_text("\n")))


def pdf_text(raw):
    import pymupdf
    with pymupdf.open(stream=raw, filetype="pdf") as document:
        return "\n".join(page.get_text() for page in document)


def near_date(day, month, monday):
    """Tag und Monat ohne Jahr → das Datum, das der gesuchten Woche am nächsten liegt (Jahreswechsel)."""
    options = []
    for year in (monday.year - 1, monday.year, monday.year + 1):
        try:
            options.append(date(year, month, day))
        except ValueError:
            pass
    return min(options, key=lambda value: abs((value - monday).days)) if options else None


def dish(name, price=None, **extra):
    return {"name": clean(name), "price": price, **{key: value for key, value in extra.items() if value}}


_ROBOTS = {}


def robots_allows(url, fetch=None):
    """Prüft die robots.txt der Webseite (je Lauf einmal je Adresse) vor jedem Abruf.

    Fehlt die Datei (4xx), ist der Abruf erlaubt; ist sie nicht erreichbar (5xx, Netzfehler), wird nichts abgerufen
    (Fehler, der letzte Stand der Woche bleibt)."""
    from urllib.parse import urlsplit
    from urllib.robotparser import RobotFileParser
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    if origin not in _ROBOTS:
        status, text = (fetch or _fetch_robots)(origin + "/robots.txt")
        parser = RobotFileParser()
        if 400 <= status < 500:
            parser.parse([])
        elif status >= 500:
            raise ConnectionError(f"robots.txt nicht erreichbar (HTTP {status})")
        else:
            parser.parse(text.splitlines())
        _ROBOTS[origin] = parser
    return _ROBOTS[origin].can_fetch(BOT_NAME, url)


def _fetch_robots(url):
    import requests
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
    return response.status_code, response.text if response.ok else ""


def http_get(url, max_bytes=12_000_000):
    import requests
    if not robots_allows(url):
        raise NotAllowed("Abruf laut robots.txt der Webseite nicht erlaubt")
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=40)
    response.raise_for_status()
    if len(response.content) > max_bytes:
        raise ValueError("Quelle zu groß")
    return response.content
