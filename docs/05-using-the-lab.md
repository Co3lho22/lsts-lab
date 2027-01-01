# Step 5 — Using the lab

After `deploy.sh` finishes, the lab is running. This guide covers
day-to-day interaction: accessing VMs, running DUNE and Neptus,
capturing traffic, and common tasks.


## SSH into VMs

```bash
# shore
ssh -J proxmox lab@10.10.10.10
# vehicle-1
ssh -J proxmox lab@10.10.10.11
```

Or if you added SSH config entries (see `00-prerequisites.md`):

```bash
ssh shore-vm
ssh vehicle-1
```


## DUNE (vehicle VMs)

DUNE runs as a systemd service on each vehicle VM, configured as
`lauv-simulator-1` in simulation mode.

```bash
ssh vehicle-1

sudo systemctl status dune          # check if running
sudo systemctl start dune           # start DUNE
sudo systemctl stop dune            # stop DUNE
sudo systemctl restart dune         # restart after config changes

journalctl -u dune -f               # follow live logs
journalctl -u dune --since "5 min ago"  # recent logs
```

DUNE binaries and config live at `~/lsts/dune/`. The build
directory is `~/lsts/dune/build/`.

### Run DUNE manually (for debugging)

```bash
sudo systemctl stop dune
cd ~/lsts/dune/build
./dune -c lauv-simulator-1 -p Simulation
```

This runs DUNE in the foreground so you see all output directly.
`Ctrl+C` to stop.


## Neptus (shore VM)

Neptus is a Java Swing GUI — it needs a display server.

### Option A — X11 forwarding from laptop

Forward the Neptus window to your laptop's display. Standard `-X`
forwarding doesn't work through a jump host, so use `ProxyCommand`:

```bash
ssh -Y -o "ProxyCommand ssh -Y -W %h:%p proxmox" lab@10.10.10.10
cd ~/lsts/neptus
./gradlew run
```

The Neptus window opens on your laptop. Slower than a local desktop
but doesn't require the Proxmox web UI. `Ctrl+C` to stop.

### Option B — Proxmox console

Open `https://<tailscale-ip>:8006` in your browser. Select the
shore VM → Console. The noVNC session shows the XFCE desktop.
Open a terminal and run:

```bash
cd ~/lsts/neptus
./gradlew run
```

### Connect Neptus to a vehicle

1. Start DUNE on `vehicle-1` (if not already running)
2. Open Neptus on shore
3. Neptus auto-discovers vehicles via IMC Announce messages on the
   lab bridge — `lauv-simulator-1` should appear in the systems list
4. Click the vehicle to view telemetry, plan missions, send commands


## Wireshark

### On your laptop (recommended)

Capture on the Proxmox host bridge, sync to laptop, open locally:

```bash
ssh proxmox 'tcpdump -i vmbr1 -w /srv/lab-data/captures/session.pcap \
  udp port 6002 or udp portrange 30100-30104' &

# ... run your experiment ...

# stop capture and sync
ssh proxmox 'pkill -f "tcpdump -i vmbr1"'
rsync -av proxmox:/srv/lab-data/captures/ ~/lab-data/captures/
wireshark ~/lab-data/captures/session.pcap
```

Install the IMC dissector and filter buttons first (see `04-observe-imc.md`
section 4.6):

```bash
bash wireshark/install.sh
```

Set **View → Time Display Format → Time of Day** in Wireshark to see
wall-clock timestamps instead of relative seconds.

### On the shore VM

Open Wireshark from the shore VM desktop (via Proxmox console or
X11 forwarding). Capture on `eth1` (the labnet interface) with
filter `udp port 6002 or udp portrange 30100-30104`.


## Link profiles (vehicle VMs)

Simulate different communication links on vehicle VMs:

```bash
ssh vehicle-1

sudo link-profile eth1 acoustic    # 3s delay, 30% loss, 10kbit
sudo link-profile eth1 wifi        # 10ms delay, 2% loss, 50Mbit
sudo link-profile eth1 satellite   # 600ms delay, 5% loss, 128kbit
sudo link-profile eth1 ethernet    # no shaping
sudo link-profile eth1 clear       # remove all shaping
sudo link-profile eth1 status      # show current settings
```

Changes take effect immediately. Reset on reboot.


## Snapshots

Take a VM snapshot before experiments so you can revert to a clean
state. Via the Proxmox host:

```bash
ssh proxmox

qm snapshot 100 clean --description "Shore: post-deploy baseline"
qm snapshot 101 clean --description "Vehicle-1: post-deploy baseline"
```

Revert after an experiment:

```bash
qm rollback 100 clean
qm rollback 101 clean
```

Or use the Proxmox web UI: VM → Snapshots → Take Snapshot / Rollback.


## Typical experiment workflow

```
1. Take snapshots (if not done already)
2. ssh vehicle-1 → start or restart DUNE
3. ssh shore-vm  → start Neptus, connect to vehicle
4. Start a capture:
     ssh proxmox 'tcpdump -i vmbr1 -w /srv/lab-data/captures/exp-name.pcap'
5. Run the experiment
6. Observe Neptus behavior
7. Stop capture (Ctrl+C or pkill)
8. Sync captures to laptop:
     rsync -av proxmox:/srv/lab-data/captures/ ~/lab-data/captures/
9. Analyze in Wireshark with the IMC dissector
10. Revert VM snapshots to clean state
```


## Teardown

Destroy all VMs (data in `/srv/lab-data/` on the host is preserved):

```bash
cd scripts
./teardown.sh
```

Redeploy from scratch:

```bash
./deploy.sh
```
