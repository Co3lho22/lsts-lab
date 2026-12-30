#!/usr/bin/env bash
set -euo pipefail

IFACE="${1:-eth1}"
PROFILE="${2:-clear}"

clear_shaping() {
    tc qdisc del dev "$IFACE" root 2>/dev/null || true
}

case "$PROFILE" in
    ethernet)
        clear_shaping
        echo "[$IFACE] Ethernet: no shaping (clean link)"
        ;;
    wifi)
        clear_shaping
        tc qdisc add dev "$IFACE" root netem \
            delay 10ms 5ms distribution normal \
            loss 2% \
            rate 50mbit
        echo "[$IFACE] WiFi: 10ms±5ms delay, 2% loss, 50Mbit"
        ;;
    acoustic)
        clear_shaping
        tc qdisc add dev "$IFACE" root netem \
            delay 3000ms 500ms distribution normal \
            loss 30% \
            rate 10kbit
        echo "[$IFACE] Acoustic: 3s±500ms delay, 30% loss, 10kbit"
        ;;
    satellite)
        clear_shaping
        tc qdisc add dev "$IFACE" root netem \
            delay 600ms 100ms distribution normal \
            loss 5% \
            rate 128kbit
        echo "[$IFACE] Satellite: 600ms±100ms delay, 5% loss, 128kbit"
        ;;
    clear)
        clear_shaping
        echo "[$IFACE] Cleared all shaping"
        ;;
    status)
        tc qdisc show dev "$IFACE"
        ;;
    *)
        echo "Usage: link-profile.sh <interface> <ethernet|wifi|acoustic|satellite|clear|status>"
        exit 1
        ;;
esac
