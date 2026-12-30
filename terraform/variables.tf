variable "proxmox_endpoint" {
  type = string
}

variable "proxmox_tailscale_ip" {
  type = string
}

variable "proxmox_api_token" {
  type      = string
  sensitive = true
}

variable "proxmox_node" {
  type    = string
  default = "pve"
}

variable "ssh_public_key" {
  type = string
}

variable "storage_pool" {
  type    = string
  default = "local-lvm"
}

variable "vm_user" {
  type    = string
  default = "lab"
}

variable "vm_password" {
  type      = string
  sensitive = true
  default   = ""
}

variable "lab_bridge" {
  type    = string
  default = "vmbr1"
}

variable "mgmt_bridge" {
  type    = string
  default = "vmbr0"
}

variable "lab_gateway" {
  type    = string
  default = "10.10.10.1"
}

variable "shore_ip" {
  type    = string
  default = "10.10.10.10"
}

variable "shore_vcpus" {
  type    = number
  default = 4
}

variable "shore_memory" {
  type    = number
  default = 4096
}

variable "shore_disk_gb" {
  type    = number
  default = 40
}

variable "vehicle_count" {
  type    = number
  default = 1
}

variable "vehicle_ip_start" {
  type    = number
  default = 11
}

variable "vehicle_vcpus" {
  type    = number
  default = 4
}

variable "vehicle_memory" {
  type    = number
  default = 4096
}

variable "vehicle_disk_gb" {
  type    = number
  default = 40
}

