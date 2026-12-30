# 03 — Navigation spoofing

## Real-world threat

Unlike GPS spoofing (which targets the vehicle's own navigation),
navigation spoofing targets the shore operator's situational
awareness. The attacker injects fake EstimatedState messages
(mgid 350) to Neptus, making it display the vehicle at a wrong
position. The real vehicle continues its mission normally.

Neptus plots the vehicle's position directly from EstimatedState.
No authentication, no cross-checking against other sensors. If the
attacker's EstimatedState arrives at a higher rate than the
vehicle's real output (~1 Hz), the fake position dominates the
display.

This is the attack demonstrated by Solnor et al. (2022, JFR) in
real-world field experiments with LAUV vehicles.


## Prerequisites

Find the vehicle's IMC address:

```bash
tshark -i vmbr1 -Y 'imc.mgid == 150' -T fields -e imc.src -c 5
```

Copy the scripts to your attack host:

```bash
scp -r adversarial/scripts/ shore-vm:~/
```


## Simulate

### Ghost vehicle at a fake position

From the shore VM or Proxmox host, send EstimatedState claiming
the vehicle is 100 km away from its real position:

```bash
python3 scripts/inject.py --target 10.10.10.10:6002 --src 0x00D1 \
    --src-ent 52 --rate 4 estate --lat 38.7223 --lon -9.1393 --depth 10.0
```

`--src-ent 52` matches the vehicle's real Navigation entity. Neptus
receives two streams of EstimatedState from the same source. At
4 Hz (vs. the vehicle's real ~1 Hz), the fake position dominates.
The operator sees the vehicle in Lisbon instead of Porto.

### Gradual position drift

Slowly move the displayed position away from the real one:

```bash
python3 scripts/inject.py --target 10.10.10.10:6002 --src 0x00D1 \
    --rate 4 estate --lat 41.1780 --lon -8.5981 --drift-rate 0.00005
```

The operator sees the vehicle drifting south. At 0.00005 deg/s
(~5 m/s), the drift is fast enough to notice but could be mistaken
for a current or navigation error.

### Depth spoofing

Change only the depth. The operator thinks the vehicle is deeper
than it is (or surfaced when it's submerged):

```bash
python3 scripts/inject.py --target 10.10.10.10:6002 --src 0x00D1 \
    --rate 4 estate --lat 41.1780 --lon -8.5981 --depth 50.0
```

Useful for hiding that the vehicle has surfaced (exposed to visual
detection) or for triggering false depth alarms.

### From the Proxmox host

```bash
python3 adversarial/scripts/inject.py \
    --target 10.10.10.10:6002 --src 0x00D1 \
    --rate 4 estate --lat 38.7223 --lon -9.1393 --depth 5.0
```


## Observe

- **Neptus**: vehicle position on the map shows the fake location.
  If the attacker rate is lower than the vehicle's, the display
  flickers between real and fake positions.
- **Wireshark on host**: filter `imc.mgid == 350` — the message
  rate doubles (real + spoofed). Two distinct position streams from
  the same source address.
- **DUNE logs**: unaffected. The vehicle doesn't know its telemetry
  is being spoofed downstream.


## Key difference from GPS spoofing

| | GPS spoofing (02) | Nav spoofing (03) |
|---|---|---|
| Target | Vehicle's EKF | Shore's display |
| Victim | Vehicle navigates wrong | Operator sees wrong position |
| Sends to | Vehicle (10.10.10.11) | Shore (10.10.10.10) |
| Message | GpsFix (253) | EstimatedState (350) |
| Vehicle behavior | Altered | Unchanged |


## Detection

- EstimatedState rate anomaly: expected ~1 Hz, seeing ~5 Hz means
  someone is injecting
- Position continuity: if EstimatedState jumps 100 km between two
  consecutive messages, one of them is fake
- Cross-reference against raw sensor data: compare EstimatedState
  position with GpsFix, DVL, and IMU data
- Source IP validation: legitimate EstimatedState comes from the
  vehicle's IP (10.10.10.11), not from shore or the host
