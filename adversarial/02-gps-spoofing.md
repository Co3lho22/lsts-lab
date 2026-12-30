# 02 — GPS spoofing

## Real-world threat

GPS spoofing feeds a false position to the vehicle's navigation
system. Iran's capture of a US RQ-170 drone (2011) is the
canonical example — the drone was reportedly spoofed into landing
at an Iranian airfield instead of its home base.

For maritime UxVs: spoof GPS to redirect a surface vehicle into
hostile waters, shipping lanes, or onto rocks. DUNE's GPS task
accepts GpsFix messages (mgid 253) from any network source with
no authentication.


## Prerequisites

Find the vehicle's IMC address:

```bash
tshark -i vmbr1 -Y 'imc.mgid == 150' -T fields -e imc.src -c 5
```

The address is a hex value like `0x00D1`. Use it as `--src` below.

Copy the scripts to wherever you're attacking from:

```bash
scp -r adversarial/scripts/ shore-vm:~/
```


## Simulate

### Instant position jump

Send GpsFix messages claiming the vehicle is in Lisbon:

```bash
python3 scripts/inject.py --target 10.10.10.11:6002 --src 0x00D1 \
    --rate 4 gpsfix --lat 38.7223 --lon -9.1393
```

The vehicle's EKF receives conflicting GPS fixes. A sudden jump
like this may be rejected as an outlier by the navigation filter.

### Gradual drift

Shift the reported position slowly — harder to detect:

```bash
python3 scripts/inject.py --target 10.10.10.11:6002 --src 0x00D1 \
    --rate 4 gpsfix --lat 41.1780 --lon -8.5981 --drift-rate 0.0001
```

The position drifts south at ~0.0001 deg/s (~11 m/s). The EKF is
more likely to accept gradual changes that look like normal vehicle
movement.

### From the Proxmox host

The host's vmbr1 interface (10.10.10.1) can send directly to any
VM on labnet — zero footprint on any VM:

```bash
python3 adversarial/scripts/inject.py \
    --target 10.10.10.11:6002 --src 0x00D1 \
    --rate 4 gpsfix --lat 0.0 --lon 0.0
```

### High-rate flood

Overwhelm the real GPS signal with volume:

```bash
python3 scripts/inject.py --target 10.10.10.11:6002 --src 0x00D1 \
    --rate 50 gpsfix --lat 38.7223 --lon -9.1393
```

Real GpsFix comes at ~0.5 Hz. A 50 Hz flood means 99% of received
fixes are fake.


## Observe

- **Wireshark**: filter `imc.mgid == 253` — two streams of GpsFix
  with different positions but the same source IMC address.
- **Neptus**: vehicle position on the map jumps or drifts depending
  on the attack variant.
- **DUNE logs**: `journalctl -u dune -f | grep -i gps` — the
  navigation filter may log warnings about fix inconsistencies.

### What happens on a real vehicle

DUNE's Extended Kalman Filter fuses GPS with IMU and DVL. A sudden
jump is typically rejected. Gradual drift is harder to catch. When
submerged, GPS is off entirely (no signal underwater) so this
attack only works at the surface.


## Detection

- GPS consistency checks: velocity implies position change — if
  position jumps 100 km but speed was 2 m/s, the fix is bogus
- Multi-sensor fusion: compare GPS against IMU dead-reckoning
  and DVL bottom-tracking
- GPS fix quality metrics: spoofed signals often show suspiciously
  perfect HDOP/satellite counts
- Source address validation: GpsFix should only come from the
  vehicle's own GPS entity, not from the network
