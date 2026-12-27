#!/bin/bash
# Prepare a new VM: data disk, Docker settings, folders and Tailscale.
# cloud-init runs this on first boot. It is safe to run again.
set -euo pipefail

if [[ $# -ne 1 || $1 == -* ]]; then
  echo "Usage: host-setup.sh ADMIN_USER" >&2
  exit 2
fi

admin_user=$1
device=/dev/disk/by-id/google-dayz-data
mount_point=/srv/dayz
dayz_uid=1500 # must match the Dockerfile

echo "Waiting for the data disk"
for _ in {1..60}; do
  [[ -b $device ]] && break
  sleep 1
done
[[ -b $device ]] || { echo "Data disk not found: $device" >&2; exit 1; }

# Format only a completely blank disk. wipefs without options only lists what is
# there, and mkfs itself also stops if it finds a filesystem.
signatures=$(wipefs --noheadings "$device")
if [[ -z $signatures ]]; then
  echo "Data disk is blank; formatting it"
  mkfs.ext4 -L dayz-data "$device" </dev/null
elif ! grep -q ext4 <<<"$signatures"; then
  echo "Data disk holds something other than ext4; refusing to touch it" >&2
  exit 1
fi

mkdir -p "$mount_point"
# By device ID, not label: a disk restored from a snapshot has the same label.
if ! grep -q "^$device " /etc/fstab; then
  echo "$device $mount_point ext4 defaults,nofail 0 2" >>/etc/fstab
fi
systemctl daemon-reload
mountpoint -q "$mount_point" || mount "$mount_point"

# Without the data disk, Docker must not start: the game would create a fresh,
# empty world on the boot disk.
mkdir -p /etc/systemd/system/docker.service.d
cat >/etc/systemd/system/docker.service.d/data-disk.conf <<EOF
[Unit]
RequiresMountsFor=$mount_point

[Service]
TimeoutStopSec=150
EOF

# Leave live-restore off. With it on, a reboot would not send the game its stop
# signal, so the world might not be saved. The cost is a clean restart of the game
# when Ubuntu updates Docker. The timeouts leave room for the 90-second stop in
# compose.yaml.
cat >/etc/docker/daemon.json <<'EOF'
{
  "shutdown-timeout": 120,
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "5" }
}
EOF
systemctl daemon-reload
systemctl enable docker
systemctl restart docker
usermod -aG docker "$admin_user"

# The admin can read everything here except the saved Steam login.
for dir in server workshop profiles versions backups; do
  install -d -o "$dayz_uid" -g "$admin_user" -m 2750 "$mount_point/$dir"
done
install -d -o "$dayz_uid" -g "$dayz_uid" -m 0700 "$mount_point/steam"
install -d -o "$admin_user" -g "$admin_user" /opt/dayz

if ! command -v tailscale >/dev/null; then
  repo=https://pkgs.tailscale.com/stable/ubuntu/noble
  curl -fsSL --retry 5 "$repo.noarmor.gpg" -o /usr/share/keyrings/tailscale-archive-keyring.gpg
  curl -fsSL --retry 5 "$repo.tailscale-keyring.list" -o /etc/apt/sources.list.d/tailscale.list
  apt-get update
  apt-get install -y tailscale
fi

echo "Host setup finished. Next: sudo tailscale up --ssh"
