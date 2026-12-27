output "server_address" {
  description = "Address players connect to."
  value       = "${data.google_compute_address.dayz.address}:2302"
}

output "public_name" {
  description = "What players connect to. The DNS record is set by hand (see Addresses in the README)."
  value       = "dayz.broadsky.net:2302"
}
