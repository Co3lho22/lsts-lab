# IMC Wireshark display filters

Quick reference for filtering IMC traffic in Wireshark using
the lab's `imc.lua` dissector.


## Header fields

| Filter | Type | Description |
|---|---|---|
| `imc.sync` | uint16 hex | Sync word (always `0xFE54`) |
| `imc.mgid` | uint16 | Message ID |
| `imc.size` | uint16 | Payload size in bytes |
| `imc.timestamp` | double | Seconds since epoch |
| `imc.src` | uint16 hex | Source IMC address |
| `imc.src_ent` | uint8 | Source entity (DUNE task) |
| `imc.dst` | uint16 hex | Destination IMC address |
| `imc.dst_ent` | uint8 | Destination entity |
| `imc.crc` | uint16 hex | CRC-16 |

Payload fields use `imc.<MessageName>.<field>`, e.g.
`imc.EstimatedState.depth`.


## Filter by message type

    imc.mgid == 150          Heartbeat
    imc.mgid == 151          Announce
    imc.mgid == 253          GpsFix
    imc.mgid == 350          EstimatedState
    imc.mgid == 559          PlanControl
    imc.mgid == 558          PlanControlState
    imc.mgid == 556          PlanDB
    imc.mgid == 901          VehicleState
    imc.mgid == 500          FuelLevel
    imc.mgid == 50           SimulatedState
    imc.mgid == 450          Goto
    imc.mgid == 491          ManeuverControlState
    imc.mgid == 406          PathControlState


## Filter by system

    imc.src == 0x00D1        From lauv-simulator-1
    imc.dst == 0x00D1        To lauv-simulator-1
    imc.src >= 0x4000        From any CCU (Neptus)
    imc.src < 0x4000         From any vehicle


## Filter by entity

    imc.src_ent == 255       No specific entity (broadcast)
    imc.src_ent == 52        Navigation task (typical)
    imc.src_ent == 63        GPS task (typical)

Entity IDs vary per vehicle config. Run `recon.py` on a capture
to get the exact mapping for your setup.


## Common combinations

### See only vehicle navigation state
    imc.mgid == 350 && imc.src == 0x00D1

### See only what Neptus sends to the vehicle
    imc.src >= 0x4000 && imc.dst == 0x00D1

### Plan-related traffic (commands + feedback)
    imc.mgid == 559 || imc.mgid == 558 || imc.mgid == 556

### Everything except heartbeats (reduce noise)
    imc.mgid != 150

### GPS data from a specific entity
    imc.mgid == 253 && imc.src_ent == 63

### Spot potential spoofing: EstimatedState from unexpected source
    imc.mgid == 350 && imc.src != 0x00D1

### All command messages to the vehicle
    imc.dst == 0x00D1 && (imc.mgid == 559 || imc.mgid == 450)

### Compare navigation vs ground truth (simulation)
    imc.mgid == 350 || imc.mgid == 50


## Adversarial analysis

### Traffic from unknown sources (not vehicle, not Neptus)
    imc.src != 0x00D1 && imc.src < 0x4000 && imc.mgid != 151

### PlanControl from non-CCU (command injection)
    imc.mgid == 559 && imc.src < 0x4000

### Duplicate Announce (rogue system announcement)
    imc.mgid == 151 && imc.src == 0x00D1

### GpsFix injection (GPS spoofing)
    imc.mgid == 253 && imc.src != 0x00D1


## tshark one-liners

Extract vehicle IMC addresses from a capture:

    tshark -r capture.pcap -Y 'imc.mgid == 151' \
      -T fields -e imc.src -c 5

Export EstimatedState timestamps and depth:

    tshark -r capture.pcap -Y 'imc.mgid == 350' \
      -T fields -e imc.timestamp -e imc.EstimatedState.lat \
      -e imc.EstimatedState.lon -e imc.EstimatedState.depth

Count messages per type:

    tshark -r capture.pcap -Y 'imc' \
      -T fields -e imc.mgid | sort | uniq -c | sort -rn
