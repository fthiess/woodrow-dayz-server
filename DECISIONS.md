# Decision log

Append-only. To change a decision, add a new entry that names the old one. See `DECISIONS-INDEX.md` for what currently applies.

## D1: Its own VM (2026-12-23, owner's call)

DayZ gets its own VM. A game server that restarts often, runs third-party mods and has a published address should not share a machine with anything else.

## D2: `c4d-standard-4` (2026-12-23, owner's call)

DayZ depends mostly on single-core speed, and hosting guides suggest 10-12 GB of memory for about 10 players with Expansion. C4D gives 4 vCPUs and 15 GB for roughly the price of N4. It has not been measured under load. Decide on a commitment discount only after it has been.

C4D requires Hyperdisk disks and the gVNIC network driver ([Google's machine documentation](https://docs.cloud.google.com/compute/docs/general-purpose-machines)).

## D3: Container, with the game outside the image (2026-12-23, owner's call)

On an earlier server set up by the owner, hand-made changes were forgotten and rebuilding was painful. A container discards undocumented changes, so they have to go into the repo.

The game and mods are downloaded to the data disk instead of being built into the image. They are large, they change through Steam, and our own mod needs quick edits. Steam normally serves only the latest version, so a rebuild is not guaranteed to be identical; `versions/` records what was installed.

The game's container cannot see the saved Steam login.

## D4: Terraform for the cloud, no Ansible (2026-12-23, owner's call)

Terraform shows when the real setup has drifted from the repo, and makes rebuilds routine. One VM with a page of setup does not justify Ansible; cloud-init is enough. Terraform manages only DayZ resources. The `dayz-ip` address is looked up, not managed, so it cannot be released by accident.

## D5: Own network, Tailscale-only administration (2026-12-23, owner's call)

DayZ has its own network, with only the game ports open, so that it and other machines can't reach each other.

A new VM has to be joined to Tailscale by hand, because a Tailscale key would otherwise end up in Terraform's state. The `bootstrap_ssh` variable opens SSH for that step, to Google's authenticated proxy only.

The VM has no Google Cloud credentials, because it runs third-party mods.

## D6: A few familiar mods from the start (2026-12-23, owner's call)

Starting unmodded would make problems easier to trace, but the players expect some quality-of-life mods. The list stays short, and each entry says why it is there.

*Later updated by: D9.*

## D7: Log everything, tell players, keep the data private (2026-12-23, owner's call)

Player actions are recorded to train AI NPCs. The project is non-commercial, players are told in game, and recordings are not published. Chat and voice are not collected for training.

## D8: Rehearse a rebuild before inviting players (2026-12-23, owner's call)

Before friends join, delete the VM, rebuild it from this repo and restore the world from a backup. Any forgotten step will show up then. Repeat occasionally.

## N1: Docker's `live-restore` stays off (2026-12-23)

It would keep the game running while Ubuntu updates Docker. But it also means Docker does not stop containers when the machine reboots, so DayZ might be killed without saving. An occasional clean restart is the better trade.

## D9: First run is unmodded, on Livonia (2026-12-23, owner's call)

Amends D6. The server is brought up without mods first, so that any problem is easier to trace. The mods are added once that works, before friends join.

The map is Livonia (`dayzOffline.enoch`), because that is where play and development will happen.

## D10: Mountain Time (2026-12-23, owner's call)

The VM, the game's clock and DayZ's own logs use Mountain Time (`America/Denver`), because that is where the current players are. DayZ's logs do not name a time zone, and one hour repeats each autumn when the clocks change. So the records in `versions/`, and anything our own recorder writes, stay in UTC.

## D11: Players connect to `dayz.broadsky.net` (2026-12-23, owner's call)

Anything outside Tailscale uses this name, not the bare address. The record is set by hand at Namecheap, because one record that never changes does not justify giving Terraform access to the whole domain's DNS.

## D12: Launch mods (2026-12-23, owner's call)

Community Framework, Community Online Tools and Server Information Panel. Everything else on the list waits.

The panel opens by itself the first time someone joins, and carries the recording notice (D7).

*Later updated by: N4.*

## D13: No MoreAdminLogs (2026-12-23, left to Claude)

DayZ's own log records events, but not movement between them, so it is too thin for training. MoreAdminLogs adds more, but it was last updated in March 2024, overrides dozens of core player and item functions, and writes one rotation value into the wrong field in its JSON output. Our own recorder will do this instead.

## D14: Build almost anywhere (2026-12-23, owner's call)

All the placement and construction checks in `cfggameplay.json` are turned off. Turning that file on makes DayZ use everything in it, so `disablePersonalLight` is repeated in `gameplay.json` to match `serverDZ.cfg`.

## N2: Gameplay changes are merged, not edited in place (2026-12-23)

Steam restores `cfggameplay.json` on every update. `./dayz update` keeps a copy of the original, and each start writes the original plus our changes. A setting that DayZ does not have is an error, because DayZ itself ignores unknown names silently.

## N3: First rebuild rehearsal (2026-12-23)

Done as D8 asks. A snapshot was restored to a temporary disk, and the VM was deleted and rebuilt. Both times, all 477 files checked (world, characters, logs, passwords, Steam login) were identical. The game was offline for 12 minutes. Copying files from a backup into the live world was not tried.

What was missing from the README, and is there now: the new VM's host key has to be accepted, and Hyperdisk cannot be attached read-only.

## N4: The welcome panel may not open by itself (2026-12-23)

On the first real join it did not appear. The server handled the panel's automatic opening almost three minutes after the player joined, probably only because the player had opened the panel by hand. So the panel can't be relied on for the recording notice. The notice is also in chat every five minutes, and players are told directly.

## D15: Advanced Groups (2026-12-23, owner's call)

Adds teams, a shared map and a compass, as on the Northmen server the players know. Its settings stay on the data disk, not in this repo, because admins can change them from inside the game.

## D16: More mods, and loot tables for them (2026-12-24, owner's call)

Adds RaG BaseBuilding (with RaG Core), Uncuepas Civilian Clothing, WindstridesClothingPack, MMG Base Storage, Mounts & Sights and CarCover. LBmaster's Earplugs is in Woodrow Serverpack, because it is not on the Workshop and its license allows repacking only there.

RaG is needed because the building system that came with the Badlands DLC only repairs particular houses on the Nasdara map. The game files have 4,942 of them there and none on Livonia.

Each mod's loot table is in `config/loot/`. Each start copies them into the mission and lists them in `cfgeconomycore.xml`, starting from DayZ's original as in N2. The amounts are the authors', except:

- **Windstride:** half. In full it would add 1,076 items to about 5,000 pieces of clothing and containers.
- **Uncuepa:** three of each. It has no table, so each item is found where the normal item it is based on is found.
- **CarCover:** 15 civilian nets, not 120 of three kinds.
- **MMG:** seven names that the mod no longer has were removed.
- **Tier 4** became Tier 3, because Livonia has no Tier 4.

RaG has its own switches for building anywhere, which `gameplay.json` does not affect. They are on, to match D14. The rest of `config/profiles/RaG_Core/` is the mod's defaults.

*Later updated by: D31, D32*

## D17: Five hours of day, one hour of night (2026-12-24, owner's call)

DayZ speeds up its clock between sunset and sunrise, which on Livonia in July are 20:21 and 3:39. That leaves 16.7 hours of day and 7.3 of night, so the clock runs at 16.7 / 5 = 3.34 times real time, and 7.3 / 3.34 = 2.186 times faster than that at night. It starts to get dark about half an hour before sunset. The combined speed at night cannot go above 64.

The mission sets the date to July 17 at the latest start. Four game days pass each real day, so nights get slightly longer the longer the server runs without a restart.

*Later updated by: D23*

## D18: Less rain (2026-12-24, owner's call)

The target is rain 8% of the time. Livonia's built-in rules gave about 14%, according to a simulation of the game's script.

Those rules can only be changed by a mod, so our `weather.xml` replaces them. DayZ then picks clouds and rain at random within that file's limits. How it does so was measured on a test server, and `scripts/simulate_rain.py` repeats it. With these settings it gives 8%: two or three showers of about 12 minutes in 6 hours. Heavy clouds are capped at 0.8. The built-in rules' matching of wind to clouds is lost, and each restart begins with fresh weather: without `reset="1"`, DayZ restores the saved weather with its old limits.

## D19: Starting gear (2026-12-24, owner's call)

A kitchen knife, a white glowstick, a bandage and a potato, plus a random T-shirt, jeans and shoes. This uses DayZ's own spawn gear setting, so it needs no mod. The setting replaces the normal starting outfit completely, which is why the clothes are listed, and why the ones players pick in the main menu no longer apply.

## D20: AutoRun Enhanced (2026-12-24, owner's call)

DayZ on PC has no autorun. This mod was chosen from more than 20 because its author says it is updated for DayZ 1.30, and it slows to a jog when stamina runs out. Players double-tap Shift, or assign a key of their own.

While it is on, a player's movement is steadier than hand-held running. The recorder should note when it is in use, if the mod allows that.

## D21: No-build zones copied from Northmen (2026-12-25, owner's call)

Building stays open almost anywhere (D14), except in 18 circles around Livonia's military sites. The server is meant to open to strangers later, and to start out as close to Northmen as we can get it. A large group could otherwise wall off a site that everyone needs. Smaller circles, fitted to the buildings, were considered and turned down for that reason.

This uses a feature of Advanced Groups, so it needs no new mod. The circles were measured from Northmen's Livonia map and compared with the building positions in `mapgrouppos.xml`. The measurements are good to about 100 m. Borek and Kopa were shifted slightly so that all their barracks are inside. Two of Northmen's 20 circles were left out, because there is almost nothing there on our map.

Amends D15: this one Advanced Groups file is in the repo, so that the zones are reviewed and recorded like other settings. Each start replaces the server's copy.

## D22: Flags protect bases, and only raid tools break in (2026-12-25, owner's call)

Modeled on Northmen, using mods and settings only: the owner does not want custom game scripts. `SERVER-GUIDE-FOR-PLAYERS.md` has the rules.

- **Weapons never damage bases, with or without a flag.** The owner wanted them to work on bases without a flag. The flag extension only blocks actions, such as dismantling. Damage has one switch for the whole server, so telling the two apart would need a script.
- **Code locks are DayZ's own, with RaG Core's additions.** Northmen appear to use Code Lock (1646187754), but it no longer works with RaG BaseBuilding on DayZ 1.30. LBmaster's Better Codelock changes the same DayZ lock and would add little. Combination locks no longer appear as loot.
- **No locks on MMG storage** (owner's call). A locked container could never be raided: MMG's raid driver only works with Code Lock, and RaG's raid saw does not recognize locks on it. The base is the protection instead. MMG's `EnableAttach` setting hides the lock's slot but does not refuse a lock outright, and a lock that is already fitted stays until someone removes it.
- **RaG gives its doors and gates special names for Breachingcharge,** depending on what has been built: `RaG_BB_Door_Metal`, `RaG_BB_FloorHatch`, and `RaG_BB_Gate_Frame` even for a finished double gate. A name that is missing from `breachingcharge.json` can't be raided, and nothing reports it.
- **Tents and barrels are protected from weapons too.** Otherwise a tent with a code lock could be blown up at any hour. This has one switch for the whole server as well.
- **One flag per group, falling in 5 days.** Northmen's figure isn't published. `GroupLevels.json` moved into the repo with it, because it adds to the number of flags.

*Later updated by: D28, D32, D34*

## D23: Scheduled restarts open and close raiding (2026-12-25, owner's call)

None of these mods has raid hours that work here, so the settings are swapped at a restart. `manage.py` closes DayZ at the next time in `schedule.toml`, Docker starts it again, and that start loads the settings for the new hour. Nothing on the host needs setting up. If DayZ hangs while closing, it is killed after 90 seconds.

The plan was for charges to work on unprotected bases at any hour, by leaving them to the flag extension. That turned out to be impossible: charges are placed with an action of their own, which the extension does not check. So raid hours apply to every base.

Amends D17: the game clock now carries on over a restart. Otherwise five restarts a day would keep resetting it to the real time, and nights would come irregularly.

*Later updated by: D26*

## D24: Zens Tire Rack (2026-12-25, owner's call)

Storage for car wheels. It was last updated in 2023, so watch it after DayZ updates.

## D25: A backup at every restart (2026-12-25, owner's call)

The daily snapshot copies the disk while the game is running, so it can catch DayZ halfway through saving. Just before each start the world is saved and nothing is writing to it, so `manage.py` copies it then, together with the mods' data (groups, who may open which code lock, admins) and without the logs. The newest 70 copies are kept, which is two weeks of scheduled restarts. A start within an hour of the last copy makes no new one, so a server that keeps failing can't push out the good ones. If a copy fails, the game starts anyway, with a warning in the container's log.

The snapshots stay, because these copies are on the same disk as the world.

## D26: Our own mod for chat (2026-12-25, owner's call)

[DayZ Chat Commands](https://github.com/fthiess/dayz-chat-commands) logs chat, to identify abusive players, and adds chat commands. The owner wanted a command channel that the NPC project can use too, so it has its own repo. (It was called Woodrow Commands for its first day.)

**Alternatives looked at:** CFTools Cloud needs the server's remote control open to the internet, and keeps players' data with a third party. VPPAdminTools would replace the present admin tools. dzo-chatcmd recognizes players only by name. None of them can switch raiding without a script of ours. LBmaster's chat is made to be extended, and gives a player's real identity.

**It replaces the settings swap in D23.** The mod checks raid hours itself, when a tool is used. That also allows what D22 and D23 could not: charges and the raid saw work on unprotected bases at any hour. Raiding still opens and closes at the scheduled restarts, and an admin's change lasts until the next one.

It loosens D22's rule against game scripts, for this mod only. Weapons still never damage bases.

## D27: Our mod warns about restarts and removes old locks (2026-12-26, owner's call)

**Warnings:** everyone is told 10, 5 and 2 minutes before a scheduled restart. This replaces the countdown in DayZ's own `messages.xml` (D23), whose times can't be chosen.

**Combination locks:** D22 stopped them from spawning, but 39 were still lying in the saved world a day later, some with most of their lifetime left. The mod removes them at each start. A lock that somebody fitted or carries stays.

## D28: Small changes after the first real play (2026-12-26, owner's call)

- **`./dayz say "..."` shows everyone a chat message.** It hands a file to our mod, which looks every second. DayZ's remote control (BattlEye RCon) could do this too, but would add a password and a network port.
- **`!restart`, `!restart 15` and `!restart now` for admins.** The mod only asks: it makes a file, and `manage.py` closes DayZ exactly as at a scheduled restart, and kills it if it hangs. For this, `manage.py` now stays running beside DayZ instead of handing over to `timeout`. If the scheduled restart comes first, the command changes nothing.
- **More words for `!raid open` and `!raid close`,** because the exact ones are easy to forget.
- **Flags drop in 7 days instead of 5.**
- **Subgroups hold 10 players instead of 5.** Players see each other and their markers on the map only within a subgroup. LBmaster can also share these across the whole group (`enableSubGroupSharedPlayerMapMarker` and `enableSubGroupSharedPingMapMarker`); that is off.
- **A bandage takes 1 slot instead of 2.** Players' games need this too, so it is a small addon of our own, `workshop/WoodrowTweaks`, inside Woodrow Serverpack. It has its own signing key, which is not in git.

## D29: Real Names (2026-12-26, owner's call)

The owner wanted real weapon names (Glock, not Mlock). This mod changes only names, and was the only one compared whose notes mention DayZ 1.30. It is new and has few users. SotaRealNames covers just weapons and vehicles, but was last updated in April 2025. RealNames is the most popular, but dates from 2022, and users report that scopes can no longer be repaired with it.

## D30: First person only (2026-12-27, owner's call)

Third person is off for everyone (`disable3rdPerson` in `serverDZ.cfg`). Until now it was allowed, as in stock DayZ. The crosshair stays.

## D31: Authors' loot tables are read from their mods (2026-12-27, owner's call)

Amends D16. The tables were copies in this repo, but the mods' authors don't allow their files to be passed on, and the repo is meant to be public. Each start now reads the author's table from the installed mod and makes our changes, which are listed in `config/loot/authors.toml`.

So an update to a mod also updates its table. New items appear by themselves, in the author's amounts. Mounts & Sights only links to its table on the web, so `./dayz update` downloads that once and refuses a version we haven't looked at.

The result was compared with the tables the server was using: the same items, in the same amounts, places and tiers.

## D32: More car covers and code locks, and a guide for players (2026-12-27, owner's call)

- **CarCover:** 30 civilian nets, at least 15. The 15 in D16 was a guess, and low for the roughly 43 vehicles that can be covered.
- **Digital code locks:** 120, at least 80, which is DayZ's total for its three kinds of lock. D22 removed the two combination locks without replacing them, which left 35 locks in place of 120.
- **The server list links to `SERVER-GUIDE-FOR-PLAYERS.md`** (called `SERVER-SETUP.md` until now) instead of giving the raid hours. The recording notice stays in the description.

## D33: Cars are kept for 45 days after uncovering (2026-12-30, owner's call)

The first car that anyone uncovered was deleted five minutes later, with nobody else online. Its driver had driven it a short way, got out, and walked about 130 m.

CarCover deletes a car when it is covered and creates a new one when it is uncovered. DayZ keeps the cars it places itself according to `events.xml`, but a car created by a script gets the lifetime in `types.xml`: 3 seconds, or 30 minutes for `Offroad_02`. CarCover sets 45 days when it creates the car. Using the car then probably resets that to the value in `types.xml`, and the car lasts only while a player is near (`CleanupAvoidance` is 100 m). DayZ does not log its reason, so this rests on the settings, the mods' code, the timing, and [other server owners' reports](https://steamcommunity.com/app/221100/discussions/0/4413047330427089832).

`vehicles.xml` therefore repeats DayZ's entries for the 16 vehicles of its own that CarCover can cover, with a lifetime of 45 days. That is the value CarCover uses for a covered car.

Tested in the game on 2026-12-31: an uncovered car that had been driven was still there after nearly 15 minutes with its driver up to 250 m away, and another after two restarts.

- **Side effect:** DayZ may not count an uncovered car as one of its own, and place another. The number of cars could slowly grow, and abandoned ones now stay for 45 days.
- **Not included:** boats and motorbikes, which can't be covered. One that an admin creates may still disappear.

## D34: One raid saw per code lock, and storage that lasts (2027-01-01, owner's call)

Two settings did not do what was meant. Both were found by reading the mods' code, before anyone ran into them.

- **Raid saw:** `DigitalCodeLockRaidToolDamage` is now 20 instead of 100. RaG Core applies it after each of the five rounds, not once per lock, and a raid saw has 100 health. So every round ruined a saw, and a new lock took five, with about four in the whole world. Now one saw in perfect condition lasts for one lock.
- **Storage:** the two old safes, the old table, the wall shelf and the olive metal crate now last 10 days without use, like the author's other storage, instead of 4 hours. A flag refreshes things only once a day (`flagLifetimeRefreshTime`), so it could not save them, and everything in them would have been lost. `authors.toml` has a new key for this, `lifetimes`. Kits keep the author's 4 hours.
