# 07 — Sensor data manipulation

## Real-world threat

Unlike command injection (which changes what the vehicle *does*),
sensor manipulation changes what the vehicle *reports*. The vehicle
operates normally, but its published environmental data (depth,
temperature, salinity, water current) is false.

Relevant for:
- Scientific survey missions where the data is the product
- Navigation: spoofed water current estimates affect path planning
- Situational awareness: shore operator makes decisions based on
  wrong sensor readings


## Attack 1 — override depth (network injection)

Inject EstimatedState with a fake depth value. Run from shore VM
or Proxmox host:

```bash
cd adversarial/scripts
python3 inject.py --target 10.10.10.10:6002 --src 0x00D1 --rate 2 \
  estate --lat 41.1780 --lon -8.5981 --depth 50.0
```

Shore now shows the vehicle at 50m depth regardless of actual
position. If the attacker's rate exceeds the real EstimatedState
rate (~1/s), the fake depth dominates the display.


## Attack 2 — gradual depth drift

More realistic — depth changes slowly over time:

```bash
python3 inject.py --target 10.10.10.10:6002 --src 0x00D1 --rate 2 \
  estate --lat 41.1780 --lon -8.5981 --depth 5.0 --drift-rate 0.001
```

The displayed position drifts gradually. Harder to detect than a
sudden jump.


## Attack 3 — from the Proxmox host

The host's vmbr1 interface (10.10.10.1) is on the same bridge. No
VM needed:

```bash
python3 adversarial/scripts/inject.py \
  --target 10.10.10.10:6002 --src 0x00D1 --rate 2 \
  estate --lat 41.0 --lon -9.0 --depth 100.0
```

This simulates an attacker with an acoustic modem near the UUV,
injecting packets that everyone on the network receives.


## Attack 4 — DUNE config manipulation (compromised vehicle)

SSH into the vehicle and modify the simulator's output parameters.
This simulates physical sensor tampering (a modified pressure
sensor, biased GPS antenna):

```bash
ssh vehicle-1
sudo systemctl stop dune
vim ~/lsts/dune/etc/lauv-simulator-1/Simulation.ini
```

Change the simulated sensor offsets or noise parameters, then
restart:

```bash
sudo systemctl start dune
```

The vehicle now publishes sensor data that's internally consistent
(passes DUNE's own validation) but wrong. Harder to detect than
network injection because there's only one stream, not two.


## Attack 5 — LD_PRELOAD (rootkit preview)

A shared library loaded via LD_PRELOAD can intercept DUNE's system
calls and modify sensor values before they reach the network
transport. This is the bridge between network-level attacks and
kernel/userland rootkit research.

Trace DUNE's network calls to understand the injection point:

```bash
ssh vehicle-1
strace -e trace=sendto -p $(pgrep dune) 2>&1 | head -20
```

The actual LD_PRELOAD implementation belongs in rootkit-specific
research, not in this lab's adversarial directory. The concept:
hook `sendto()`, inspect the IMC header, modify specific message
payloads (e.g., depth field in EstimatedState), recompute CRC,
then call the real `sendto()`.


## Observe

Wireshark on the host bridge:

```
imc.mgid == 350
```

Compare the `depth` field between packets. With network injection,
you'll see doubled message rate from the same source address.
With config manipulation, the rate stays normal but values are
wrong.

For science data:

```
imc.mgid == 263 || imc.mgid == 270
```

Compare Temperature (263) and Salinity (270) values against the
simulation's known ground truth.

DUNE logs on the vehicle:

```bash
journalctl -u dune -f | grep -i 'estimated\|navigation'
```


## Detection

- Sensor value range checking (depth > max rated depth = invalid)
- Cross-sensor consistency (depth from pressure vs. DVL vs.
  estimated state)
- Statistical anomaly detection (sudden change in noise profile)
- Message rate monitoring (network injection doubles the rate)
- For config manipulation: file integrity monitoring on the
  vehicle (hash DUNE configs, alert on change)
