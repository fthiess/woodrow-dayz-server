# Handover for Claude sessions

Read this first if you are about to work on Woodrow's DayZ server. It covers what the other documents don't: the current state, how to work safely, and what has already caught us out. `README.md` has the procedures, and `DECISIONS-INDEX.md` leads to the reasons.

State as of 2026-12-27. Check anything that matters before relying on it.

## What is running

A DayZ 1.30 server for the owner's friends, on Livonia, in one container on one Google Cloud VM. It is also where recordings for DayZ OpFor, the owner's AI NPC project, will come from. It has a password and 20 slots.

| Thing | Value |
|---|---|
| Players connect to | `dayz.broadsky.net:2302` (Steam queries on 27016) |
| Administration | `ssh dayz`, over Tailscale only |
| Google Cloud | project `broadsky-servers`, zone `us-central1-b`, VM `dayz`, disk `dayz-data` |
| Terraform state | `gs://broadsky-servers-tfstate` |
| Files on the server | `/opt/dayz/server` (from this repo), `/srv/dayz` (the data disk) |
| Mods and gameplay changes | See `SERVER-GUIDE-FOR-PLAYERS.md` |
| Clock | Mountain Time, except the records in `versions/`, which are UTC |

Proven to work: joining with the mods, the admin tools, a clean save on stop, recovery after a reboot, restoring a backup to a spare disk, rebuilding the VM, Advanced Groups, several players at once (three so far), building with RaG BaseBuilding, building in normally forbidden places, the no-build zones, the tire rack, bases that weapons can't damage, and `!restart` with its countdown.

Not tried yet, as far as we know:

- Whether an uncovered car now stays (D33): uncover one, drive it, get out, and go more than 200 m away for 10 minutes. Then the same across a restart
- Opening a gate with a breaching charge, and removing a code lock with the raid saw
- Whether both are refused outside raid hours when the flag is up, and allowed when there is no flag
- Whether someone outside the group is stopped from building and dismantling near a flag
- A DayZ update with mods installed (only the mods have been updated so far)
- Copying files from a backup into the live world

## Rules

- **Change the repo, then deploy.** Never edit files on the server, apart from `secrets.env`, the admin files, and Advanced Groups' settings.
- **Ask the owner first** before any `terraform apply`, merging a pull request, deleting anything in Google Cloud, or taking the server down while people are playing. GitHub only lets a change into `main` through a pull request that has passed all four checks, but passing them is not permission to merge.
- **The owner types all passwords**, including Steam's. Never ask for them or print `secrets.env`.
- **Player data stays on the server.** Names, Steam IDs and recordings do not go into git, commit messages, pull requests or chat. Hide them when you show logs.
- **Leave the rest of the project alone.** `broadsky-servers` also holds things that don't belong to DayZ. Only touch what `terraform/` manages.

## A normal change

1. Make a branch, edit, and run the checks at the end of the README.
2. Open a pull request and wait for CI.
3. See whether anyone is playing: `python scripts/query.py`.
4. Run `scripts/deploy.sh`. It sends the commit you have checked out, so a branch can be tested on the server before it is merged.
5. Right away, on the server, in `/opt/dayz/server`: `./dayz restart` for settings, `./dayz update` for mods or a DayZ update.
6. Run `query.py` again after about 40 seconds. Until loading finishes, it shows a game time of 08:00.
7. After merging, deploy `main`, so that the recorded commit is one that will last.

## Reading the logs

They are in `/srv/dayz/profiles`, with a new set for each start.

| File | Contents |
|---|---|
| `*.ADM` | Player events, and everyone's position every 5 minutes |
| `*.RPT` | The engine's log |
| `script_*.log` | Script output, including the mods' |
| `CommunityOnlineTools/Logs/` | What admins did |

An unmodded server also logs thousands of warnings, such as "No components in" and "Unknown object class", and so do mods without animations ("Can't load ... skeletons.anim.xml"). Look for `SCRIPT (E)`, `NULL pointer` and `Can't compile`. A clean stop ends with "Termination successfully completed".

## Adding an admin

All you need is the person's **SteamID64**: 17 digits, starting with 7656119. They can look it up from their Steam profile, or join once so that you can find it in the `.ADM` or admin tool logs.

For someone who has never joined, create the file on the server before they do:

```
echo '{"Roles": ["everyone", "admin"]}' | sudo install -o 1500 -g 1500 -m 644 /dev/stdin /srv/dayz/profiles/PermissionsFramework/Players/STEAMID64.json
```

When they join, Community Online Tools reads the file and renames it to a scrambled form of the ID. This worked for the second admin on 2026-12-23.

For someone who has already joined, an admin can do it in the game: **Y**, Role Manager, Players. Or, while that person is logged out, add `"admin"` to the `Roles` in their file. The file is read when they join and rewritten while they play, so no restart is needed, but an edit made while they are online is lost. To get the file name from an ID:

```
python3 -c "import base64,hashlib,sys; print(base64.b64encode(hashlib.sha256(sys.argv[1].encode()).digest()).decode().translate({43: '-', 47: '_'}).rstrip('='))" STEAMID64
```

## Things that have caught us out

- **`cfggameplay.json` is restored by Steam on every update.** Put changes in `server/config/gameplay.json`.
- **The welcome panel may not open by itself** (N4), so tell players directly that they are recorded.
- **In-game time is not Mountain Time.** A full day takes 6 hours: 5 of day and 1 of night (D17). The clock is saved with the world.
- **The server restarts itself five times a day** (D23): `manage.py` stays running beside DayZ and closes it. Admins can also type `!restart` in the game (D28). A restart by hand is fine at any time; the schedule carries on. **Whatever has been deployed goes live at the next one.** If that includes a new mod, or a loot table that `authors.toml` downloads, and nobody ran `./dayz update`, the server can't start.
- **An error in our own mod stops the server from starting.** DayZ Chat Commands changes LBmaster's, RaG's and Breachingcharge's scripts, so an update to one of those can break it. Look for `Can't compile` in the newest `crash_*.log`. To get going again, remove its line from `our-mods.txt` and deploy; raiding is then open at all hours.
- **Test our mod on a private copy first,** together with its self-test (see its README).
- **Code Lock (1646187754) and RaG BaseBuilding can't be used together** on DayZ 1.30 (D22).
- **DayZ says little about bad loot tables.** A name that the mod doesn't have is skipped silently, so compare our own tables with the mod after an update. For the authors' tables, a warning in the container's log names items in `authors.toml` that no longer exist.
- **DayZ deletes cars that a mod or an admin creates,** unless their lifetime in the loot tables is long. Uncovering a car creates a new one, and the first car anyone uncovered was lost this way. `vehicles.xml` fixes this for cars that can be covered, but not for boats and motorbikes (D33). RaG Core's `Vehicle_*.log` shows when a car was deleted.
- **After people have played, DayZ may hang while closing.** Docker then forces it to stop after 90 seconds, so the `.RPT` log has no "Termination successfully completed". This happened twice on 2026-12-24, the first time before D16's mods were added. Both times the world had already been saved: the files in `storage_1/data` carry the time of the stop, or the next start loads a `.bin` with a higher `stamp` than its `.001`. The cause is unknown.
- **The server list holds about 1024 bytes** for the mods, their keys and the description together. Too much, and the launcher says "This server is unable to transmit all data". Each mod takes 20 to 40, so shorten the description if that appears after adding mods.
- **Weather is saved with the world.** `weather.xml` needs `reset="1"`, or DayZ restores the old limits and ignores the file's.
- **Changes can be tried without disturbing players.** Run a second container, capped at 7 GB, on a Docker overlay volume over `/srv/dayz/server` with a copy of the mission folder without `storage_1`. The firewall keeps other ports private. Remove `AdvancedGroups_Server.pbo` inside the overlay: its license covers one server, and it doesn't load without its player files.
- **A newly published Workshop item has ID 0 inside its `meta.cpp`,** so launchers can't find the mod, and players are kicked for missing it. `./dayz update` corrects this.
- **`gcloud` on the owner's PC defaults to another project.** Always pass `--project=broadsky-servers`.
- **`terraform` may not be on the PATH** in a session that was started before it was installed. Winget puts it under `%LOCALAPPDATA%\Microsoft\WinGet\Packages`.
- **A new VM has a new SSH host key and Tailscale identity.** Follow **After every build** in the README.
- **`terraform plan` does not check quotas.** The project allows 3 networks and 15 firewall rules.
- **Hyperdisk cannot be attached read-only.** Attach it normally and mount it with `ro,noload`.
- **The snapshot `dayz-rehearsal-20261223` never expires.** It can go once several automatic ones exist, if the owner agrees.

## Advanced Groups

Version 5.4.8, installed 2026-12-23. The README has the installation and update steps.

- **Admins are separate** from Community Online Tools. They are listed by SteamID64 in `LBmaster/Config/Common/Admins.json`. Stop the server before editing it. In the game, **U** turns admin mode on and **I** opens the menu.
- **Its log** is `/srv/dayz/profiles/LBmaster_*.log`. A good start says "Successfully Loaded Server PBO".
- **Expected errors:** six "Could not find Currency" lines, because the server has no money items. "Could not search folder ... Groups" also appeared, but only until the first group existed. DayZ on Linux can't list that folder, so the mod relies on `groups_index.json`; don't delete it.
- **Groups survive a restart.** Tested with one group, one member and one marker.
- **Every group can hold 20 players** (the owner's call). The default was 3, and bigger groups cost in-game money that this server doesn't have. `GroupLevels.json`, now in the repo, has only one level, which is free: 20 players in 6 subgroups of up to 10. The subgroups together must have room for everyone.
- **Two example map markers were removed.** They were for Chernarus and made no sense on Livonia.
- **A second server needs its own license,** unless it is a test server: "Test" in its name, a private password, at most 10 slots, and its IP whitelisted. That matters for the planned test server on Granite.

## Cheaters and shared blocklists

BattlEye is active: the `.RPT` log says "Connected to BE Master". To ban one player, add the 44-character ID from the `.ADM` log to `/srv/dayz/server/ban.txt`; it takes effect at once.

Shared blocklists come from [CFTools Cloud](https://cftools.com/help/platform/ban-list), where communities publish lists that others can follow. It is not set up. The advice given to the owner was to wait until strangers can join, because it needs BattlEye's remote control (RCon) reachable from the internet with only a password protecting it, and it shares players' IDs and IP addresses with CFTools. Before setting it up, check whether the free plan includes shared lists, and update the notice to players (D7).

Update this file whenever its facts change.
