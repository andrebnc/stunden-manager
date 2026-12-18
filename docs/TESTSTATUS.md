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

Am 18.12.2026 wurden alle 23 Testprogramme mit insgesamt 238 Einzeltests auf GitHub Actions erfolgreich bestanden. Eine erfolgreiche Neuinstallation der Ausgangsversion ist keine umfassende Sicherheits- oder fachliche Prüfung des Projekts. Die Version ist bis zur Bestätigung ein Freigabekandidat.

## Öffentlicher Freigabekandidat 1.2.1-oss-rc1

Übernommen wurden die neue Aufbewahrungslogik für Update-Sicherungen, die zugehörigen Regressionstests und die Freigabe der benötigten Verzeichnisse im gehärteten Backup-Dienst. Die Datenschutz- und Quellcode-Anpassungen aus 1.1.37 bleiben erhalten.

Die Syntaxprüfung und die neue Aufbewahrungsprüfung mit einer isolierten SQLite-Testdatenbank waren erfolgreich. Zusätzlich wurde im temporären Testverzeichnis geprüft, dass eine belegte Update-Sperre und unsichere Verzeichnisrechte die Bereinigung verhindern und dass nur die vorgesehenen alten, geprüften Sicherungen entfernt werden. Die Eigentümerprüfung wurde dabei für die nicht privilegierte Testumgebung simuliert.

Der vollständige GitHub-Actions-Lauf war erfolgreich. Der geänderte Backup-Dienst wurde auf dem vorhandenen unabhängigen Debian-Testsystem installiert und der Dienststart, die Sicherung sowie die Erreichbarkeit der Anwendung wurden praktisch geprüft; der Maintainer bestätigte den Erfolg. Dies war keine erneute vollständige Neuinstallation auf Debian.

## Stabile Version 1.2.1

Nach Abschluss dieser Prüfungen wurde die Versionsanzeige auf 1.2.1 angepasst. Auch der anschließende GitHub-Actions-Lauf wurde erfolgreich beendet. Der Tag v1.2.1 kennzeichnet diese Freigabe. Die Prüfungen ersetzen keine umfassende Sicherheits- oder fachliche Prüfung der Berechnungen.
