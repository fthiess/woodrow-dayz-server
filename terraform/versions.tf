terraform {
  required_version = "~> 1.17"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }

  # The bucket is created once, by hand, before the first `terraform init`.
  # See "First build" in the README.
  backend "gcs" {
    bucket = "broadsky-servers-tfstate"
    prefix = "woodrow-dayz-server"
  }
}

provider "google" {
  project = var.project
  region  = var.region
  zone    = var.zone

  default_labels = {
    app = "dayz"
  }
}
