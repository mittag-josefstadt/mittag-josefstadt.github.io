# ÖHV Mittagsmenüs

Die Mittagsangebote der ÖHV Kantine und der Lokale im Umkreis von rund fünf Gehminuten – auf einer Seite,
nach Wochentagen. Ein Weihnachtsgeschenk der Abteilung Strategie & Innovation (STI).

Seite (derzeit abgeschaltet): https://mittag-josefstadt.marco-752.workers.dev

**Stand 26.12.2026: deaktiviert.** Die Adresse beim Worker ist abgeschaltet, die alte GitHub-Pages-Adresse zeigt nur
einen Hinweis, der Workflow „Mittagsmenüs aktualisieren“ ist ausgeschaltet. Nichts wurde gelöscht.
Wieder einschalten: Workflow aktivieren, bei Cloudflare die workers.dev-Adresse des Workers `mittag-josefstadt`
aktivieren, `index.html` und `404.html` aus der Git-Historie zurückholen.

## So funktioniert es

- `app.html` – die Seite. Sie lädt bei jedem Aufruf `menus.json`.
- `index.html`, `404.html`, `_config.yml` – die alte Adresse (GitHub Pages) leitet nur noch auf die neue weiter
  und veröffentlicht keine Menüdateien mehr.
- `scripts/mittag.py` – liest die Karten von den Webseiten der Lokale und schreibt `menus.json`.
  Läuft automatisch über GitHub Actions (`.github/workflows/mittag.yml`), an Werktagen dreimal am Vormittag.
  Abruf mit offener Kennung `mittag-josefstadt-bot/1.0`; verbietet die robots.txt einer Webseite den Abruf, wird das
  Lokal als „nicht abrufbar“ gezeigt.
- `worker/worker.js` und `scripts/deploy_worker.py` – die Seite läuft als Cloudflare-Worker mit Passwortschutz.
  Ohne Anmeldung wird keine Datei ausgeliefert; nach der Anmeldung gilt ein Anmelde-Cookie 90 Tage. Der Workflow
  veröffentlicht nach jeder Änderung von `menus.json` neu. Dafür braucht das Repository die Secrets
  `CLOUDFLARE_API_TOKEN` (Recht „Workers Scripts: Edit“) und `CLOUDFLARE_ACCOUNT_ID`. Passwort und Cookie-Schlüssel
  liegen nur als Secrets beim Worker (`PASSWORD`, `COOKIE_KEY`), nie im Repository.
- `kantine.txt` – Speiseplan der Kantine (Text aus dem internen Bestellsystem). Neue Wochen einfach unten anfügen.
- `scripts/meldungen.py` – meldet Lokale, deren Karte nicht mehr gelesen werden kann, als Issue.

Grundsatz: Es wird nichts erfunden. Gerichte und Preise stehen nur so auf der Seite, wie sie auf der Karte des
Lokals stehen; datierte Karten gelten nur für ihre Woche.

## Lokal prüfen

```bash
pip install -r requirements.txt
cd scripts && python -m unittest discover -p 'test_*.py'
```
