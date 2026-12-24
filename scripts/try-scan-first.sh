#!/bin/bash
# Run as palich, NOT through sudo. Only fixed system commands are elevated.
# Bounded isolated test; does not replace the production executable or config.
set -euo pipefail
[[ $(id -un) == palich && $(hostname) == zigbeegate ]] || { printf '%s\n' 'Run as palich on zigbeegate'; exit 1; }
base=/home/palich/hermes/ble-mqtt-deploy
src=$base/gattclient-ruuvi-scan-first
dst=/usr/local/libexec/ble-mqtt/gattclient-ruuvi-scan-first
hash=246d0d257eb4ba8c7d4f7848bff431cde088b64a2556b72fdf289991a0233304
unit=ble-mqtt-scan-first-test.service
printf '%s  %s\n' "$hash" "$src" | sha256sum --check --status
[[ $(systemctl is-active ble-mqtt.service) == active ]] || { printf '%s\n' 'Production service must initially be active'; exit 1; }
[[ $(systemctl show "$unit" -p LoadState --value) == not-found ]] || { printf '%s\n' 'Existing test unit: inspect it before retrying'; exit 1; }
if [[ -e "$dst" || -L "$dst" ]]; then
    [[ -f "$dst" && ! -L "$dst" && $(stat -c '%u:%g:%a' -- "$dst") == 0:0:755 ]] || { printf '%s\n' 'Unsafe existing test executable'; exit 1; }
    printf '%s  %s\n' "$hash" "$dst" | sha256sum --check --status
fi
[[ $(hciconfig hci0) == *00:1A:7D:DA:71:09* ]] || { printf '%s\n' 'Unexpected hci0 address'; exit 1; }
sudo -v
if [[ ! -e "$dst" ]]; then sudo install -o root -g root -m 0755 -- "$src" "$dst"; fi
printf '%s  %s\n' "$hash" "$dst" | sha256sum --check --status
"$dst" -C /etc/ble-mqtt/combined.ini -D --scan-first --check-config
started=$(date '+%Y-%m-%d %H:%M:%S')
cleanup() {
    status=$?
    trap - EXIT INT TERM
    sudo systemctl stop "$unit" >/dev/null 2>&1 || true
    if ! sudo systemctl start ble-mqtt.service; then
        printf '%s\n' 'ERROR: production restart failed; inspect ble-mqtt.service'
        status=1
    fi
    journalctl -u "$unit" --since "$started" --no-pager > "$base/scan-first-live.log" || true
    systemctl show ble-mqtt.service -p ActiveState -p MainPID -p NRestarts
    printf 'Test log: %s\n' "$base/scan-first-live.log"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
sudo systemctl stop ble-mqtt.service
clear=false
for attempt in {0..10}; do
    if ! connections=$(hcitool -i hci0 con 2>&1); then
        printf 'Cannot inspect Bluetooth connections; reset refused: %s\n' "$connections"
        exit 1
    fi
    if [[ ${connections//[[:space:]]/} == 'Connections:' ]]; then clear=true; break; fi
    if (( attempt == 0 )); then printf '%s\n' 'Waiting up to 10 seconds for Bluetooth connection release'; fi
    if (( attempt < 10 )); then sleep 1; fi
done
[[ $clear == true ]] || { printf 'Bluetooth connections remain after 10 seconds; reset refused:\n%s\n' "$connections"; exit 1; }
sudo hciconfig hci0 reset
sudo systemd-run --unit=ble-mqtt-scan-first-test --collect --wait \
    --property=User=palich --property=Group=palich \
    --property=AmbientCapabilities=CAP_NET_RAW \
    --property=CapabilityBoundingSet=CAP_NET_RAW \
    --property=NoNewPrivileges=yes --property=RuntimeMaxSec=660 \
    --property=TimeoutStopSec=10 \
    "$dst" -C /etc/ble-mqtt/combined.ini -D -c --scan-first --duration 600
