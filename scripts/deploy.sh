#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB_DIR="$(dirname "$SCRIPT_DIR")"
TF_DIR="$LAB_DIR/terraform"
ANSIBLE_DIR="$LAB_DIR/ansible"

wait_for_ssh() {
    local jump="$1"
    local host="$2"
    local user="$3"
    local max_attempts=30
    local attempt=0
    echo "  Waiting for SSH on $host..."
    while ! ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no -J "root@$jump" "$user@$host" true 2>/dev/null; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge "$max_attempts" ]; then
            echo "  ERROR: SSH to $host timed out after $max_attempts attempts"
            return 1
        fi
        sleep 10
    done
    echo "  $host is ready."
}

echo "=== Phase 1: Terraform — provision VMs ==="
cd "$TF_DIR"

if [ ! -f terraform.tfvars ]; then
    echo "ERROR: terraform.tfvars not found."
    echo "Copy terraform.tfvars.example to terraform.tfvars and fill in your values."
    exit 1
fi

terraform init
terraform apply

echo ""
echo "=== Phase 2: Wait for VMs ==="
PROXMOX_IP=$(terraform output -raw proxmox_tailscale_ip)
VM_USER=$(terraform output -raw vm_user)
SHORE_IP=$(terraform output -raw shore_labnet_ip)
VEHICLE_IPS=$(terraform output -json vehicle_labnet_ips | jq -r '.[]')

wait_for_ssh "$PROXMOX_IP" "$SHORE_IP" "$VM_USER"
for ip in $VEHICLE_IPS; do
    wait_for_ssh "$PROXMOX_IP" "$ip" "$VM_USER"
done

echo ""
echo "=== Phase 3: Ansible — configure VMs ==="
cd "$ANSIBLE_DIR"
ansible-playbook site.yml

echo ""
echo "=== Lab deployed ==="
cd "$TF_DIR"
terraform output
echo ""
echo "Data directory on host: /srv/lab-data/"
echo "Capture all traffic:    ssh root@$PROXMOX_IP 'tcpdump -i vmbr1 -w /srv/lab-data/captures/\$(date +%F).pcap'"
