# 01 — Jamming

## Real-world threat

Radio jamming is the simplest attack against any UxV. No protocol
knowledge needed — just broadcast noise on the same frequency.
Consumer SDRs can jam WiFi and GPS bands for under $50. Military
adversaries use directional RF jammers against drone links.

For underwater vehicles, acoustic jamming disrupts the only
available communication channel. The vehicle loses contact with
the operator and must fall back to its pre-programmed abort behavior
(if any).


## Simulate

All commands run on the vehicle VM (`ssh vehicle-1`).

### Total denial

```bash
sudo tc qdisc add dev eth1 root netem loss 100%
```

Equivalent to continuous broadband jamming. No packets in or out.

### Degraded link

```bash
sudo tc qdisc add dev eth1 root netem loss 70% delay 2000ms 500ms
```

Partial jamming or strong interference. Some packets get through
with high delay.

### Intermittent / burst jamming

```bash
while true; do
    sudo tc qdisc replace dev eth1 root netem loss 100%
    sleep 10
    sudo tc qdisc replace dev eth1 root netem loss 0%
    sleep 5
done
```

10 seconds jammed, 5 seconds clear. Simulates a pulsed jammer or
a jammer with limited power cycling on and off.

### Asymmetric jamming

Block only vehicle-to-shore (telemetry lost, commands still arrive):

```bash
sudo iptables -A OUTPUT -o eth1 -p udp --dport 6002 -j DROP
```

Block only shore-to-vehicle (telemetry works, commands don't):

```bash
sudo iptables -A INPUT -i eth1 -p udp --dport 6002 -j DROP
```

### Using existing link profiles

The lab includes pre-built link profiles that simulate degraded
channels. These aren't attacks per se, but useful baselines:

```bash
sudo link-profile eth1 acoustic
sudo link-profile eth1 satellite
sudo link-profile eth1 wifi
```


## Observe

- **Neptus**: vehicle icon grays out after ~30s of no heartbeat.
  Telemetry panels freeze at last known values.
- **DUNE logs** (`journalctl -u dune -f`): no effect on the vehicle
  side — DUNE doesn't know its packets are being dropped.
- **Wireshark on host**: `tcpdump -i vmbr1` shows traffic
  disappearing in one or both directions.
- **Asymmetric case**: Neptus shows the vehicle as alive (heartbeat
  still arrives) but commands have no effect, or vice versa.


## Cleanup

```bash
sudo tc qdisc del dev eth1 root
sudo iptables -F
```

Or use the link-profile tool:

```bash
sudo link-profile eth1 clear
```


## Detection

- Heartbeat timeout monitoring (expected every 1–2 seconds)
- Link quality metrics (packet loss rate, round-trip time)
- Asymmetric detection: compare send vs. receive rates per direction
