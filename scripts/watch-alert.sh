#!/usr/bin/env bash
# Print HighErrorRate state each time it changes.

PROM="${PROM_URL:-http://127.0.0.1:9090}"
last=""
while true; do
	state=$(curl -s "$PROM/api/v1/rules" 2>/dev/null | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(next((r["state"] for g in d["data"]["groups"] for r in g["rules"] if r.get("name") =="HighErrorRate"), "unknown"))
' 2>/dev/null || echo "unknown")
	if [ "$state" != "$last" ]; then
		echo "$(date +%H:%M:%S) $state"
		last="$state"
	fi
	sleep 5
done
