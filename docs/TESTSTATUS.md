# Prüfstatus

## Grundlage

Der vorbereitende Entwicklungsstand 1.1.37 wurde am 18.12.2026 auf einem unabhängigen Debian-Testsystem neu installiert. Die Datenbankinitialisierung, der Dienststart, der erste Backup-Lauf sowie der praktische Browserzugriff wurden erfolgreich geprüft. Im anschließenden Testlauf bestanden 23 von 23 Regressionstestprogrammen mit den installierten Abhängigkeiten.

## Öffentlicher Freigabekandidat 1.1.37-oss-rc1

Nach dem bestandenen Installationstest wurden ausschließlich in der öffentlichen Kopie folgende Änderungen vorgenommen:

- persönliche Standardwerte für Lohn, Pensionskasse, Resturlaub, Abschlag und VL durch generische Beispiel- bzw. Nullwerte ersetzt;
- zugehörige Testdatensätze und Erwartungen auf fiktive Werte angepasst, einschließlich beispielhafter Diagnosecodes;
- die ursprünglich eingebettete BMF-XML-Datei aus dem Quellcode entfernt; Lohnsteueralgorithmus und manueller Archivimport bleiben erhalten;
- AGPL-3.0-Lizenz, Quellenhinweise, öffentlicher Quellcode-Link, Sicherheits- und Mitwirkungsdokumentation ergänzt;
- GitHub-Actions-Testworkflow hinzugefügt.

Der vollständige Regressionstest für diesen Kandidaten und der erste Lauf des GitHub-Actions-Workflows sind noch separat zu bestätigen. Eine erfolgreiche Neuinstallation der Ausgangsversion ist keine umfassende Sicherheits- oder fachliche Prüfung des Projekts. Die Version ist bis zur Bestätigung ein Freigabekandidat.
