resource "proxmox_virtual_environment_vm" "vehicle" {
  count     = var.vehicle_count
  name      = "vehicle-${count.index + 1}"
  node_name = var.proxmox_node
  on_boot   = true
  started   = true

  cpu {
    cores = var.vehicle_vcpus
    type  = "host"
  }

  memory {
    dedicated = var.vehicle_memory
  }

  agent {
    enabled = true
  }

  serial_device {}

  disk {
    datastore_id = var.storage_pool
    file_id      = proxmox_download_file.debian12_cloud.id
    interface    = "scsi0"
    size         = var.vehicle_disk_gb
    ssd          = true
  }

  network_device {
    bridge = var.mgmt_bridge
  }

  network_device {
    bridge = var.lab_bridge
  }

  initialization {
    ip_config {
      ipv4 {
        address = "dhcp"
      }
    }

    ip_config {
      ipv4 {
        address = "10.10.10.${var.vehicle_ip_start + count.index}/24"
      }
    }

    user_data_file_id = proxmox_virtual_environment_file.vehicle_cloud_init[count.index].id
  }
}

resource "proxmox_virtual_environment_file" "vehicle_cloud_init" {
  count        = var.vehicle_count
  content_type = "snippets"
  datastore_id = "local"
  node_name    = var.proxmox_node

  source_raw {
    data = templatefile("${path.module}/../cloud-init/vehicle.yml.tftpl", {
      vm_user        = var.vm_user
      vm_password    = var.vm_password
      ssh_public_key = var.ssh_public_key
      hostname       = "vehicle-${count.index + 1}"
    })
    file_name = "vehicle-${count.index + 1}-cloud-init.yml"
  }
}
