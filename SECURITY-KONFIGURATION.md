# Sicherheitskonfiguration für den Stunden-Manager

Die öffentliche Quellfassung enthält keine installationsspezifischen LAN- oder Proxy-IP-Adressen mehr. Diese Werte werden ausschließlich auf dem jeweiligen Server konfiguriert.

## Umgebungsvariablen

- `SM_LOCAL_HOSTS`: Kommagetrennte Hostnamen oder IP-Adressen, über die der Stunden-Manager im lokalen Netz per HTTP erreichbar sein darf. Standardwerte sind `127.0.0.1`, `::1` und `localhost`.
- `SM_TRUSTED_CF_PROXY_IPS`: Kommagetrennte Liste der **exakten IP-Adressen**, von denen die Anwendung tatsächlich Verbindungen des vorgeschalteten Cloudflare-Tunnel-/Proxy-Dienstes erhält. Standardmäßig ist die Liste leer. CIDR-Netze werden bewusst nicht akzeptiert.

Die Anwendung wertet `X-Forwarded-Proto` und `CF-Connecting-IP` nur aus, wenn die direkte Gegenstelle (`request.client.host`) in `SM_TRUSTED_CF_PROXY_IPS` enthalten ist. Direkte HTTPS-Verbindungen werden unabhängig davon erkannt. Ungültige IP-Adressen in der Proxy-Konfiguration verhindern den Start, statt stillschweigend eine unsichere Konfiguration zu verwenden.

**Wichtig:** Der vorgeschaltete Proxy muss `X-Forwarded-Proto` und `CF-Connecting-IP` selbst korrekt setzen bzw. überschreiben. Er darf vom Client gelieferte Werte nicht ungeprüft durchreichen. Trage nur die Adresse ein, die der Stunden-Manager als direkte Gegenstelle sieht – nicht automatisch die öffentlichen Cloudflare-IP-Bereiche.

## Konfiguration mit systemd

Die Werte gehören in einen lokalen systemd-Drop-in und ausdrücklich nicht in das GitHub-Repository:

```bash
sudo systemctl edit stunden-manager.service
```

Beispiel – Platzhalter durch die eigenen Werte ersetzen:

```ini
[Service]
Environment="SM_LOCAL_HOSTS=<LOKALER_HOSTNAME_ODER_LAN_IP>"
Environment="SM_TRUSTED_CF_PROXY_IPS=<DIREKTE_PROXY_IP>"
```

Danach:

```bash
sudo systemctl daemon-reload
sudo systemctl restart stunden-manager.service
```

Wenn kein vorgeschalteter Proxy verwendet wird, `SM_TRUSTED_CF_PROXY_IPS` leer bzw. nicht gesetzt lassen. Dann werden weitergeleitete Header grundsätzlich nicht vertraut.

- `SM_SECURE_COOKIE`: Optionaler Schalter. Bei `1` werden sichere Sessions auch für lokale Hostnamen erzwungen; lokale HTTP-Aufrufe wie der Health-Check werden dann ebenfalls blockiert. Standard ist `0` bzw. nicht gesetzt. Öffentliche Hostnamen benötigen unabhängig davon HTTPS.
