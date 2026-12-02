# ÖHV Mittagsmenüs

Die Mittagsangebote der ÖHV Kantine und der Lokale im Umkreis von rund fünf Gehminuten – auf einer Seite,
nach Wochentagen. Ein Weihnachtsgeschenk der Abteilung Strategie & Innovation (STI).

Seite: https://mittag-josefstadt.github.io

## So funktioniert es

- `index.html` – die Seite. Sie lädt bei jedem Aufruf `menus.json`.
- `scripts/mittag.py` – liest die Karten von den Webseiten der Lokale und schreibt `menus.json`.
  Läuft automatisch über GitHub Actions (`.github/workflows/mittag.yml`), an Werktagen mehrmals täglich.
- `kantine.txt` – Speiseplan der Kantine (Text aus dem internen Bestellsystem). Neue Wochen einfach unten anfügen.
- `scripts/meldungen.py` – meldet Lokale, deren Karte nicht mehr gelesen werden kann, als Issue.

Grundsatz: Es wird nichts erfunden. Gerichte und Preise stehen nur so auf der Seite, wie sie auf der Karte des
Lokals stehen; datierte Karten gelten nur für ihre Woche.

## Lokal prüfen

```bash
pip install -r requirements.txt
cd scripts && python -m unittest discover -p 'test_*.py'
```
