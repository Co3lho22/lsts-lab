# Step 0 — Prerequisites

Everything you need on your laptop and on the Proxmox host before
running `./scripts/deploy.sh`. Assumes Proxmox VE is installed and
reachable via Tailscale SSH.


## Laptop

### Required packages

Install `terraform`, `ansible`, and `jq` with your package manager.

Arch Linux:
```bash
sudo pacman -S terraform ansible jq
```

Ubuntu/Debian:
```bash
sudo apt install ansible jq
# Terraform: follow https://developer.hashicorp.com/terraform/install
```

- **terraform** — provisions the VMs on Proxmox
- **ansible** — configures the VMs after creation (installs DUNE, Neptus, etc.)
- **jq** — used by `deploy.sh` to parse Terraform outputs

### SSH key pair

You need an SSH key pair that can authenticate to the Proxmox host
as root. If you already have one (check with `ssh root@<proxmox-ip>`),
use that. If not:

```bash
ssh-keygen -t ed25519 -C "$(whoami)@$(hostname)"
```

You'll paste the public key contents into `terraform.tfvars` later.

### SSH agent (required by Terraform)

You can SSH into Proxmox manually just fine — Tailscale SSH or key
auth, it works. But the Terraform bpg/proxmox provider doesn't use
your SSH config or Tailscale. When it provisions VMs, it SSHes into
the Proxmox host directly (to upload disk images, run qemu commands)
and it authenticates via `ssh-agent` — that's the `ssh { agent = true }`
block in `main.tf`. Without an agent running, `terraform apply` fails
even though manual SSH works.

Before running deploy, make sure your agent has the key that
authenticates to Proxmox:

```bash
ssh-add -l
```

If it lists your Proxmox key, you're good. If it says "Could not
open a connection to your authentication agent" or the key is missing:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/<your-proxmox-key>
```

If you use a desktop environment, `gnome-keyring` or `kwallet`
typically handle this automatically.

### Verify SSH to Proxmox

```bash
ssh root@<proxmox-tailscale-ip> hostname
```

Should print the Proxmox hostname. If this doesn't work, nothing
else will — fix it first.

### Optional packages

```bash
sudo pacman -S wireshark-qt virt-viewer
```

- **wireshark-qt** — open pcap files from experiments on your laptop
- **virt-viewer** — SPICE client for the shore VM desktop (better than
  the noVNC console in the Proxmox web UI)


## Proxmox host

SSH into the Proxmox host for these steps:

```bash
ssh root@<proxmox-tailscale-ip>
```

### 1. Create the lab network bridge (vmbr1)

Via the web UI (`https://<tailscale-ip>:8006`):

Datacenter → pve → Network → Create → Linux Bridge:
- Name: `vmbr1`
- IPv4/CIDR: `10.10.10.1/24`
- Autostart: yes
- Comment: `labnet — isolated lab traffic`

No gateway, no NAT, no DHCP. Click Apply Configuration.

Or via CLI:

```bash
cat >> /etc/network/interfaces <<'EOF'

auto vmbr1
iface vmbr1 inet static
    address 10.10.10.1/24
    bridge-ports none
    bridge-stp off
    bridge-fd 0
EOF

ifreload -a
```

Verify:

```bash
ip addr show vmbr1
```

Should show `10.10.10.1/24`.

### 2. Enable snippets on local storage

Terraform uploads cloud-init configs as snippets to the `local`
storage. By default, Proxmox only allows `iso` and `vztmpl` on
`local` — snippets is disabled. Without this, `terraform apply` will
fail with a content type error.

Via the web UI:

Datacenter → Storage → local → Edit → Content: add **Snippets**
to the allowed list (keep ISO Image and Container Template checked).

Or via CLI:

```bash
pvesm set local --content iso,vztmpl,snippets
```

Verify:

```bash
pvesm status
```

The `local` row should show `snippets` in its content types.

### 3. Create Terraform API token

Via the web UI:

Datacenter → Permissions → API Tokens → Add:
- User: `root@pam`
- Token ID: `terraform`
- Privilege Separation: **unchecked** (token inherits root privileges)

Copy the token value — shown only once. Format:
`root@pam!terraform=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`

### 4. Create the data directory

```bash
mkdir -p /srv/lab-data/{captures,experiments}
```

Experiment data (pcaps, logs) lives here, independent of VM
lifecycle. `terraform destroy` deletes VMs; this directory stays.

### 5. Verify standard SSH works (not just Tailscale SSH)

The Terraform provider SSHes into the Proxmox host as root using
standard SSH, not Tailscale SSH. From your laptop, confirm this works:

```bash
ssh -o ProxyCommand=none root@<proxmox-tailscale-ip> hostname
```

If it prints the hostname, you're good — your key is already in
`/root/.ssh/authorized_keys`. If it fails, copy your key over:

```bash
ssh-copy-id -i ~/.ssh/<your-proxmox-key>.pub root@<proxmox-tailscale-ip>
```


## Configure terraform.tfvars

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:

```hcl
# Proxmox API endpoint — use the Tailscale IP, NOT the office LAN IP
# (you're connecting from your laptop over Tailscale)
proxmox_endpoint = "https://<proxmox-tailscale-ip>:8006"

# API token from step 3 above — the full string including the secret
proxmox_api_token = "root@pam!terraform=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"

# Proxmox node name — usually "pve" unless you changed it during install
proxmox_node = "pve"

# Tailscale IP of the Proxmox host — used as SSH jump host for Ansible
proxmox_tailscale_ip = "100.x.x.x"

# Your SSH public key — the full line from your .pub file
# Cloud-init injects this into the VMs so you can SSH in
ssh_public_key = "ssh-ed25519 AAAA... user@laptop"

# VM login credentials
storage_pool = "local-lvm"
vm_user      = "lab"
vm_password  = "changeme"       # console fallback; SSH uses key auth

# VM sizing — defaults are fine for a laptop with 32 GB RAM
# Reduce if the Proxmox host has less RAM (minimum 2048 per VM)
shore_vcpus   = 4
shore_memory  = 4096
shore_disk_gb = 40

vehicle_count   = 1             # start with 1; increase later
vehicle_vcpus   = 4
vehicle_memory  = 4096
vehicle_disk_gb = 40
```

Where to find each value:

| Field | Where to get it |
|---|---|
| `proxmox_endpoint` | `https://<tailscale-ip>:8006` — the same URL you use for the web UI |
| `proxmox_api_token` | From step 3 above — you saved it, right? |
| `proxmox_node` | Web UI → Datacenter → left sidebar shows the node name |
| `proxmox_tailscale_ip` | `ssh root@<proxmox-ip> tailscale ip -4` |
| `ssh_public_key` | `cat ~/.ssh/<your-proxmox-key>.pub` on your laptop |


## Pre-flight checklist

Run through this before `./scripts/deploy.sh`:

**Laptop:**
- [ ] `terraform --version` prints >= 1.5
- [ ] `ansible --version` prints a version
- [ ] `jq --version` prints a version
- [ ] `ssh-add -l` lists your key
- [ ] `ssh root@<proxmox-tailscale-ip> hostname` works

**Proxmox host:**
- [ ] `ip addr show vmbr1` shows 10.10.10.1/24
- [ ] `pvesm status` shows snippets enabled on local storage
- [ ] API token created and saved
- [ ] `/srv/lab-data/` directory exists
- [ ] SSH public key in `/root/.ssh/authorized_keys`

**Configuration:**
- [ ] `terraform/terraform.tfvars` exists and is filled in
- [ ] `proxmox_endpoint` uses the Tailscale IP
- [ ] `ssh_public_key` is the full key line (not a path)


## SSH config (optional but recommended)

Add entries to `~/.ssh/config` so you can `ssh shore-vm` or
`ssh vehicle-1` without remembering the jump host and IPs:

```
Host proxmox
    HostName <proxmox-tailscale-ip>
    User root
    IdentityFile ~/.ssh/<your-proxmox-key>

Host shore-vm
    HostName 10.10.10.10
    User lab
    ProxyJump proxmox
    IdentityFile ~/.ssh/<your-proxmox-key>

Host vehicle-1
    HostName 10.10.10.11
    User lab
    ProxyJump proxmox
    IdentityFile ~/.ssh/<your-proxmox-key>
```

Replace `proxmox` with whatever SSH config alias you use for the
Proxmox host, or use `root@<proxmox-tailscale-ip>` directly. Add
more `vehicle-N` entries if you increase `vehicle_count`.


## Deploy

```bash
cd scripts
./deploy.sh
```

This runs three phases:
1. `terraform apply` — creates the VMs (~2 min)
2. Waits for SSH on each VM via the Proxmox jump host (~3–5 min for
   cloud-init to finish)
3. `ansible-playbook site.yml` — builds DUNE and Neptus from source
   (~15–30 min on first run, mostly compilation)

After it finishes, Terraform prints SSH commands for each VM.


## Troubleshooting

**Terraform fails with "content type not allowed"**
→ You didn't enable snippets on local storage (step 2 above).

**Terraform fails with SSH errors**
→ Your SSH agent isn't running or doesn't have the key. Run
`ssh-add -l` and `ssh-add ~/.ssh/<your-proxmox-key>` if empty.

**Terraform fails with "authentication failed"**
→ The API token is wrong or privilege separation was left checked.
Recreate the token with privilege separation **unchecked**.

**deploy.sh hangs at "Waiting for SSH on 10.10.10.x"**
→ Cloud-init is still running (installing packages, upgrading). Give
it 5 minutes. If it never comes up, check the VM console in the
Proxmox web UI for errors.

**Ansible fails building DUNE or Neptus**
→ Usually a network issue (can't clone from GitHub). The VMs need
internet (via vmbr0) during setup. Verify: `ssh lab@vehicle-ip
'curl -s https://github.com' | head -1`.

**SSH to VMs fails with "Permission denied (publickey)"**
→ The SSH agent isn't loaded in that shell. Run `ssh-add -l` — if it
shows no keys or says "Could not open a connection", fix with:
`eval "$(ssh-agent -s)" && ssh-add ~/.ssh/<your-proxmox-key>`.
The agent is per-shell session, so each new terminal needs it (or
use a keyring like `gnome-keyring` or `keychain` to persist it).
