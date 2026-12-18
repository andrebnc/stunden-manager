# Installation auf Debian 12/13

Neu bei Linux? Beginne mit der [einfachen Schritt-für-Schritt-Anleitung](INSTALLATION-EINFACH.md).

Dieses Installationsskript ist für eine **neue** Installation auf Debian 12 oder 13 mit systemd gedacht. Es ist kein Update-Skript und überschreibt keine vorhandene Installation.

## Voraussetzungen

- Debian 12 (Bookworm) oder Debian 13 (Trixie)
- Python 3.11 oder neuer
- systemd und `apt-get`
- Root-/sudo-Rechte
- Internetzugang für Debian-Pakete und Python-Abhängigkeiten
- ein lokaler HTTPS-Reverse-Proxy oder Cloudflare Tunnel für den externen Zugriff

## Installation

1. Das Projektverzeichnis auf den Debian-Server übertragen.
2. In das Projektverzeichnis wechseln.
3. Das Skript starten:

   ```bash
   sudo bash install.sh
   ```

4. Bei der Abfrage die IP-Adresse der **direkten Gegenstelle** des lokalen Reverse-Proxys eintragen. Wenn der Proxy noch nicht eingerichtet ist, leer lassen und später konfigurieren.
5. Entscheiden, ob das Skript die automatischen Debian-Sicherheitsupdates und APT-Zeitfenster konfigurieren soll (Standard: nein).
6. Während der Installation das erste App-Benutzerkonto und ein starkes Passwort mit mindestens 15 und höchstens 256 Zeichen festlegen. Bei der Passworteingabe werden keine Zeichen angezeigt.

Das Skript:

- installiert benötigte Debian-Pakete und eine isolierte Python-Umgebung;
- legt den unprivilegierten Benutzer `stundenapp` an;
- installiert den Anwendungscode schreibgeschützt unter `/opt/stunden-manager`;
- legt Datenbank und Laufzeitdaten unter `/var/lib/stunden-manager` ab;
- erzeugt einen individuellen Fernet-Schlüssel unter `/etc/stunden-manager/telegram.key`;
- richtet tägliche Datenbanksicherungen um 03:15 Uhr, einen Monitor alle 15 Minuten und die wöchentliche NRW-Ferienaktualisierung ein;
- richtet auf ausdrücklichen Wunsch automatische Debian-Paketlisten- und Sicherheitsupdates ein. Die APT-Zeitfenster werden standardmäßig auf 00:45 Uhr und 01:15 Uhr gelegt, damit die App-Sicherung um 03:15 Uhr nicht planmäßig mit ihnen kollidiert.

## Erste Anmeldung

Nach der ersten Anmeldung bitte alle eigenen Arbeitszeit-, Urlaubs- und Lohnwerte in den Einstellungen festlegen. Der neue Datenbestand enthält nur generische Vorgaben und keine persönlichen Daten.

## Netzwerk und HTTPS

Uvicorn lauscht absichtlich nur auf `127.0.0.1:8000`. Der Port wird nicht direkt ins Internet freigegeben. Ein lokaler Reverse-Proxy oder Cloudflare Tunnel muss HTTPS terminieren und Anfragen an `http://127.0.0.1:8000` weiterleiten.

Die Anwendung akzeptiert `X-Forwarded-Proto: https` und `CF-Connecting-IP` nur, wenn die direkte Gegenstelle in `SM_TRUSTED_CF_PROXY_IPS` steht. Der Proxy muss diese Header selbst korrekt setzen bzw. überschreiben; ungeprüfte Client-Header dürfen nicht durchgereicht werden.

Die Konfiguration liegt in:

```text
/etc/stunden-manager/stunden-manager.env
```

Wichtige Variablen:

- `SM_LOCAL_HOSTS`: lokale Hostnamen, die als lokale HTTP-Ausnahmen gelten.
- `SM_TRUSTED_CF_PROXY_IPS`: exakte IP-Adressen der direkten Proxy-Gegenstelle, kommagetrennt; keine CIDR-Netze.
- `SM_SECURE_COOKIE=1`: erzwingt sichere Session-Cookies.

Nach einer Änderung:

```bash
sudo systemctl restart stunden-manager.service
```

**Achtung:** Ohne korrekt konfigurierte HTTPS-Proxy-Vertrauensstellung liefert die Anwendung für öffentliche Hostnamen absichtlich keine normale App-Antwort. Das ist ein Schutz und kein Installationsfehler.

## Lokaler Zugriff per SSH-Tunnel

Für einen Test ohne Reverse-Proxy kann von einem anderen Rechner ein SSH-Tunnel aufgebaut werden:

```bash
ssh -N -L 127.0.0.1:18000:127.0.0.1:8000 BENUTZER@SERVER
```

Solange die Verbindung geöffnet ist, ist die Anwendung im Browser unter `http://localhost:18000` erreichbar.

## Dienste prüfen

```bash
sudo systemctl status stunden-manager.service
sudo systemctl list-timers --all | grep -E 'stunden-manager|apt-daily'
curl http://127.0.0.1:8000/health
```

## Sicherungen

```bash
sudo stunden-manager-backup list
sudo stunden-manager-backup create
```

Seit Version 1.2.1 werden zusätzlich nach der täglichen Datensicherung die fünf neuesten geprüften Update-Sicherungen über beide Sicherungsverzeichnisse hinweg behalten. Das betrifft nur passende Update-Verzeichnisse unter `/var/backups/stunden-manager` und, falls vorhanden, `/var/backups/stunden-manager-updates`. Ältere geprüfte Update-Sicherungen werden gelöscht. Unvollständige oder ungeprüfte Sicherungen bleiben erhalten. Bei einem laufenden Update oder unsicheren Verzeichnisrechten wird die Bereinigung übersprungen. Die tägliche Datenbanksicherung hat weiterhin ihre eigene Aufbewahrungsfrist von 14 Tagen.

Für separate, dauerhaft aufzubewahrende Sicherungen einen anderen geschützten Speicherort verwenden. Das Erstinstallationsskript ist weiterhin kein Update-Installer.

Wiederherstellung ist destruktiv und verlangt eine ausdrückliche Bestätigung. Vor einer Wiederherstellung wird der aktuelle Datenbestand zusätzlich gesichert.

## Protokolle

```bash
sudo journalctl -u stunden-manager.service -n 100 --no-pager
sudo journalctl -u stunden-manager-monitor.service -n 100 --no-pager
```

## Automatische Debian-Updates

Nur bei Zustimmung zur entsprechenden Abfrage aktiviert das Installationsskript `unattended-upgrades` und die APT-Timer. Ansonsten bleibt die vorhandene Systempflege unverändert. Die Zeitfenster können über diese Drop-in-Dateien angepasst werden:

```text
/etc/systemd/system/apt-daily.timer.d/stunden-manager.conf
/etc/systemd/system/apt-daily-upgrade.timer.d/stunden-manager.conf
```

Danach `sudo systemctl daemon-reload` ausführen. Die geplanten Zeiten müssen zu den Sicherungsfenstern des jeweiligen Hosts passen.

## Deinstallation

Eine Deinstallation wird bewusst nicht automatisiert, weil Datenbank, Verschlüsselungsschlüssel und Sicherungen personenbezogene bzw. vertrauliche Daten enthalten können. Vor einer Entfernung müssen Daten exportiert und separat gesichert werden. Eine spätere Deinstallationsroutine wird diese Daten standardmäßig erhalten.
