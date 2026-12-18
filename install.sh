#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export PATH=/usr/sbin:/usr/bin:/sbin:/bin

APP_ROOT=/opt/stunden-manager
APP_DIR="$APP_ROOT/app"
DATA_DIR=/var/lib/stunden-manager
CONFIG_DIR=/etc/stunden-manager
LIB_DIR=/usr/local/lib/stunden-manager
BACKUP_DIR=/var/backups/stunden-manager
ENV_FILE="$CONFIG_DIR/stunden-manager.env"
KEY_FILE="$CONFIG_DIR/telegram.key"
SERVICE_USER=stundenapp
SERVICE_GROUP=stundenapp

log() { printf '\n[Stunden-Manager] %s\n' "$*"; }
die() { printf '\nFEHLER: %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die 'Bitte mit sudo bzw. als root ausführen.'
[[ -t 0 ]] || die 'Die Erstinstallation benötigt ein interaktives Terminal für das App-Konto.'

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
[[ -d "$SCRIPT_DIR/app" && -f "$SCRIPT_DIR/app/main.py" ]] || die 'Der Ordner app/main.py fehlt. install.sh muss aus dem Projektverzeichnis gestartet werden.'
[[ -f "$SCRIPT_DIR/requirements.lock" ]] || die 'requirements.lock fehlt.'
[[ -f "$SCRIPT_DIR/app/telegram_crypto.py" ]] || die 'app/telegram_crypto.py fehlt.'
[[ -f "$SCRIPT_DIR/tools/stunden-manager-backup" ]] || die 'Backup-Werkzeug fehlt.'
[[ -f "$SCRIPT_DIR/tools/stunden-manager-monitor" ]] || die 'Monitor-Werkzeug fehlt.'
[[ -d "$SCRIPT_DIR/systemd" ]] || die 'Systemd-Vorlagen fehlen.'

[[ -r /etc/os-release ]] || die '/etc/os-release fehlt; Debian-Version nicht ermittelbar.'
# shellcheck disable=SC1091
. /etc/os-release
[[ "${ID:-}" == debian ]] || die "Unterstützt wird Debian. Erkannt: ${PRETTY_NAME:-unbekannt}."
[[ "${VERSION_ID:-}" == 12 || "${VERSION_ID:-}" == 13 ]] || die "Unterstützt werden Debian 12 und 13. Erkannt: ${VERSION_ID:-unbekannt}."
command -v systemctl >/dev/null 2>&1 || die 'systemctl wurde nicht gefunden. Bitte Debian mit systemd verwenden.'
command -v apt-get >/dev/null 2>&1 || die 'apt-get wurde nicht gefunden.'

if [[ -e "$APP_ROOT" || -e "$DATA_DIR" || -e "$CONFIG_DIR" || -e "$LIB_DIR" || -e "$BACKUP_DIR" || -e /etc/systemd/system/stunden-manager.service || -e /usr/local/sbin/stunden-manager-backup || -e /usr/local/sbin/stunden-manager-monitor ]]; then
    die "Es wurde bereits eine Installation oder ein Datenbestand gefunden. Dieses Skript ist nur für eine Erstinstallation vorgesehen und überschreibt nichts."
fi

log 'Installiere Systemabhängigkeiten.'
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    python3 \
    python3-venv \
    python3-dev \
    python3-cryptography \
    build-essential \
    libffi-dev \
    libssl-dev

PYTHON_VERSION="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || true)"
[[ -n "$PYTHON_VERSION" ]] || die 'Python 3 ist nicht installiert oder nicht ausführbar.'
python3 - <<'PY' || die 'Python 3.11 oder neuer wird benötigt.'
import sys
raise SystemExit(0 if sys.version_info >= (3, 11) else 1)
PY

log 'Richte den Dienstbenutzer und die Verzeichnisse ein.'
if ! getent group "$SERVICE_GROUP" >/dev/null; then
    groupadd --system "$SERVICE_GROUP"
fi
if ! id "$SERVICE_USER" >/dev/null 2>&1; then
    useradd --system --gid "$SERVICE_GROUP" --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin "$SERVICE_USER"
fi

install -d -o root -g root -m 0755 "$APP_ROOT" "$APP_DIR" "$LIB_DIR"
install -d -o "$SERVICE_USER" -g "$SERVICE_GROUP" -m 0750 "$DATA_DIR"
install -d -o root -g "$SERVICE_GROUP" -m 0750 "$CONFIG_DIR"
install -d -o root -g root -m 0750 "$BACKUP_DIR"

log 'Kopiere den Anwendungscode und die Werkzeuge.'
cp -a "$SCRIPT_DIR/app/." "$APP_DIR/"
chown -R root:root "$APP_DIR"
find "$APP_DIR" -type d -exec chmod 0755 {} +
find "$APP_DIR" -type f -exec chmod 0644 {} +
install -o root -g root -m 0644 "$SCRIPT_DIR/app/telegram_crypto.py" "$LIB_DIR/telegram_crypto.py"
install -o root -g root -m 0644 "$SCRIPT_DIR/requirements.lock" "$APP_ROOT/requirements.lock"
install -o root -g root -m 0755 "$SCRIPT_DIR/tools/stunden-manager-backup" /usr/local/sbin/stunden-manager-backup
install -o root -g root -m 0755 "$SCRIPT_DIR/tools/stunden-manager-monitor" /usr/local/sbin/stunden-manager-monitor

log 'Erstelle die isolierte Python-Umgebung und installiere die festgelegten Abhängigkeiten.'
(
    umask 022
    python3 -m venv "$APP_ROOT/.venv"
    "$APP_ROOT/.venv/bin/python" -m pip install --disable-pip-version-check --no-cache-dir -r "$APP_ROOT/requirements.lock"
    "$APP_ROOT/.venv/bin/python" -m pip check
    "$APP_ROOT/.venv/bin/python" -m compileall -q "$APP_DIR"
)
runuser -u "$SERVICE_USER" -- "$APP_ROOT/.venv/bin/python" -c 'import fastapi, cryptography, uvicorn' 

log 'Erzeuge den Telegram-Verschlüsselungsschlüssel.'
"$APP_ROOT/.venv/bin/python" -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())' > "$KEY_FILE"
chown root:"$SERVICE_GROUP" "$KEY_FILE"
chmod 0640 "$KEY_FILE"

log 'Erstelle die lokale Dienstkonfiguration.'
read -r -p 'IP-Adresse(n) des lokalen Reverse-Proxys, kommagetrennt (leer = noch nicht konfiguriert): ' TRUSTED_PROXY_IPS
TRUSTED_PROXY_IPS="${TRUSTED_PROXY_IPS//[[:space:]]/}"
if [[ -n "$TRUSTED_PROXY_IPS" ]]; then
    TRUSTED_PROXY_IPS="$TRUSTED_PROXY_IPS" python3 - <<'PY' || die 'Proxy-Konfiguration enthält eine ungültige IP-Adresse. Bitte ausschließlich einzelne IPv4-/IPv6-Adressen, keine CIDR-Netze, eintragen.'
import ipaddress, os
for item in os.environ['TRUSTED_PROXY_IPS'].split(','):
    if not item:
        raise SystemExit(1)
    ipaddress.ip_address(item)
PY
fi
cat > "$ENV_FILE" <<ENV
SM_DB=/var/lib/stunden-manager/app.sqlite3
SM_LOCAL_HOSTS=127.0.0.1,::1,localhost
SM_TRUSTED_CF_PROXY_IPS=$TRUSTED_PROXY_IPS
ENV
chown root:"$SERVICE_GROUP" "$ENV_FILE"
chmod 0640 "$ENV_FILE"

log 'Installiere die systemd-Dienste und Zeitpläne.'
for unit in \
    stunden-manager.service \
    stunden-manager-backup.service \
    stunden-manager-backup.timer \
    stunden-manager-monitor.service \
    stunden-manager-monitor.timer \
    stunden-manager-ferien.service \
    stunden-manager-ferien.timer; do
    install -o root -g root -m 0644 "$SCRIPT_DIR/systemd/$unit" "/etc/systemd/system/$unit"
done

read -r -p 'Automatische Debian-Sicherheitsupdates mit neuen APT-Zeitfenstern einrichten? [j/N]: ' AUTO_APT
if [[ "${AUTO_APT,,}" == j || "${AUTO_APT,,}" == ja ]]; then
log 'Aktiviere automatische Debian-Paketlisten- und Sicherheitsupdates.'
apt-get install -y --no-install-recommends unattended-upgrades
if ! grep -Rqs 'APT::Periodic::Update-Package-Lists' /etc/apt/apt.conf.d \
   || ! grep -Rqs 'APT::Periodic::Unattended-Upgrade' /etc/apt/apt.conf.d; then
    cat > /etc/apt/apt.conf.d/52stunden-manager-auto-upgrades <<'APT'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT
    chmod 0644 /etc/apt/apt.conf.d/52stunden-manager-auto-upgrades
fi
install -d -o root -g root -m 0755 /etc/systemd/system/apt-daily.timer.d /etc/systemd/system/apt-daily-upgrade.timer.d
cat > /etc/systemd/system/apt-daily.timer.d/stunden-manager.conf <<'TIMER'
[Timer]
OnCalendar=
OnCalendar=*-*-* 00:45:00
RandomizedDelaySec=10m
Persistent=true
TIMER
cat > /etc/systemd/system/apt-daily-upgrade.timer.d/stunden-manager.conf <<'TIMER'
[Timer]
OnCalendar=
OnCalendar=*-*-* 01:15:00
RandomizedDelaySec=10m
Persistent=true
TIMER

fi

log 'Initialisiere die Datenbank und richte das erste App-Konto ein.'
runuser -u "$SERVICE_USER" -- env \
    SM_DB="$DATA_DIR/app.sqlite3" \
    SM_LOCAL_HOSTS='127.0.0.1,::1,localhost' \
    SM_TRUSTED_CF_PROXY_IPS="$TRUSTED_PROXY_IPS" \
    "$APP_ROOT/.venv/bin/python" "$APP_DIR/main.py"

log 'Aktiviere Dienste und Zeitpläne.'
systemctl daemon-reload
if [[ "${AUTO_APT,,}" == j || "${AUTO_APT,,}" == ja ]]; then
    systemctl enable --now apt-daily.timer apt-daily-upgrade.timer
fi
systemctl enable --now stunden-manager.service
systemctl enable --now stunden-manager-backup.timer stunden-manager-ferien.timer

log 'Prüfe den lokalen Health-Endpunkt.'
for attempt in $(seq 1 30); do
    if curl --fail --silent --show-error http://127.0.0.1:8000/health >/dev/null; then
        break
    fi
    if [[ "$attempt" -eq 30 ]]; then
        systemctl --no-pager --full status stunden-manager.service || true
        journalctl -u stunden-manager.service -n 60 --no-pager || true
        die 'Der Dienst wurde installiert, aber der Health-Endpunkt antwortet nicht.'
    fi
    sleep 2
done

log 'Erstelle und prüfe eine erste Datenbanksicherung.'
systemctl start stunden-manager-backup.service
systemctl enable --now stunden-manager-monitor.timer

log 'Installation abgeschlossen.'
printf '\nApp-Dienst:       systemctl status stunden-manager.service\n'
printf 'Health lokal:     curl http://127.0.0.1:8000/health\n'
printf 'Backup anzeigen:  sudo stunden-manager-backup list\n'
printf 'Monitor anzeigen: sudo stunden-manager-monitor --show\n'
printf 'Konfiguration:    %s\n' "$ENV_FILE"
printf '\nWICHTIG: Der Dienst lauscht nur auf 127.0.0.1. Richte einen lokalen HTTPS-Reverse-Proxy oder Cloudflare Tunnel ein.\n'
printf 'Wenn beim Installieren keine Proxy-IP eingetragen wurde, muss SM_TRUSTED_CF_PROXY_IPS vor dem externen HTTPS-Zugriff konfiguriert werden.\n'
printf 'Die Anwendung ist nicht für unverschlüsselten Zugriff aus dem Internet vorgesehen.\n'
