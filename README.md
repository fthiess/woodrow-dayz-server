# woodrow-dayz-server

Everything needed to build Woodrow's DayZ server from nothing: the cloud machine, the container, the mods and the settings. It is a hobby server for friends. It is also where player recordings for the DayZ OpFor (AI NPC) project will come from.

**If it isn't in this repo, it will be lost in the next rebuild.** Never fix something only on the server; change it here and deploy it. This repo is the "source of truth" for everything about the server's setup and configuration.

**Playing here? Read the [player guide](SERVER-GUIDE-FOR-PLAYERS.md).** It has the rules, the raid hours, the keys, and every mod and gameplay change.

## How it fits together

| Layer | Files | What it covers |
|---|---|---|
| Cloud | `terraform/` | VM, data disk, network, firewall, daily snapshots |
| First boot | `terraform/files/` | Disk mount, Docker, Tailscale |
| Container | `server/Dockerfile`, `server/compose.yaml` | Linux libraries, isolation, start and stop |
| DayZ | `server/config/` | Mod list, server settings, gameplay changes and mod settings |
| Tools | `server/dayz`, `server/manage.py`, `scripts/deploy.sh` | Install, update, run, deploy |

The game, mods, world, logs and passwords are on a separate data disk, mounted at `/srv/dayz`. Rebuilding the VM does not touch it.

| Folder in `/srv/dayz` | Contents |
|---|---|
| `server/` | The game, installed mods, and the world (`mpmissions/*/storage_1`) |
| `profiles/` | DayZ's logs (`.ADM`, `.RPT`) and mod settings |
| `backups/` | Copies of the world and the mods' data, made at each scheduled restart |
| `versions/` | Which server and mod versions were installed, and the commit and versions used at each start |
| `workshop/`, `steam/` | Mod downloads and the saved Steam login |
| `secrets.env` | Passwords. Never in git |

## Addresses

| Who | Name | Port |
|---|---|---|
| Players | `dayz.broadsky.net` | 2302 (Steam queries: 27016) |
| Administration, over Tailscale | `dayz` | SSH |

`dayz.broadsky.net` is an A record pointing to the reserved address `dayz-ip`. It is set by hand at Namecheap, which hosts DNS for `broadsky.net`. The address survives a rebuild, so the record does not need changing.

## Everyday tasks

Edit and commit on your PC, then send it over:

```
scripts/deploy.sh
ssh dayz
cd /opt/dayz/server
./dayz restart     # settings changed; gives players no warning
./dayz say "Restarting in 5 minutes"   # a chat message for everyone
./dayz update      # mods changed, or DayZ released an update
```

`./dayz help` lists the other commands.

Before a restart, check from your PC whether anyone is playing:

```
python scripts/query.py
```

DayZ updates have to be installed promptly, because players' clients update themselves automatically and then can't join an older server.

## Changing settings

| File in `server/config/` | What it holds |
|---|---|
| `serverDZ.cfg` | Server settings: name, slots, map, logging |
| `mods.toml` | The mods, in load order |
| `gameplay.json` | Only our changes to DayZ's `cfggameplay.json`, such as [Build Anywhere](https://www.reddit.com/r/dayz/comments/149j2rg/enable_build_anywhere/) |
| `loadout.json` | What new players start with. It replaces the clothes they pick in the main menu |
| `weather.xml` | The weather. After a change, `python scripts/simulate_rain.py` estimates how often it rains |
| `schedule.toml` | When the server restarts, and when raiding is allowed |
| `our-mods.txt` | The mods that we wrote, each at an exact commit of its own repo |
| `loot/` | Loot tables for the items that mods add: how many there are, where, and how long they last. `authors.toml` lists our changes to the tables that come with mods |
| `profiles/` | Settings files for mods, such as the welcome panel's text |

Apart from `serverDZ.cfg` and `mods.toml`, these are copied into place at every start, so changes made on the server are overwritten. Steam restores DayZ's own files on each update, which is why they are not edited directly.

**Adding a mod with items:** without a loot table, its items never appear, and some vanish soon after being placed. Most mods come with one: name it in `loot/authors.toml`. Otherwise write one in `loot/`, using only what Livonia's `cfglimitsdefinition.xml` lists. **Removing a mod deletes its items from the world,** including storage and what is in it.

**Changing the map, adding a mod with vehicles, or a DayZ update that brings new ones:** update `loot/vehicles.xml`. It lists by name the vehicles that DayZ must not delete after a mod or an admin creates them, which includes every car that is uncovered (D33). Any vehicle in CarCover's settings (`/srv/dayz/profiles/CarCover/CarCover.json`) that also exists on the server needs an entry with a lifetime of 3888000 seconds. DayZ gives no warning about a missing one: the car just disappears, with everything in it. To test, uncover a car, drive it, and go more than 200 m away for 10 minutes.

## LBmaster Advanced Groups

This paid mod does not install like the others. The server owner has the license, and the downloads are in `lbmaster/`, next to this repo on the owner's PC.

- **Player files:** published as the owner's own Workshop item, [Woodrow Serverpack](https://steamcommunity.com/sharedfiles/filedetails/?id=3861980213), which is in `mods.toml`. It also holds LBmaster's Flag Pole Extension, from `OptionalContent/DLC` in the same download, and the free Earplugs mod. Neither has a server file. Publish an update only while no one is playing, and run `./dayz update` right after: players whose copy differs from the server's can't join.
- **Server file:** Because it is a paid, licensed mod, `AdvancedGroups_Server.pbo` is private. It must never go into git or onto the Workshop. It is the one part of the server that this repo cannot restore; after losing the data disk, download it again from lbmaster.de.
- **License:** the server's IP is whitelisted in [LBmaster's customer panel](https://lbmaster.de/customer/). Without that, the server shuts itself down at startup.

To update it, download both parts from [lbmaster.de](https://lbmaster.de/). Replace the files in the Workshop folder and publish them with [DayZ Tools](https://store.steampowered.com/app/830640/DayZ_Tools/)' Publisher. Then put the matching server file in place and update:

```
scp AdvancedGroups_Server.pbo dayz:/tmp/
ssh dayz
cd /opt/dayz/server
./dayz stop
sudo install -o 1500 -g 1500 -m 640 /tmp/AdvancedGroups_Server.pbo /srv/dayz/server/addons/
rm /tmp/AdvancedGroups_Server.pbo
./dayz update
```

The pack also holds our own `WoodrowTweaks`. After changing it, run `python scripts/build_tweaks.py` on the owner's PC, which packs and signs it into the Workshop folder. Then publish the pack and run `./dayz update`. The signing key is in `signing/`, next to this repo; keep it out of git. If it is lost, the script makes a new one.

To remove the mod, delete the server file as well as the entry in `mods.toml`.

Its settings are in `/srv/dayz/profiles/LBmaster/Config`. Apart from the no-build zones, flags and group levels, they are not in this repo, because admins can also change them in the game, and a copy from here would overwrite that at every start. They are in the daily snapshots.

## Making someone an admin

You need the person's SteamID64. The steps are in `HANDOVER.md`, under **Adding an admin**. The files contain player IDs, so they stay on the server and out of git.

Admins can break the world by accident, so keep the list short.

## First build

You need Terraform, `gcloud`, Tailscale, and a Steam account that owns DayZ. The project also needs quota for a second network and two more firewall rules; `terraform plan` does not check this. Request increases in the console under **Quotas & System Limits**.

1. Create the bucket that holds Terraform's state. This happens once, ever:
   ```
   gcloud storage buckets create gs://broadsky-servers-tfstate --project=broadsky-servers --location=us-central1 --uniform-bucket-level-access --public-access-prevention
   gcloud storage buckets update gs://broadsky-servers-tfstate --versioning
   ```
2. Build the machine, with temporary SSH access through Google's proxy:
   ```
   cd terraform
   terraform init
   terraform apply -var bootstrap_ssh=true
   ```
3. Add this to `~/.ssh/config` on your PC, so that `ssh dayz` and the deploy script use the right account:
   ```
   Host dayz
       User fthiess
   ```
4. Follow **After every build**, below.

## After every build

These steps need a person, so they are not automated.

1. Join Tailscale. If an old `dayz` machine is listed in the Tailscale admin console, remove it first, or the new one will be named `dayz-1`.
   ```
   gcloud compute ssh dayz --project=broadsky-servers --zone=us-central1-b --tunnel-through-iap
   sudo cloud-init status --wait
   sudo tailscale up --ssh
   ```
2. In the Tailscale admin console, open the `dayz` machine's menu and choose **Disable key expiry**. Otherwise its key eventually expires and locks you out.
3. A new VM has a new host key, so forget the old one on your PC, then connect:
   ```
   ssh-keygen -R dayz
   ssh dayz
   ```
   Before accepting the new key, check that it matches the one the VM printed on its own console:
   ```
   gcloud compute instances get-serial-port-output dayz --project=broadsky-servers --zone=us-central1-b | grep ED25519
   ```
   Then close the temporary access with `terraform apply`.
4. Send the server files with `scripts/deploy.sh`.
5. **Only if the data disk is new**, on the server:
   ```
   cd /opt/dayz/server
   sudo install -m 600 -o "$USER" -g "$USER" secrets.env.example /srv/dayz/secrets.env
   nano /srv/dayz/secrets.env
   ./dayz login
   ```
6. If the data disk is new, run `./dayz update`, which downloads everything and starts the server. Otherwise `./dayz start` is enough.

## Rebuilding the VM

Stop the server first with `./dayz stop`, so that the world is saved.

```
cd terraform
terraform apply -var bootstrap_ssh=true -replace=google_compute_instance.dayz
```

Then follow **After every build**. Expect the server to be offline for about 15 minutes, including the Tailscale sign-in.

Game settings and loot tables, including the one that keeps uncovered cars (D33), come from this repo with `scripts/deploy.sh`, so they need no steps of their own. Deploy an up-to-date `main`. If the data disk is new as well, some settings are not in the repo: see **Settings that are not in this repo** in `SERVER-GUIDE-FOR-PLAYERS.md`.

## Restoring a backup

There are two kinds. Try the first one first:

**World copies** are made at every scheduled restart and kept for two weeks, in `/srv/dayz/backups`. They hold the world, the characters and the mods' data. To go back to one:

```
cd /opt/dayz/server
sudo ls -l /srv/dayz/backups
./dayz stop
sudo mv /srv/dayz/server/mpmissions/dayzOffline.enoch/storage_1 /srv/dayz/replaced-world
sudo tar -C /srv/dayz --numeric-owner -xpzf /srv/dayz/backups/world-DATE-TIME.tgz
./dayz start
```

Delete `replaced-world` once you are sure.

**Disk snapshots** hold everything, and survive losing the disk. They are taken daily and kept for 14 days. List them:

```
gcloud compute snapshots list --project=broadsky-servers --filter="sourceDisk~dayz-data"
```

To take one by hand, stop the server first with `./dayz stop`, then:

```
gcloud compute snapshots create NAME --project=broadsky-servers --source-disk=dayz-data --source-disk-zone=us-central1-b --storage-location=us-central1
```

To recover files, restore the snapshot to a temporary disk and attach it:

```
gcloud compute disks create dayz-restore --project=broadsky-servers --zone=us-central1-b --type=hyperdisk-balanced --size=50 --source-snapshot=NAME
gcloud compute instances attach-disk dayz --project=broadsky-servers --zone=us-central1-b --disk=dayz-restore --device-name=dayz-restore
```

On the server, mount it read-only. This disk type cannot be *attached* read-only, so the mount options are what protect it:

```
sudo mkdir -p /mnt/restore
sudo mount -o ro,noload /dev/disk/by-id/google-dayz-restore /mnt/restore
```

With the game stopped, copy back what you need with `sudo cp -a`. The world and characters are in `server/mpmissions/dayzOffline.enoch/storage_1`. Then clean up:

```
sudo umount /mnt/restore
gcloud compute instances detach-disk dayz --project=broadsky-servers --zone=us-central1-b --disk=dayz-restore
gcloud compute disks delete dayz-restore --project=broadsky-servers --zone=us-central1-b
```

## Checks

GitHub runs these on every pull request. It can't test the game itself, which needs a Steam login.

```
cd server && python -m unittest discover tests
ruff check . && ruff format --check .
cd terraform && terraform fmt -check && terraform validate
```

## License

Our own code and documentation are under the MIT license (`LICENSE`). DayZ and the mods belong to their authors and are not included. Settings and loot tables follow the formats of DayZ and those mods, whose own terms apply to anything taken from them; DayZ's are under Bohemia's [ADPL-SA](https://www.bohemia.net/community/licenses/arma-and-dayz-public-license-share-alike-adpl-sa). This project is not connected with Bohemia Interactive.
