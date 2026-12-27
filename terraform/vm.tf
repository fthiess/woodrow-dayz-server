# World state, player data, recordings, game files and secrets live here, so the
# VM itself can be deleted and rebuilt freely.
resource "google_compute_disk" "data" {
  name = "dayz-data"
  type = "hyperdisk-balanced"
  size = var.data_disk_gb

  # The free baseline.
  provisioned_iops       = 3000
  provisioned_throughput = 140

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_compute_instance" "dayz" {
  name         = "dayz"
  machine_type = var.machine_type
  tags         = ["dayz"]

  allow_stopping_for_update = true

  boot_disk {
    initialize_params {
      image                  = var.boot_image
      type                   = "hyperdisk-balanced"
      size                   = 20
      provisioned_iops       = 3000
      provisioned_throughput = 140
    }
  }

  attached_disk {
    source      = google_compute_disk.data.id
    device_name = "dayz-data"
  }

  network_interface {
    subnetwork = google_compute_subnetwork.dayz.id
    nic_type   = "GVNIC" # required by C4D

    access_config {
      nat_ip = data.google_compute_address.dayz.address
    }
  }

  shielded_instance_config {
    enable_secure_boot          = true
    enable_vtpm                 = true
    enable_integrity_monitoring = true
  }

  # No service_account block, on purpose: this machine runs third-party mods, so
  # it holds no Google Cloud credentials.

  metadata = {
    enable-oslogin         = "TRUE"
    block-project-ssh-keys = "TRUE"

    # Runs on first boot only. Rebuild the VM to apply a change.
    user-data = templatefile("${path.module}/files/cloud-init.yaml.tftpl", {
      admin_user = var.admin_user
      host_setup = base64encode(file("${path.module}/files/host-setup.sh"))
    })
  }
}
