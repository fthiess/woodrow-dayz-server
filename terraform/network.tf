# DayZ gets its own network. The project's default network opens SSH to the
# internet on every VM and lets its VMs reach each other (DECISIONS.md, D5).

resource "google_compute_network" "dayz" {
  name                    = "dayz"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "dayz" {
  name          = "dayz"
  network       = google_compute_network.dayz.id
  region        = var.region
  ip_cidr_range = "10.250.0.0/28"
}

# Reserved by hand before this repo existed. It is only looked up here, so
# `terraform destroy` cannot release it.
data "google_compute_address" "dayz" {
  name   = "dayz-ip"
  region = var.region
}

resource "google_compute_firewall" "game" {
  name        = "dayz-game"
  description = "DayZ game traffic and Steam server queries"
  network     = google_compute_network.dayz.name

  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["dayz"]

  allow {
    protocol = "udp"
    ports    = ["2302-2304", "27016"]
  }
}

# Normally absent: administration is by Tailscale SSH, which needs no open port.
resource "google_compute_firewall" "bootstrap_ssh" {
  count = var.bootstrap_ssh ? 1 : 0

  name        = "dayz-bootstrap-ssh"
  description = "Temporary: SSH from Google's Identity-Aware Proxy only"
  network     = google_compute_network.dayz.name

  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["dayz"]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}
