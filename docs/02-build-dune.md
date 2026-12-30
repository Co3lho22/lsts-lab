# Step 2 — Build and run DUNE in simulation mode

> **AI-generated guide — verify commands before running.** Build steps
> confirmed against the LSTS/dune wiki (Dec 2026). Check the wiki for
> updates: https://github.com/LSTS/dune/wiki
>
> This guide is now automated via `ansible/roles/dune/`. Use it as a
> reference for what the Ansible role does, or for manual builds.

All commands run inside a **vehicle VM** (`ssh lab@10.10.10.11`).


## 2.1 Install build dependencies

```bash
sudo apt update
sudo apt install -y cmake make g++ git
```

Optional (for IMC source regeneration and docs):

```bash
sudo apt install -y python3 python-is-python3 libxml2-utils doxygen
```


## 2.2 Clone DUNE

```bash
mkdir -p ~/lsts
cd ~/lsts
git clone https://github.com/LSTS/dune.git
```

The default branch is `master`.


## 2.3 Build DUNE

Out-of-source build (recommended):

```bash
mkdir -p ~/lsts/build
cd ~/lsts/build
cmake ../dune
make -j$(nproc)
```

This takes a few minutes. When done, you should have two executables:

```bash
ls -la ~/lsts/build/dune ~/lsts/build/dune-launcher
```


## 2.4 Run DUNE in simulation mode

```bash
cd ~/lsts/build
./dune -c lauv-simulator-1 -p Simulation
```

| Flag | Meaning |
|---|---|
| `-c lauv-simulator-1` | Configuration file (`etc/lauv-simulator-1.ini`) |
| `-p Simulation` | Simulation profile (uses simulated sensors/actuators) |

You should see DUNE start up and log task initialization. Look for lines
like:

```
[Simulators.VSIM] >> initializing
[Navigation.AUV.Navigation] >> initializing
[Control.AUV.Attitude] >> initializing
```

DUNE is now running a simulated LAUV. It publishes IMC messages on:
- **UDP 6002** — main IMC transport
- **Multicast 224.0.75.69:30100-30104** — announce messages

Press `Ctrl+C` to stop.


## 2.5 Explore the configuration

Look at what configuration was loaded:

```bash
cat ~/lsts/dune/etc/lauv-simulator-1.ini
```

This INI file defines which DUNE tasks run and their parameters. It
includes common config from `etc/common/` and `etc/auv/`.

List available configurations:

```bash
ls ~/lsts/dune/etc/*.ini | head -20
```

List available simulation configs:

```bash
grep -rl "Simulation" ~/lsts/dune/etc/ --include="*.ini" | head -10
```


## 2.6 Verify IMC is being published

While DUNE is running, in another terminal on sim-vm:

```bash
sudo apt install -y netcat-openbsd
```

Listen for IMC announce multicast:

```bash
sudo apt install -y socat
socat UDP4-RECVFROM:30100,ip-add-membership=224.0.75.69:0.0.0.0,fork - | xxd | head -50
```

You should see binary data — IMC announce messages. This confirms DUNE
is broadcasting.

For UDP 6002:

```bash
nc -u -l 6002 | xxd | head -20
```

If you see binary output, DUNE's IMC transport is working.


## 2.7 Snapshot

Take a snapshot with DUNE built and ready:

```bash
# From the host (not from inside the VM)
# Via Proxmox web UI: select vehicle-1 → Snapshots → Take Snapshot
# Or from the host CLI:
qm snapshot <vmid> dune-built --description "DUNE built and tested"
```


## 2.8 What to look for

Before moving to Neptus, spend some time reading DUNE's output:

- **Task names**: each `[TaskName]` in the logs is a DUNE task from
  `src/`. Cross-reference with the software analysis in
  `uuv/software/Software.md`.
- **IMC messages**: the log shows which messages are being
  published/consumed.
- **Simulation profile**: compare `lauv-simulator-1.ini` with a
  hardware config like `lauv-noptilus-1.ini` to see what changes
  between simulation and real hardware.

Proceed to [03-build-neptus.md](03-build-neptus.md).
