#!/usr/bin/env bash
# Usage: scripts/traffic.sh [healthy|failing|slow] [seconds]
set -euo pipefail

BASE="${BASE_URL:-http://127.0.0.1:8088}"
mode="${1:-healthy}"
duration="${2:-60}"
end=$((SECONDS + duration))

while [ "$SECONDS" -lt "$end" ]; do
	case "$mode" in
		healthy) curl -s -o /dev/null "$BASE/ok" ;;
		failing) curl -s -o /dev/null "$BASE/ok" curl -s -o /dev/null "$BASE/fail" ;;
		slow) curl -s -o /dev/null "$BASE/slow" ;;
		*) echo "usage: $0 [healthy|failing|slow] [seconds]" >&2; exit 2 ;;
	esac
	sleep 0.2
done
