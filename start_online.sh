#!/bin/bash
set -e
cd "$(dirname "$0")"

if ! command -v cloudflared >/dev/null 2>&1; then
  echo "[1/3] Lade cloudflared (ca. 18 MB)..."
  wget -q --show-progress "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-$(dpkg --print-architecture).deb" -O /tmp/cloudflared.deb
  sudo dpkg -i /tmp/cloudflared.deb
  rm -f /tmp/cloudflared.deb
fi

echo "[2/3] Starte Mustafa Factory Server..."
pkill -f "python3 server.py" 2>/dev/null || true
python3 server.py >/tmp/mustafa_server.log 2>&1 &
SRV_PID=$!
trap 'kill $SRV_PID 2>/dev/null || true' EXIT
sleep 1

echo "[3/3] Öffne echte öffentliche HTTPS-URL (Zum Beenden Strg+C drücken):"
cloudflared tunnel --url http://127.0.0.1:5000
