terraform {
  required_version = ">= 1.5"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.78"
    }
  }
}

provider "proxmox" {
  endpoint  = var.proxmox_endpoint
  api_token = var.proxmox_api_token
  insecure  = true

  ssh {
    agent    = true
    username = "root"

    node {
      name    = var.proxmox_node
      address = var.proxmox_tailscale_ip
    }
  }
}

resource "proxmox_download_file" "debian12_cloud" {
  content_type = "iso"
  datastore_id = "local"
  node_name    = var.proxmox_node
  url          = "https://cloud.debian.org/images/cloud/bookworm/latest/debian-12-generic-amd64.qcow2"
  file_name    = "debian-12-generic-amd64.img"
}

resource "local_file" "ansible_inventory" {
  filename = "${path.module}/../ansible/inventory.yml"
  content = templatefile("${path.module}/../ansible/inventory.yml.tftpl", {
    shore_ip              = var.shore_ip
    vehicle_count         = var.vehicle_count
    vehicle_ips           = [for i in range(var.vehicle_count) : "10.10.10.${var.vehicle_ip_start + i}"]
    vm_user               = var.vm_user
    proxmox_tailscale_ip  = var.proxmox_tailscale_ip
  })
}
