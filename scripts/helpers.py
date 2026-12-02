"""Kleine Hilfsfunktionen für den Import: Abruf, Text aus HTML und PDF, Datum, Gerichte."""
from __future__ import annotations

import re
from datetime import date, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Vienna")
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


class NotThisWeek(Exception):
    """Die Quelle ist erreichbar, zeigt aber (noch) nicht die gesuchte Woche."""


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


def http_get(url, max_bytes=12_000_000):
    import requests
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=40)
    response.raise_for_status()
    if len(response.content) > max_bytes:
        raise ValueError("Quelle zu groß")
    return response.content
