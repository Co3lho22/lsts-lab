#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TF_DIR="$(dirname "$SCRIPT_DIR")/terraform"

echo "=== Destroying lab VMs ==="
cd "$TF_DIR"
terraform destroy

echo ""
echo "=== Lab torn down ==="
