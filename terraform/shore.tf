resource "proxmox_virtual_environment_vm" "shore" {
  name      = "shore"
  node_name = var.proxmox_node
  on_boot   = true
  started   = true

  cpu {
    cores = var.shore_vcpus
    type  = "host"
  }

  memory {
    dedicated = var.shore_memory
  }

  agent {
    enabled = true
  }

  serial_device {}

  disk {
    datastore_id = var.storage_pool
    file_id      = proxmox_download_file.debian12_cloud.id
    interface    = "scsi0"
    size         = var.shore_disk_gb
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
        address = "${var.shore_ip}/24"
      }
    }

    user_data_file_id = proxmox_virtual_environment_file.shore_cloud_init.id
  }
}

resource "proxmox_virtual_environment_file" "shore_cloud_init" {
  content_type = "snippets"
  datastore_id = "local"
  node_name    = var.proxmox_node

  source_raw {
    data = templatefile("${path.module}/../cloud-init/shore.yml.tftpl", {
      vm_user        = var.vm_user
      vm_password    = var.vm_password
      ssh_public_key = var.ssh_public_key
      hostname       = "shore"
    })
    file_name = "shore-cloud-init.yml"
  }
}
