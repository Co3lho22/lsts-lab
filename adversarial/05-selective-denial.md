# 05 — Selective denial

## Real-world threat

More surgical than jamming. A network-positioned adversary drops
specific IMC message types while letting others through. The operator
sees telemetry but can't send commands, or commands reach the vehicle
but telemetry disappears.

On a compromised relay node or a protocol-aware jammer, the attacker
inspects the IMC header and filters by message ID.


## How it works

IMC packets start with sync word `0x54FE` (little-endian), followed
by the 2-byte message ID (also little-endian). iptables can match
this byte pattern in the UDP payload.

Byte offsets in iptables INPUT/OUTPUT chains (no Ethernet header):
IP header (20) + UDP header (8) = 28 bytes before the IMC payload.
The 4-byte pattern `54 FE <mgid_lo> <mgid_hi>` starts at offset 28.

| Message | mgid | LE bytes | Hex pattern |
|---|---|---|---|
| PlanControl | 559 | 2F 02 | `\|54FE2F02\|` |
| EstimatedState | 350 | 5E 01 | `\|54FE5E01\|` |
| Heartbeat | 150 | 96 00 | `\|54FE9600\|` |


## Attack 1 — block commands to vehicle

Run on the vehicle VM (simulates a compromised relay or on-board
filter):

```bash
sudo iptables -A INPUT -i eth1 -p udp --dport 6002 \
  -m string --algo bm --hex-string "|54FE2F02|" --from 28 --to 32 -j DROP
```

Neptus sends PlanControl but DUNE never receives it. The operator
clicks "Start Plan" and nothing happens.


## Attack 2 — block telemetry from vehicle

Drop EstimatedState so shore loses situational awareness:

```bash
sudo iptables -A OUTPUT -o eth1 -p udp \
  -m string --algo bm --hex-string "|54FE5E01|" --from 28 --to 32 -j DROP
```

Neptus stops updating the vehicle position on the map, but commands
still reach the vehicle.


## Attack 3 — block heartbeat only

Trigger a timeout without affecting data flow:

```bash
sudo iptables -A OUTPUT -o eth1 -p udp \
  -m string --algo bm --hex-string "|54FE9600|" --from 28 --to 32 -j DROP
```

Neptus eventually marks the vehicle as lost, even though position
data keeps flowing.


## Attack 4 — block multiple types

Combine rules to create more complex scenarios:

```bash
sudo iptables -A OUTPUT -o eth1 -p udp \
  -m string --algo bm --hex-string "|54FE5E01|" --from 28 --to 32 -j DROP
sudo iptables -A OUTPUT -o eth1 -p udp \
  -m string --algo bm --hex-string "|54FE9600|" --from 28 --to 32 -j DROP
```

Shore loses both navigation and liveness. Vehicle keeps running
its mission.


## Observe

Wireshark on the Proxmox host bridge sees the full picture — traffic
leaves the vehicle but the filtered messages never arrive at shore
(or vice versa):

```bash
tshark -i vmbr1 -Y 'imc.mgid == 559' -T fields -e ip.src -e ip.dst
```

Check iptables counters to confirm drops:

```bash
sudo iptables -L -v -n | grep -A1 "string match"
```


## Cleanup

```bash
sudo iptables -F
```


## Detection

- Per-message-type rate monitoring: if EstimatedState drops from
  1/s to 0 while ServoPosition continues at 200/s, something is
  filtering
- Heartbeat timeout does not correlate with other message loss
  (normally all traffic stops together on a link failure)
- Compare expected vs. observed message type distribution
