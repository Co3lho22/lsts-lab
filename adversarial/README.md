# Adversarial scenarios

Simulation-only attack scenarios for IMC-based UxV systems. Each
scenario pairs an offensive technique with detection guidance.
Everything runs inside the lab VMs, nothing leaves the isolated
network.

IMC was designed for reliability on constrained links, not security.
The protocol has no encryption, no authentication, no replay
protection, and no integrity beyond CRC-16 (error detection, not
tamper resistance). Source addresses are 16-bit integers that any
network participant can claim.


## IMC protocol reference

Official specification: https://www.lsts.pt/docs/imc/master/

Wire format details: https://www.lsts.pt/docs/imc/master/Message%20Format.html

Message definitions (XML): https://github.com/LSTS/imc (`IMC.xml`)

### Packet structure

```
[ Header (20 bytes) ][ Payload (variable) ][ CRC-16 (2 bytes) ]
```

### Header layout

| Offset | Field | Type | Size | Notes |
|--------|-------|------|------|-------|
| 0 | Sync | uint16 | 2 | `0xFE54` in sender byte order. LE on wire: `54 FE` |
| 2 | Message ID | uint16 | 2 | Little-endian |
| 4 | Payload size | uint16 | 2 | Excludes header and CRC |
| 6 | Timestamp | fp64 | 8 | Seconds since epoch (IEEE 754) |
| 14 | Source address | uint16 | 2 | IMC system ID |
| 16 | Source entity | uint8 | 1 | Task/module within the source |
| 17 | Dest address | uint16 | 2 | IMC system ID |
| 19 | Dest entity | uint8 | 1 | Task/module at destination |

CRC-16-IBM (polynomial `0x8005`) covers header + payload.

### Variable-length field serialization

| Type | Encoding |
|------|----------|
| plaintext | uint16 length + UTF-8 bytes |
| rawdata | uint16 length + raw bytes |
| message | uint16 message ID + serialized payload (ID `0xFFFF` = null) |
| message-list | uint16 count + serialized messages |


## Attack surface summary

| Property | IMC behavior | Consequence |
|---|---|---|
| Transport | Plaintext UDP | Anyone on the link reads everything |
| Authentication | None | Any node can send any message as any source |
| Integrity | CRC-16 | Detects bit errors, not tampering |
| Replay protection | None | Captured packets are valid indefinitely |
| Discovery | Broadcast Announce | Network topology is public |
| Commands | Fire-and-forget | PlanControl has no handshake or session |

On real RF/acoustic links, the physical medium is broadcast. All
traffic (including "unicast" packets) is receivable by any device
in range.


## Prerequisites

Before running any scenario:

1. Lab is deployed and running (DUNE active, Neptus connected)
2. Start a capture on the Proxmox host:
   ```bash
   ssh proxmox 'tcpdump -i vmbr1 -w /srv/lab-data/captures/attack.pcap udp port 6002' &
   ```
3. Take VM snapshots (revert after each experiment):
   ```bash
   ssh proxmox 'qm snapshot 100 pre-attack && qm snapshot 101 pre-attack'
   ```

### Find the vehicle's IMC address

```bash
tshark -r capture.pcap -Y 'imc.mgid == 151' -T fields -e imc.src -c 5
```

Or check the address table in `wireshark/IMC_Addresses.xml`.
The lab vehicle `lauv-simulator-1` is typically `0x00D1`.


## Where to run attacks from

| Host | IP | Best for |
|---|---|---|
| Shore VM | 10.10.10.10 | Most injection attacks (Python3 available) |
| Proxmox host | 10.10.10.1 | Passive capture, replay, zero footprint on VMs |
| Vehicle VM | 10.10.10.11 | Compromised vehicle scenarios, selective denial |
| Extra vehicle | 10.10.10.12+ | Dedicated attacker (set `vehicle_count = 2`) |

Copy scripts to the attack host:

```bash
scp -r adversarial/scripts/ shore-vm:~/
```


## Scripts

All scripts are standalone Python3 with no external dependencies.

**`scripts/imc.py`** — IMC packet builder. Constructs valid packets
with correct headers and CRC-16. Importable as a library.

**`scripts/inject.py`** — CLI to inject crafted IMC messages:

```bash
python3 inject.py --target HOST:PORT --src 0xADDR [--src-ent ID] [--rate HZ] [--count N] COMMAND [OPTIONS]
```

Commands: `heartbeat`, `gpsfix`, `estate`, `plancontrol`, `goto`, `announce`.
Use `--src-ent` to match a specific DUNE entity (e.g., 52 for Navigation, 63 for GPS).

**`scripts/recon.py`** — Extract traffic summary from a pcap. Systems,
message types, entity IDs, plan names, and ready-to-paste attack
commands:

```bash
python3 recon.py CAPTURE.pcap
python3 recon.py CAPTURE.pcap -o summary.txt
```

Run this first. It tells you everything you need for the attack
scripts: IMC addresses, IPs, ports, entity IDs, active plans.

**`scripts/replay.py`** — Read a pcap and replay IMC packets:

```bash
python3 replay.py CAPTURE.pcap --target HOST:PORT [--mgid ID] [--speed 2.0] [--update-timestamps]
```


## Workflow

1. Capture traffic: `tcpdump -i vmbr1 -w capture.pcap udp port 6002`
2. Run a mission from Neptus (move the vehicle around)
3. Stop capture, rsync to your machine
4. Run `recon.py capture.pcap` to get the summary
5. Use the cheat sheet commands to run attack scenarios
6. Open the pcap in Wireshark for deep analysis


## Scenarios

| # | Scenario | Difficulty | Vector |
|---|---|---|---|
| [01](01-jamming.md) | Jamming / link denial | Simple | tc/netem, iptables |
| [02](02-gps-spoofing.md) | GPS spoofing | Moderate | Fake GpsFix injection |
| [03](03-nav-spoofing.md) | Navigation deception | Moderate | Fake EstimatedState to shore |
| [04](04-command-injection.md) | Command injection | Moderate | PlanControl from attacker |
| [05](05-selective-denial.md) | Selective message denial | Moderate | iptables protocol-aware filtering |
| [06](06-replay.md) | Replay attack | Simple | Captured packet retransmission |
| [07](07-sensor-manipulation.md) | Sensor data manipulation | Advanced | Network injection + on-vehicle |


## After each experiment

1. Stop the capture: `ssh proxmox 'pkill -f "tcpdump -i vmbr1"'`
2. Sync captures: `rsync -av proxmox:/srv/lab-data/captures/ ~/lab-data/captures/`
3. Revert VMs: `ssh proxmox 'qm rollback 100 pre-attack && qm rollback 101 pre-attack'`
4. Analyze in Wireshark with the IMC dissector
