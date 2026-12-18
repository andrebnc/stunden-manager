# Stunden-Manager installieren – Schritt für Schritt

**Für Einsteiger ohne Programmierkenntnisse.** Du brauchst weder Python-Kenntnisse noch Git. Die Installation richtet die benötigten Programme automatisch ein.

Diese Anleitung gilt für die stabile Version **1.2.1** und eine Neuinstallation. Wenn der Stunden-Manager bereits installiert ist, führe das Installationsskript nicht erneut aus. Es ist kein Update-Programm.

## 1. Was du brauchst

Der Stunden-Manager ist keine App, die du direkt aus dem App Store auf dein Handy lädst. Er besteht aus einem Programm, das auf deinem eigenen Rechner läuft, und einer Bedienoberfläche im Webbrowser.

| Du möchtest ... | Das brauchst du |
| --- | --- |
| Den Stunden-Manager am selben Rechner benutzen | Einen Rechner mit Debian Linux und Webbrowser |
| Ihn vom Windows-PC oder Mac bedienen | Einen Debian-Rechner im Heimnetz und eine verschlüsselte Verbindung (siehe Schritt 5) |
| Ihn auch auf dem Handy oder von der Baustelle aus benutzen | Einen laufenden Debian-Rechner und einen sicher eingerichteten HTTPS-Zugang (siehe Schritt 6) |

**Der Rechner, auf dem die Anwendung läuft, muss eingeschaltet sein, wenn du den Stunden-Manager nutzen möchtest.** Das Programm selbst ist kostenlos und benötigt kein GitHub-Konto. Die Arbeitszeiten, Lohn- und Krankheitsdaten werden auf deinem eigenen Rechner gespeichert; es gibt keinen zentralen Stunden-Manager-Server des Projekts.

### Du hast noch keinen Debian-Rechner?

Debian ist ein kostenloses Linux-Betriebssystem. Ein ausgedienter Rechner oder ein kleiner Mini-PC reicht als Ausgangspunkt für einen eigenen Server. Es wird **Debian 13 (Trixie)** empfohlen, da die praktische Installationsprüfung auf Debian 13 stattgefunden hat. Das Skript ist auch für Debian 12 vorgesehen.

- [Debian installieren – offizielle Anleitung](https://www.debian.org/releases/trixie/installmanual)
- [Debian herunterladen – offizielle Seite](https://www.debian.org/distrib/)

Wenn du Debian neu einrichtest, erstelle ein normales Benutzerkonto. Auf einem neuen Debian-Rechner kannst du bei der Installation das separate root-Passwort leer lassen: Der erste Benutzer erhält dann normalerweise Verwaltungsrechte über den Befehl `sudo`. Für den direkten Zugriff am Rechner wähle eine grafische Oberfläche.

> **Wichtig:** Die Installation eines neuen Betriebssystems kann vorhandene Daten auf der Festplatte löschen. Lass dir dabei helfen, wenn du noch nie Linux installiert hast. Installiere Debian nicht einfach über dein bisheriges Windows. Ein bereits eingerichteter Debian-Server ist ideal.

## 2. Debian vorbereiten

Melde dich **am Debian-Rechner** mit deinem Linux-Benutzerkonto an. Öffne das Programm „Terminal“ (bei Debian ohne grafische Oberfläche bist du nach der Anmeldung bereits dort).

Kopiere den folgenden Befehl ins Terminal und drücke die Eingabetaste:

```bash
sudo apt update && sudo apt install -y curl ca-certificates
```

Der Befehl installiert die Werkzeuge, die zum Herunterladen benötigt werden. Wird nach dem Passwort gefragt, ist damit dein **Linux-Passwort** gemeint. Beim Tippen sind möglicherweise keine Zeichen zu sehen. Das ist normal.

Falls `sudo` nicht funktioniert, benötigst du Hilfe von der Person, die deinen Debian-Rechner eingerichtet hat.

## 3. Stunden-Manager herunterladen und installieren

Öffne zuerst die [Veröffentlichungsseite der Version 1.2.1](https://github.com/andrebnc/stunden-manager/releases/tag/v1.2.1), um dir die Version anzusehen.

Kopiere dann diesen gesamten Block in das **Debian-Terminal**. Er legt einen neuen Ordner an, lädt die festgelegte Version von GitHub herunter, entpackt sie und startet die Installation. Es ist nicht erforderlich, einzelne Dateien von GitHub herunterzuladen.

```bash
mkdir "$HOME/stunden-manager-1.2.1-installation" &&
cd "$HOME/stunden-manager-1.2.1-installation" &&
curl --fail --location --show-error \
  https://github.com/andrebnc/stunden-manager/archive/refs/tags/v1.2.1.tar.gz \
  --output stunden-manager.tar.gz &&
tar -xzf stunden-manager.tar.gz --strip-components=1 &&
sudo bash install.sh
```

Warte, bis die Installation fertig ist. Je nach Rechner und Internetverbindung kann das dauern.

### Diese Fragen werden während der Installation gestellt

| Frage im Terminal | Was soll ich eingeben? |
| --- | --- |
| IP-Adresse(n) des lokalen Reverse-Proxys | Bei der normalen Erstinstallation leer lassen und Enter drücken. Nur ausfüllen, wenn ein entsprechender Zugang bereits eingerichtet wurde. |
| Automatische Debian-Sicherheitsupdates mit neuen APT-Zeitfenstern einrichten? | Auf einem neuen, ausschließlich dafür vorgesehenen Rechner kannst du `j` eingeben, wenn du das möchtest. Bei einem bereits verwalteten Server Enter drücken (nein), damit die vorhandene Update-Planung unverändert bleibt. Debian muss in jedem Fall regelmäßig Sicherheitsupdates erhalten. |
| App-Benutzername | Wähle einen eigenen Anmeldenamen oder drücke Enter für `benutzer`. |
| App-Passwort | Wähle ein starkes, nur für diese Anwendung verwendetes Passwort mit mindestens 15 Zeichen. |
| Passwort wiederholen | Tippe dasselbe Passwort erneut ein. |

Das App-Passwort ist nicht automatisch dein Linux-Passwort. Schreibe dir deine Zugangsdaten an einem sicheren Ort auf oder speichere sie im Passwortmanager.

Wenn die Meldung **„Installation abgeschlossen.“** erscheint, ist die Einrichtung beendet. Die Anwendung wird beim Start des Debian-Rechners automatisch mitgestartet.

Wenn eine Fehlermeldung erscheint, entferne keine Dateien und starte das Installationsskript nicht blind erneut. Eine teilweise ausgeführte Installation kann weitere Starts blockieren. Siehe Schritt 8.

## 4. Erste Anmeldung direkt am Debian-Rechner

Wenn dein Debian-Rechner einen Webbrowser hat, öffne diese Adresse:

**[http://127.0.0.1:8000](http://127.0.0.1:8000)**

Die Adresse funktioniert nur auf dem Rechner selbst. Sie ist absichtlich nicht im gesamten Heimnetz oder im Internet erreichbar.

Gib den App-Benutzernamen und das App-Passwort aus Schritt 3 ein. Damit kannst du die Anwendung bereits benutzen.

Hast du weder Bildschirm noch Webbrowser am Debian-Rechner, verwende stattdessen Schritt 5.

## 5. Bedienung vom Windows-PC oder Mac im Heimnetz

Für den Zugriff von einem anderen Computer verwenden wir einen SSH-Tunnel. Das ist eine verschlüsselte Verbindung zu deinem eigenen Debian-Rechner. Du brauchst keine Portfreigabe am Internetrouter und musst den Stunden-Manager nicht unverschlüsselt im Heimnetz freigeben.

### Einmalig auf dem Debian-Rechner

Falls SSH noch nicht eingerichtet wurde, kannst du es auf deinem eigenen Rechner so installieren und starten:

```bash
sudo apt install -y openssh-server &&
sudo systemctl enable --now ssh
```

Zeige anschließend deinen Linux-Benutzernamen, die Netzwerkadressen und den Fingerabdruck des SSH-Schlüssels an:

```bash
whoami
hostname -I
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Notiere den Benutzernamen und die IP-Adresse im Heimnetz. Falls mehrere IP-Adressen angezeigt werden, verwende die Adresse des Debian-Rechners in deinem Heimnetz (im Zweifel im Router nachsehen). Der angezeigte SSH-Fingerabdruck hilft dir, deinen eigenen Rechner bei der ersten Verbindung wiederzuerkennen.

### Auf einem Windows-PC

1. Öffne über das Startmenü **Windows PowerShell**.
2. Kopiere diesen Block hinein:

   ```powershell
   $server = Read-Host "IP-Adresse des Debian-Rechners"
   $user = Read-Host "Linux-Benutzername"
   ssh -N -L 127.0.0.1:18000:127.0.0.1:8000 "${user}@${server}"
   ```

3. Gib die zuvor notierten Werte ein. Bei der ersten Verbindung kann SSH um Bestätigung des Schlüsselfingerabdrucks bitten. Bestätige erst, wenn der angezeigte Fingerabdruck zu deinem Rechner und zum angezeigten Schlüsseltyp passt. Bei Unsicherheit nicht bestätigen, sondern nachfragen.
4. Gib bei einer Passwortabfrage das **Linux-Passwort** des Debian-Benutzers ein (nicht das App-Passwort).

Wenn Windows den Befehl `ssh` nicht kennt, installiere über die Windows-Einstellungen unter den optionalen Features den **OpenSSH-Client**. Siehe [Microsoft-Anleitung zu OpenSSH](https://learn.microsoft.com/de-de/windows-server/administration/openssh/openssh_install_firstuse).

### Auf einem Mac oder einem anderen Linux-PC

Öffne das Terminal und ersetze `BENUTZER` und `SERVER-IP` durch deinen Linux-Benutzernamen und deine tatsächliche LAN-IP:

```bash
ssh -N -L 127.0.0.1:18000:127.0.0.1:8000 BENUTZER@SERVER-IP
```

Es gelten dieselben Hinweise zur ersten SSH-Verbindung.

### Jetzt im Webbrowser öffnen

Lass das Terminalfenster mit der SSH-Verbindung geöffnet. Dass nach der Anmeldung dort scheinbar nichts mehr passiert, ist normal.

Öffne auf deinem Windows-PC oder Mac:

**[http://127.0.0.1:18000](http://127.0.0.1:18000)**

Melde dich mit deinem **App-Benutzernamen und App-Passwort** an. Beim Beenden des Tunnels (z. B. durch Strg+C) kannst du die Anwendung von diesem Rechner nicht mehr erreichen, bis du den Tunnel erneut öffnest. Deine Daten bleiben erhalten.

## 6. Nutzung auf dem iPhone oder Android-Handy

Für die Nutzung auf dem Smartphone ohne einen selbst eingerichteten SSH-Tunnel ist ein sicherer HTTPS-Zugang erforderlich. Dafür muss ein sogenannter Reverse-Proxy oder ein geeigneter sicherer Tunnel eingerichtet werden. Bitte eine technisch erfahrene Person, diesen Zugang einmalig einzurichten.

- [Technische Installationsanleitung](INSTALLATION-DE.md#netzwerk-und-https)
- [Sichere Proxy-Konfiguration](../SECURITY-KONFIGURATION.md)

Sobald dieser Zugang funktioniert, öffne die eingerichtete HTTPS-Adresse im Browser auf deinem Smartphone und melde dich mit deinem App-Konto an. Du kannst einen Link auf dem Home-Bildschirm speichern, sodass du den Stunden-Manager wie eine App aufrufen kannst.

**Nicht einfach Port 8000 am Router freigeben.** Das Programm enthält sensible Lohn- und Gesundheitsdaten. Lass unverschlüsselten Internetzugriff deaktiviert. Wenn du einen externen Zugangsdienst verwendest, prüfe, ob dessen Datenverarbeitung für dich akzeptabel ist.

## 7. Vor den ersten Arbeitszeiteinträgen

Der neue Stunden-Manager enthält keine persönlichen Arbeitszeitdaten. Öffne zuerst die Einstellungen und kontrolliere:

- deinen Stundenlohn und deine tägliche Arbeitszeit;
- Urlaub und gegebenenfalls Resturlaub aus dem Vorjahr;
- die persönlichen Abrechnungsdaten und die für dich geltenden tariflichen Einstellungen;
- bei Bedarf Telegram-Benachrichtigungen (optional, für die Grundfunktion nicht erforderlich).

Die voreingestellten Werte sind Beispiele bzw. Branchenvorgaben. Der Stunden-Manager liefert eine persönliche Übersicht, keine verbindliche Lohnabrechnung. Die errechneten Werte solltest du mit deinen tatsächlichen Unterlagen vergleichen.

### Datensicherungen

Die tägliche Datenbanksicherung wird automatisch um 03:15 Uhr ausgeführt, sofern der Rechner läuft. Die Sicherungen liegen zunächst auf demselben Rechner und werden regelmäßig bereinigt (tägliche Sicherungen nach 14 Tagen). Bei einem Festplattenschaden wären daher auch lokale Sicherungen gefährdet.

Sorge zusätzlich für regelmäßige, geschützte Sicherungen auf einem anderen Datenträger. Auch der lokale Telegram-Verschlüsselungsschlüssel muss für eine spätere Wiederherstellung verschlüsselter Telegram-Einstellungen gesondert sicher aufbewahrt werden. Siehe [technische Anleitung](INSTALLATION-DE.md#sicherungen). Datenbanken, Sicherungen und Schlüssel gehören niemals in einen öffentlichen GitHub-Fehlerbericht.

## 8. Was tun, wenn etwas nicht funktioniert?

Führe die folgenden drei Befehle **auf dem Debian-Rechner** aus:

```bash
curl -fsS http://127.0.0.1:8000/health
sudo systemctl status stunden-manager.service --no-pager
sudo journalctl -u stunden-manager.service -n 40 --no-pager
```

Wenn der erste Befehl `OK` meldet, antwortet der Stunden-Manager lokal. Wenn der Browser auf einem anderen Rechner trotzdem nicht funktioniert, prüfe, ob dein SSH-Tunnel aus Schritt 5 noch geöffnet ist. Das ist nicht automatisch ein Fehler der Anwendung.

| Problem | Was du tun kannst |
| --- | --- |
| Beim Eintippen des Passworts werden keine Zeichen angezeigt | Das ist bei Passwortabfragen im Terminal üblich. |
| Der Download oder die Installation schlägt fehl | Internetverbindung prüfen und die genaue Meldung notieren. Bei einer teilweise ausgeführten Installation nicht einfach neu beginnen. |
| Die Adresse 127.0.0.1:8000 funktioniert auf dem Windows-PC nicht | Schritt 5 verwenden und danach Port 18000 am Windows-PC öffnen. |
| Die Anwendung ist bereits installiert | Kein zweites Mal installieren. Vor Änderungen Daten sichern; bei Fragen [ein Issue eröffnen](https://github.com/andrebnc/stunden-manager/issues). |

Bei weiteren Fragen kannst du über [GitHub Issues](https://github.com/andrebnc/stunden-manager/issues) einen Fehlerbericht erstellen. Schildere, bei welchem Schritt du nicht weiterkommst, welche Debian-Version du verwendest und welche Fehlermeldung erscheint. Ein GitHub-Konto ist dafür erforderlich.

**Schwärze persönliche Informationen und veröffentliche niemals Zugangsdaten, IP-Adressen aus deinem privaten Netz, Telegram-Schlüssel, Krankheits- oder Lohndaten.**

Für erfahrene Anwender gibt es die [ausführliche technische Installationsanleitung](INSTALLATION-DE.md).
