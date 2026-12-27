variable "project" {
  description = "GCP project that holds the server."
  type        = string
  default     = "broadsky-servers"
}

variable "region" {
  description = "Region. Must match the region of the reserved dayz-ip address."
  type        = string
  default     = "us-central1"
}

variable "zone" {
  description = "Zone for the VM and its disks."
  type        = string
  default     = "us-central1-b"
}

variable "machine_type" {
  description = "VM size. C4D was chosen for single-core speed (DECISIONS.md, D2)."
  type        = string
  default     = "c4d-standard-4"
}

variable "boot_image" {
  description = "Exact Ubuntu image. Pinned because a moving image family would make Terraform want to rebuild the VM each time Ubuntu publishes."
  type        = string
  default     = "ubuntu-os-cloud/ubuntu-2404-noble-amd64-v20261222"
}

variable "data_disk_gb" {
  description = "Size of the data disk. It can be grown later, never shrunk."
  type        = number
  default     = 50
}

variable "admin_user" {
  description = "Linux account created for administration over Tailscale SSH."
  type        = string
  default     = "fthiess"
}

variable "bootstrap_ssh" {
  description = "Temporarily allow SSH through Google's Identity-Aware Proxy, to join a new VM to Tailscale. Leave false otherwise."
  type        = bool
  default     = false
}
