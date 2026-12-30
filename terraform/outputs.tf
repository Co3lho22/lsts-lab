output "shore_labnet_ip" {
  value = var.shore_ip
}

output "vehicle_labnet_ips" {
  value = [for i in range(var.vehicle_count) : "10.10.10.${var.vehicle_ip_start + i}"]
}

output "vm_user" {
  value = var.vm_user
}

output "proxmox_tailscale_ip" {
  value = var.proxmox_tailscale_ip
}

output "ssh_command_shore" {
  value = "ssh -J root@${var.proxmox_tailscale_ip} ${var.vm_user}@${var.shore_ip}"
}

output "ssh_commands_vehicles" {
  value = [for i in range(var.vehicle_count) : "ssh -J root@${var.proxmox_tailscale_ip} ${var.vm_user}@10.10.10.${var.vehicle_ip_start + i}"]
}

output "ansible_inventory_path" {
  value = local_file.ansible_inventory.filename
}
