# Step 1 — Proxmox host setup

One-time installation of Proxmox VE and Tailscale on the FEUP
desktop. After this, follow [00-prerequisites.md](00-prerequisites.md)
for everything else before deploying.


## 1.1 Install Proxmox VE

Download the Proxmox VE ISO from https://www.proxmox.com/en/downloads
and write it to a USB stick:

```bash
dd if=proxmox-ve_*.iso of=/dev/sdX bs=1M status=progress
```

Boot the FEUP desktop from the USB stick and follow the installer:
- Target disk: select the main SSD
- Country/timezone: Portugal
- Password: set a strong root password
- Network: configure the management interface (office network, DHCP or static)
- Hostname: `pve.local` (or similar)

After install, the web UI is at `https://<host-ip>:8006`.


## 1.2 Install Tailscale

SSH into the Proxmox host and install Tailscale for remote access:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
tailscale up --ssh
```

After authenticating, the host is reachable from the laptop via its
Tailscale IP. The Proxmox web UI becomes accessible at
`https://<tailscale-ip>:8006` from anywhere.


## Next

Follow [00-prerequisites.md](00-prerequisites.md) — it covers
everything on the laptop and Proxmox host before running `deploy.sh`.
