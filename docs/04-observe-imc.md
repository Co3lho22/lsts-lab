# Step 4 — Observe IMC traffic

> **AI-generated guide — verify commands before running.** No official
> IMC Wireshark dissector exists. The approaches below use raw packet
> capture and Python-based IMC decoding.
>
> Wireshark and tcpdump are installed on the shore VM via
> `ansible/roles/wireshark/`. This guide covers how to use them.

The goal: passively capture and understand IMC message flow between DUNE
and Neptus. Learn message types, structure, addressing, and what is (and
is not) protected.

Best tap point: on the **Proxmox host**, capture on the lab bridge to
see ALL inter-VM traffic without being visible to any VM:

```bash
tcpdump -i vmbr1 -w /tmp/lab-capture.pcap
```

Or capture from the **shore VM** using Wireshark on the labnet interface.


## 4.1 IMC Wireshark dissector

Unlike MAVLink (which has a built-in Wireshark dissector), **no official
Wireshark dissector exists for IMC** — not in the LSTS/imc repo, not in
any of the binding libraries. This is itself a data point about the
ecosystem's security maturity.

This lab includes a generated Lua dissector (see [section 4.6](#46-wireshark-imc-dissector)).
Install it before capturing traffic — it makes IMC analysis vastly easier
than raw hex decoding.


## 4.2 Raw packet capture with tcpdump

### Option A — capture on the Proxmox host (recommended)

The host bridge sees ALL traffic between ALL VMs. Best for full
network visibility.

```bash
ssh proxmox 'tcpdump -i vmbr1 -w /srv/lab-data/captures/imc-capture.pcap \
  udp port 6002 or udp portrange 30100-30104'
```

Let it run while DUNE and Neptus are active, then `Ctrl+C`.

Sync to your laptop and open in Wireshark:

```bash
rsync proxmox:/srv/lab-data/captures/ ~/lab-data/captures/
wireshark ~/lab-data/captures/imc-capture.pcap
```

### Option B — Wireshark on the shore VM

Open the Proxmox web UI (`https://<tailscale-ip>:8006`), select the
shore VM, click Console. You get a desktop with Wireshark installed.

Start Wireshark, select the labnet interface, apply capture filter:

```
udp port 6002 or udp portrange 30100-30104
```

This shows traffic in real time from the operator's perspective.

### Option C — capture on a vehicle VM

SSH into a vehicle VM and capture its own traffic:

```bash
ssh -J root@<proxmox-tailscale-ip> lab@10.10.10.11
sudo tcpdump -i eth1 -w /tmp/vehicle-capture.pcap \
  'udp port 6002 or udp portrange 30100-30104'
```

Copy the pcap to persistent storage before destroying the VM:

```bash
scp /tmp/vehicle-capture.pcap 10.10.10.1:/srv/lab-data/captures/
```


## 4.3 IMC message header (decode manually)

Every IMC message starts with a 20-byte header. Use this to decode the
raw bytes in Wireshark:

```
Offset  Size  Field           Notes
0       2     sync            0xFE54 (little-endian: 54 FE)
2       2     mgid            message id (which IMC message type)
4       2     size            payload size in bytes
6       8     timestamp       seconds since Unix epoch (double)
14      2     src             source IMC address (uint16)
16      1     src_ent         source entity id (uint8)
17      2     dst             destination IMC address (uint16)
19      1     dst_ent         destination entity id (uint8)
                              ... payload (size bytes) starting at offset 20 ...
                              2 bytes CRC-16 at end
```

Key message IDs to look for (from IMC.xml):

| mgid | Message | What it carries |
|---|---|---|
| 350 | EstimatedState | Vehicle position, velocity, attitude |
| 351 | EstimatedStreamVelocity | Water current estimate |
| 353 | NavigationUncertainty | Navigation error bounds |
| 250 | GpsFix | Raw GPS data |
| 254 | EulerAngles | Roll, pitch, yaw |
| 450 | Goto | Go to waypoint command |
| 456 | Rows | Survey pattern command |
| 559 | PlanControl | Start/stop plan execution |
| 551 | PlanDB | Plan upload/download |


## 4.4 Python-based IMC decoding

Install imcpy (Python IMC bindings):

```bash
pip3 install imcpy
```

If imcpy is not available via pip, use the source:

```bash
git clone https://github.com/oysstu/imcpy.git
cd imcpy
pip3 install .
```

Simple IMC listener script:

```python
#!/usr/bin/env python3
import imcpy
from imcpy.udp import IMCProtocolUDP

node = IMCProtocolUDP(multicast_addr="224.0.75.69")
node.subscribe(imcpy.EstimatedState, lambda msg: print(
    f"EstimatedState: lat={msg.lat:.6f} lon={msg.lon:.6f} "
    f"depth={msg.depth:.1f} src={msg.src}"
))
node.subscribe(imcpy.Announce, lambda msg: print(
    f"Announce: sys_name={msg.sys_name} services={msg.services}"
))

try:
    node.run()
except KeyboardInterrupt:
    pass
```

Save as `~/lsts/imc-listener.py` and run while DUNE is active:

```bash
python3 ~/lsts/imc-listener.py
```

You should see `EstimatedState` messages with position and depth, and
`Announce` messages with the vehicle name and services.

**Note**: imcpy may need to match the IMC version DUNE uses. If messages
fail to parse, check the IMC version in DUNE's build output and in
imcpy's bundled IMC.xml.


## 4.5 What to observe

Spend time watching the traffic. These are the security-relevant
observations:

### Message structure
- Every field is plaintext (no encryption)
- CRC-16 is for error detection, not authentication
- Source address is a 16-bit integer — trivially spoofable
- No sequence numbers, no replay protection

### Announce messages (multicast)
- Broadcast to 224.0.75.69 every few seconds
- Contains: system name, system type, services list (IP:port)
- Anyone on the network sees every vehicle's name, type, IP address,
  and available services

### EstimatedState
- Published at high rate (~4-10 Hz)
- Contains full navigation state: lat, lon, depth, altitude, heading,
  velocity components, angular rates
- Key telemetry data — if modified, Neptus shows the wrong position

### PlanControl
- Commands to start/stop plans
- **No authentication** — anyone who can send UDP to port 6002 can
  start or stop a mission

### Traffic volume and timing
- Note the message rates, sizes, and patterns
- These become the baseline for future anomaly detection work


## 4.6 Wireshark IMC dissector

A Lua dissector for IMC is generated from the official LSTS/imc XML
definitions. It decodes headers, all 356 message types (payload fields,
enumerations), validates CRC-16, and resolves IMC addresses to vehicle
names.

### Generate (only needed to update for new IMC versions)

```bash
cd wireshark
python3 generate-dissector.py
```

Downloads `IMC.xml` and `IMC_Addresses.xml` from the LSTS/imc repo and
produces `imc.lua`.

### Install

The install script copies the dissector and pre-built display filter
buttons in one step:

```bash
bash wireshark/install.sh
```

This installs `imc.lua` to `~/.local/lib/wireshark/plugins/` and
filter buttons to `~/.config/wireshark/dfilter_buttons`. Restart
Wireshark after running it.

For the shore VM, copy the script over and run it there:

```bash
scp -r wireshark/ shore-vm:~/
ssh shore-vm 'bash ~/wireshark/install.sh'
```

### Fix the Time column

Wireshark defaults to showing relative time (seconds since capture
start). To see wall-clock timestamps:

**View → Time Display Format → Time of Day**

The IMC dissector also shows local time with millisecond precision
in the packet detail tree under the timestamp field.

### Filter buttons

After install, clickable buttons appear in the display filter toolbar:

| Button | Filter | Use for |
|---|---|---|
| EstimatedState | `imc.mgid == 350` | Vehicle navigation |
| PlanControl | `imc.mgid == 559` | Plan commands |
| No Heartbeat | `imc.mgid != 150` | Hide noise |
| Plan Traffic | `imc.mgid == 559 \|\| 558 \|\| 556` | All plan messages |
| From Vehicle | `imc.src < 0x4000` | Vehicle traffic |
| From CCU | `imc.src >= 0x4000` | Neptus traffic |
| Cmd Injection | `imc.mgid == 559 && imc.src < 0x4000` | PlanControl from non-CCU |
| GPS Spoof | `imc.mgid == 253 && imc.src != 0x00D1` | GpsFix from unexpected source |

Full filter reference with tshark one-liners: `wireshark/filters.md`

### Display filters

| Filter | Shows |
|---|---|
| `imc` | All IMC traffic |
| `imc.mgid == 350` | Only EstimatedState messages |
| `imc.src == 0x00D1` | Traffic from lauv-simulator-1 |
| `imc.EstimatedState.lat` | Packets containing latitude |
| `imc.EstimatedState.depth > 10` | Depth greater than 10m |


## 4.7 Snapshot

Via Proxmox web UI: select the VM → Snapshots → Take Snapshot.

Or from the Proxmox host CLI:

```bash
qm snapshot <vmid> imc-observed --description "DUNE + Neptus + IMC tooling"
```
