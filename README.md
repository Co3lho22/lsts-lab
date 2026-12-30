# lsts-lab

Simulation-only lab for [LSTS](https://github.com/LSTS) software
(DUNE + Neptus) on a Proxmox hypervisor. One command deploys
everything: VMs, networking, DUNE, Neptus, Wireshark, link
simulation. Tear it down and redeploy in minutes.

Built for security research on UxV systems. A replicable baseline
to test, break, and study the software in a controlled environment.
Also useful for development, integration testing, or anyone who
wants to run DUNE/Neptus without real vehicles.


## What you get

| VM | Software | IP (labnet) |
|---|---|---|
| **shore** | Neptus, Wireshark, XFCE desktop | 10.10.10.10 |
| **vehicle-1** | DUNE (lauv-simulator-1, simulation mode) | 10.10.10.11 |
| **vehicle-N** | DUNE (additional vehicles, configurable) | 10.10.10.1N |

All VMs run Debian 12. IMC traffic flows over an isolated bridge
(`vmbr1`, 10.10.10.0/24), same multicast topology as a real
vehicle network.

Also includes:
- **IMC Wireshark dissector** that decodes all 356 message types,
  generated from the official [IMC.xml](https://github.com/LSTS/imc)
- **Link simulation** with tc/netem profiles for ethernet, wifi,
  acoustic (3s delay, 30% loss), and satellite channels
- **Traffic capture** on the host bridge to see all inter-VM
  IMC traffic
- **Adversarial scenarios** with attack scripts for spoofing,
  command injection, replay, and more (see the
  [IMC protocol spec](https://www.lsts.pt/docs/imc/master/)
  for the wire format these scripts target)


## Architecture

```
┌──────────────────────────────────────────────────────────┐
│          Proxmox VE host                                  │
│          Tailscale → laptop (web UI + SSH)                │
│                                                           │
│  ┌─────────────────────────────────────────────────────┐  │
│  │  vmbr1 — labnet (10.10.10.0/24, isolated)           │  │
│  │                                                      │  │
│  │  ┌──────────────┐  ┌─────────────┐  ┌────────────┐  │  │
│  │  │  shore       │  │  vehicle-1  │  │  vehicle-N │  │  │
│  │  │  10.10.10.10 │  │  .11        │  │  .1N       │  │  │
│  │  │  Neptus      │◄►│  DUNE (SITL)│◄►│  DUNE      │  │  │
│  │  │  Wireshark   │  │             │  │            │  │  │
│  │  └──────────────┘  └─────────────┘  └────────────┘  │  │
│  └─────────────────────────────────────────────────────┘  │
│                                                           │
│  vmbr0 — management bridge (internet for setup)           │
└──────────────────────────────────────────────────────────┘
```


## Quick start

1. Install Proxmox VE on a machine ([docs/01-proxmox-host-setup.md](docs/01-proxmox-host-setup.md))
2. Follow the pre-deploy checklist ([docs/00-prerequisites.md](docs/00-prerequisites.md))
3. Run `./scripts/deploy.sh`
4. SSH into VMs and start working ([docs/05-using-the-lab.md](docs/05-using-the-lab.md))


## Requirements

**Laptop** (or wherever you run Terraform/Ansible from):
- Terraform >= 1.5
- Ansible
- jq
- SSH key pair + agent

**Proxmox host**:
- Proxmox VE (tested on 8.x)
- Tailscale for remote access
- API token for Terraform
- Two bridges: vmbr0 (management) + vmbr1 (labnet)


## Directory structure

```
lsts-lab/
├── docs/                              ← setup guides and reference
│   ├── 00-prerequisites.md
│   ├── 01-proxmox-host-setup.md
│   ├── 02-build-dune.md
│   ├── 03-build-neptus.md
│   ├── 04-observe-imc.md
│   └── 05-using-the-lab.md
├── terraform/                         ← VM provisioning
│   ├── main.tf
│   ├── variables.tf
│   ├── shore.tf
│   ├── vehicle.tf
│   ├── outputs.tf
│   └── terraform.tfvars.example
├── ansible/                           ← VM configuration
│   ├── site.yml
│   ├── inventory.yml.tftpl
│   ├── group_vars/all.yml
│   └── roles/
│       ├── common/
│       ├── dune/
│       ├── neptus/
│       ├── wireshark/
│       └── link-profiles/
├── cloud-init/                        ← VM bootstrap templates
│   ├── shore.yml.tftpl
│   └── vehicle.yml.tftpl
├── adversarial/                       ← attack scenarios and scripts
│   ├── 01-jamming.md ... 07-sensor-manipulation.md
│   └── scripts/
├── wireshark/                         ← IMC protocol dissector
│   ├── generate-dissector.py
│   └── imc.lua (generated)
└── scripts/
    ├── deploy.sh
    └── teardown.sh
```


## Multi-vehicle

```hcl
# terraform.tfvars
vehicle_count = 3
```

```bash
./scripts/deploy.sh
```

Each vehicle gets its own DUNE config and IMC address.


## License

MIT
