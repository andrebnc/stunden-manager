# Herkunft von Grundlagen und externe Abhängigkeiten

## Lohnsteuer-Programmablaufplan

Die Lohnsteuerberechnung enthält eine Python-Implementierung des vom Bundesministerium der Finanzen (BMF) veröffentlichten Programmablaufplans 2026.

- Herausgeber: Bundesministerium der Finanzen (BMF).
- Quelle: https://www.bmf-steuerrechner.de/interface/pseudocodes.xhtml
- Der im früheren Entwicklungsstand archivierte XML-Datensatz war der PAP 2026, Version 1.0, Stand 23.10.2025; SHA-256: `63d8981646d139eba2f4dd990c13b43c4fb3883b402a5a40cddf253aa7aa96b4`.
- Die Original-XML-Datei wird in der öffentlichen Fassung nicht weitergegeben. Sie kann von der offiziellen Quelle bezogen und in der Anwendung über die Einstellungen bei Bedarf archiviert werden. Archivierte Dateien werden nicht automatisch ausgeführt.
- Die Implementierung ist keine offizielle Software des BMF. Der PAP-Regressionstest prüft das Verhalten der Implementierung, aber ist keine amtliche Bestätigung ihrer Richtigkeit.

Der Dienst verwendet nicht die externe BMF-Programmierschnittstelle zur laufenden Lohnsteuerberechnung.

## Andere Datenquellen

Ferientermine werden im Betrieb aus der öffentlich zugänglichen KMK-Quelle bezogen:
https://www.kmk.org/service/ferienregelung/ferienkalender.html

Die Anwendung enthält keine aus einer produktiven Installation übernommenen Arbeitszeit-, Urlaubs-, Krankheits- oder persönlichen Abrechnungsdaten. Die Testfälle verwenden synthetische Daten.

## Softwareabhängigkeiten

Die Python-Paketlisten `requirements.lock` und `requirements-windows.lock` benennen separat zu installierende Drittanbieterbibliotheken. Diese Bibliotheken sind nicht Bestandteil dieses Quellcodearchivs und stehen weiterhin unter ihren jeweiligen Lizenzen. Bei einer eigenständigen Weitergabe gebündelter Abhängigkeiten sind deren Lizenz- und Hinweispflichten gesondert einzuhalten.
