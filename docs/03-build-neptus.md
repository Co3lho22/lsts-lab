# Step 3 — Build and run Neptus

> **AI-generated guide — verify commands before running.** Build steps
> confirmed against the LSTS/neptus repo (Dec 2026). Check the repo
> for updates: https://github.com/LSTS/neptus
>
> This guide is now automated via `ansible/roles/neptus/`. Use it as a
> reference for what the Ansible role does, or for manual builds.

Neptus is the ground control station (GCS). It connects to DUNE over
IMC, lets you plan missions, monitor the vehicle, and review telemetry.

Neptus runs on the **shore VM** (10.10.10.10) — not on the Proxmox host.
This keeps the host clean and contains any Neptus vulnerabilities
inside a disposable VM.


## 3.1 Install JDK

Neptus needs JDK 11+. Tested with 11 and 21 (Eclipse Temurin).

```bash
sudo apt install -y openjdk-17-jdk
java -version
javac -version
```


## 3.2 Clone Neptus

```bash
mkdir -p ~/lsts
cd ~/lsts
git clone https://github.com/LSTS/neptus.git
cd neptus
```

The default branch is `develop`.


## 3.3 Build Neptus

```bash
./gradlew clean
./gradlew
```

The first build downloads Gradle and all dependencies — this takes
several minutes and needs internet access. Subsequent builds are faster.

The `./gradlew` command (no arguments) runs the default tasks:
`buildJars` and `buildBundleJars`.


## 3.4 Run Neptus

```bash
./gradlew run
```

This starts Neptus with the default "auv" console. A GUI window opens.

JVM defaults: `-Xms48m -Xmx4g`, G1GC. If you need more memory or
hi-dpi scaling, create a file `neptus.vmoptions`:

```
-Xmx4g
-Dsun.java2d.uiScale=2.0
```


## 3.5 Connect Neptus to DUNE

With DUNE running on a vehicle VM (`./dune -c lauv-simulator-1 -p Simulation`):

1. Neptus should **auto-discover** the simulated vehicle via IMC
   announce messages on multicast 224.0.75.69:30100.
2. The vehicle appears in the Neptus console as `lauv-simulator-1`.
3. Click on it to see telemetry (position, heading, speed, depth).

If auto-discovery doesn't work (multicast not crossing the bridge):

- Manually add the vehicle in Neptus: set the IMC address and
  port (10.10.10.11:6002).


## 3.6 Plan and execute a mission

1. In the Neptus Map view, right-click to create a waypoint or draw
   a survey pattern (Rows, FollowPath).
2. Upload the plan to the simulated vehicle.
3. Start the plan execution.
4. Watch the simulated LAUV execute the mission in the Neptus console.
5. Monitor the telemetry: `EstimatedState` (position, velocity),
   depth, heading.

This is the full operator experience — the same workflow used with
real LAUVs, but against a simulated vehicle.


## 3.7 Snapshot

```bash
# Via Proxmox web UI or CLI:
qm snapshot <vmid> neptus-built --description "Neptus built and ready"
```


## 3.8 What to look for

- **IMC message flow**: which messages does Neptus send to DUNE? Which
  does it receive? The Neptus message inspector shows this.
- **Vehicle discovery**: how does Neptus find DUNE? Multicast announce.
  What information does the announce leak? (System name, services,
  entity list.)
- **Plan execution**: what IMC messages control mission start/stop?
  `PlanControl`, `PlanDB`.
- **Trust assumption**: does Neptus validate any data from DUNE, or
  does it trust and display whatever the vehicle reports?

Proceed to [04-observe-imc.md](04-observe-imc.md).
