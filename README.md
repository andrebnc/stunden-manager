# Stunden-Manager

Ein selbst gehosteter Arbeitszeit-, Urlaubs- und Abwesenheitsmanager mit Schwerpunkt auf dem deutschen Baugewerbe und Nordrhein-Westfalen.

**English:** Self-hosted German working-time and leave tracker, designed around the construction industry, with overtime tracking, calendar views, payroll estimates, exports, backups and optional Telegram notifications.

## Funktionen

- Arbeitszeiterfassung am Smartphone oder Rechner, Kalender und Jahresübersichten
- Urlaubsplanung einschließlich NRW-Feiertagen, Ferien und SOKA-BAU-Urlaubsprognosen
- Arbeitsunfähigkeitszeiträume und Entgeltfortzahlung
- Überstunden, Zuschläge sowie PDF- und Excel-Export
- voraussichtliche Lohn- und Abschlagsübersichten
- optional Telegram-Benachrichtigungen, lokale Sicherungen und Systemüberwachung

## Installation

**[➡ Zur einfachen Installationsanleitung – Schritt für Schritt](docs/INSTALLATION-EINFACH.md)**

Keine Programmierkenntnisse, kein Git und keine manuelle Python-Einrichtung erforderlich. Die Anleitung erklärt, was du brauchst, wie du die Software herunterlädst, welche Fragen bei der Einrichtung gestellt werden und wie du dich erstmals anmeldest.

Der Stunden-Manager wird einmalig auf einem eigenen Debian-Rechner (z. B. einem kleinen Heimserver) installiert. Anschließend nutzt du ihn im Webbrowser. Ein direkter Download als Windows- oder Smartphone-App ist nicht vorgesehen; für den Zugriff vom Handy wird ein sicherer HTTPS-Zugang benötigt.

Für erfahrene Anwender: [Technische Installationsanleitung](docs/INSTALLATION-DE.md).

Vorhandene Installationen werden vom Erstinstallationsskript nicht überschrieben.

**Wichtig nach der ersten Anmeldung:** Die Vorgaben zu Arbeitszeiten, Urlaub und Lohn sind konfigurierbare Beispiel- bzw. Branchenwerte. Neue Nutzer haben keinen vorausgefüllten Resturlaub, keine private Pensionskassenrate und keinen Abschlag. Den eigenen Stundenlohn, Urlaub, Arbeitszeitregeln und steuerlichen Angaben bitte vor der Nutzung einstellen und prüfen.

## Entwicklung und Tests

Auf einem Linux-System mit Python 3.13:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
python tests/run_all.py
```

Die Regressionstests verwenden temporäre, künstliche Testdatenbanken. Eine produktive Installation wird nicht benötigt. GitHub Actions führt die Tests bei Änderungen aus. Weitere Informationen: [Mitwirken](CONTRIBUTING.md) und [Prüfstatus](docs/TESTSTATUS.md).

## Sicherheit und Datenschutz

[Hinweise zur Proxy-Konfiguration](SECURITY-KONFIGURATION.md) · [Sicherheitsmeldungen](SECURITY.md)

Nicht in dieses Repository gehören Datenbanken, Sicherungen, Schlüssel, Zugangsdaten, personenbezogene Arbeitszeit-, Gesundheits- und Abrechnungsdaten. Bei Fehlerberichten ausschließlich synthetische Beispiele verwenden.

## Hinweis zu Berechnungen

Die Anwendung dient der persönlichen Dokumentation und Plausibilisierung. Sie ersetzt keine offizielle Lohnabrechnung oder Rechts-, Steuer- oder Tarifberatung. Für das Jahr 2027 ist die Nettolohnprognose vorläufig. Gesetzliche und tarifliche Werte sind anhand offizieller Quellen zu prüfen. Für andere Branchen oder Regionen können Regeln und Feiertage abweichen.

## Lizenz

Der eigene Quellcode und die eigene Dokumentation stehen unter der **GNU Affero General Public License, Version 3 (AGPL-3.0-only)**. Siehe [LICENSE](LICENSE). Copyright © 2026 Stunden-Manager-Mitwirkende.

Bei geänderten Versionen, die über ein Netzwerk genutzt werden, sind die Bedingungen der AGPL einschließlich des Angebots des entsprechenden Quellcodes zu beachten. Passe bei einer eigenen veränderten Version den Quellcode-Link im Fußbereich der App an die tatsächlich bereitgestellte Version an.

Die Herkunft des Lohnsteuerverfahrens und die Behandlung externer Abhängigkeiten sind in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) dokumentiert. Original-XML-Dateien des BMF werden nicht mitgeliefert.
