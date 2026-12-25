#!/bin/bash
# Serve the backend from this machine on a public https address, for the site on Vercel.
# Keep this terminal open. The address changes every time this is started: when it does, put the
# new one in NEXT_PUBLIC_API_URL on Vercel and redeploy.
# ponytail: free quick tunnel; a named Cloudflare tunnel on your own domain gives a fixed address.
cd "$(dirname "$0")/backend" || exit 1
curl -s -m 3 -o /dev/null localhost:8000 && { echo "Port 8000 is already in use. Stop the other backend first."; exit 1; }
trap 'kill $(jobs -p) 2>/dev/null' EXIT
log=$(mktemp)
uv run uvicorn app.main:app --env-file .env --port 8000 >> var/api.log 2>&1 &
cloudflared tunnel --no-autoupdate --url http://localhost:8000 > "$log" 2>&1 &
for _ in $(seq 30); do
  url=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$log" | head -1)
  [ -n "$url" ] && break
  sleep 1
done
[ -z "$url" ] && { echo "No tunnel address. Last lines:"; tail -5 "$log"; exit 1; }
echo "NEXT_PUBLIC_API_URL = $url"
echo "Keep this open. Ctrl+C stops the backend and the tunnel."
systemd-inhibit --what=sleep:idle --why="AidNexus backend" sleep infinity &  # the laptop stays awake
wait -n  # if any part stops, say so instead of looking alive
echo "Something stopped. See backend/var/api.log and $log"
