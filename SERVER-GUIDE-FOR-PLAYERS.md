# Player guide to Woodrow's DayZ server

What is different here from ordinary DayZ: the mods, the rules for bases and raiding, the keys, the loot and the no-build zones. Numbers such as D22 point to the reasons, in `DECISIONS.md`. The last sections are mostly for whoever runs the server.

## At a glance

| | |
|---|---|
| Map | Livonia, DayZ 1.30 |
| Players | Up to 20, with a password |
| Day and night | 5 hours of day, then 1 hour of night, in real time (night is a sixth of the time, instead of almost a third) |
| Rain | About 8% of the time (much less than default for Livonia) |
| Building | [Build Anywhere](https://www.reddit.com/r/dayz/comments/149j2rg/enable_build_anywhere/): allowed almost anywhere, except in no-build zones shown on the map |
| View | First person only, with crosshair |
| Raiding | Bases with a raised flag only at set hours, and only with charges or a raid saw |
| Restarts | 2 AM, 8 AM, 2 PM, 6 PM and 10 PM, Mountain Time |
| Groups | Up to 20 members in all, free. They can split into up to 6 subgroups of at most 10 |
| Locks | Digital code locks only, no combination locks |
| Recording | What you do and what you type in chat are logged. What you do will be used to train AI NPCs for a hobby mod |

## Mods

Players need all of these. The DayZ launcher offers to install them when joining.

| Mod | What it adds | Our changes | Why |
|---|---|---|---|
| [Community Framework](https://steamcommunity.com/sharedfiles/filedetails/?id=1559212036) | Library for other mods | None | D12 |
| [Community Online Tools](https://steamcommunity.com/sharedfiles/filedetails/?id=1564026768) | Admin tools: teleport, heal, spawn, weather | None | D12 |
| [Server Information Panel](https://steamcommunity.com/sharedfiles/filedetails/?id=1680019590) | Welcome panel | Our welcome text, the notice that players are recorded, whether raiding is allowed now, and the rules for bases | D12, N4, D23 |
| [Woodrow Serverpack](https://steamcommunity.com/sharedfiles/filedetails/?id=3861980213) | LBmaster's [Core](https://lbmaster.de/product.php?id=17), [Advanced Groups](https://lbmaster.de/product.php?id=4) (groups, shared map markers, compass), its Flag Pole Extension, [Earplugs](https://lbmaster.de/product.php?id=10), and our own small changes (`workshop/WoodrowTweaks`) | One free group level: 20 members in 6 subgroups of up to 10, and one flag. Bandages take 1 slot instead of 2. Flag rules below. Two example markers removed | D15, D16, D22, D28 |
| [RaG Core](https://steamcommunity.com/sharedfiles/filedetails/?id=3556131153) | Library for RaG BaseBuilding, and a better version of DayZ's digital code lock | Code locks can be raided, and work on tents and DayZ's own gates | D16, D22 |
| [RaG BaseBuilding](https://steamcommunity.com/sharedfiles/filedetails/?id=3157695626) | Bases from walls, floors, roofs, stairs and gates | Building anywhere turned on. Weapons do not damage structures | D16, D22 |
| [Uncuepas Civilian Clothing](https://steamcommunity.com/sharedfiles/filedetails/?id=1762444175) | Clothing in new colors | Loot table written by us | D16 |
| [WindstridesClothingPack](https://steamcommunity.com/sharedfiles/filedetails/?id=1797720064) | Clothing and bags | Half the author's loot | D16 |
| [MMG Base Storage](https://steamcommunity.com/sharedfiles/filedetails/?id=3210162677) | Lockers, crates and gun racks | Loot table tidied for Livonia. *Important: Code locks can't be fitted to MMG storage due to an incompatibility. To be protected, storage must be inside a protected base*. | D16, D22 |
| [Mounts & Sights](https://steamcommunity.com/sharedfiles/filedetails/?id=3322252091) | Weapon mounts and sights | Loot table adjusted for Livonia | D16 |
| [CarCover](https://steamcommunity.com/sharedfiles/filedetails/?id=2303483532) | Covers that protect a parked car | 30 civilian nets instead of 120 of three kinds. Cars are kept for 45 days after they are uncovered; see below | D16, D32, D33 |
| [AutoRun Enhanced](https://steamcommunity.com/sharedfiles/filedetails/?id=3619921833) | Running without holding a key | None | D20 |
| [Breachingcharge](https://steamcommunity.com/sharedfiles/filedetails/?id=1827241477) | Explosive charges for raiding | Only gates, doors and hatches; [Northmen's timings](https://thenorthmendayz.com/raiding-guides/) | D22 |
| [Breachingcharge Fixes](https://steamcommunity.com/sharedfiles/filedetails/?id=3822959525) | Makes Breachingcharge work on DayZ 1.30 | None | D22 |
| [Zens Tire Rack](https://steamcommunity.com/sharedfiles/filedetails/?id=3015212770) | A rack for 8 wheels, crafted from 30 nails and a metal sheet | None | D24 |
| [Real Names](https://steamcommunity.com/sharedfiles/filedetails/?id=3784735085) | Real names for weapons, vehicles, some clothing and some food | None | D29 |

### Our own mods

[DayZ Chat Commands](https://github.com/fthiess/dayz-chat-commands) runs only on the server, so players don't download it (D26). It is not on the Workshop: `server/config/our-mods.txt` names the exact version, and `scripts/deploy.sh` fetches it.

| Type in chat | Who | What it does |
|---|---|---|
| `!raid` | Anyone | Says whether raiding is allowed |
| `!raid open` (or `start`, `begin`, `on`) | Admins | Allows raiding until the next restart |
| `!raid close` (or `end`, `off`, `stop`) | Admins | Stops raiding until the next restart |
| `!raid auto` | Admins | Goes back to the raid hours |
| `!restart` | Admins | Restarts the server in 10 minutes, with warnings. `!restart 15` waits 15 minutes, and `!restart now` tells everyone and restarts |
| `!help` | Anyone | Lists the commands |

A command that doesn't exist, or that the player may not use, gets an answer that says so. The mod also logs all chat, including group chat, for 90 days, and warns everyone 10, 5 and 2 minutes before a scheduled restart. At each start it removes combination locks left lying in the world (D27). `./dayz say "..."` on the server shows everyone a chat message (D28).

Not used: MoreAdminLogs (D13).

### Keys

These are the defaults. Players can change most of them in Options, under Controls.

| Key | What it does |
|---|---|
| Double-tap left Shift | Start or stop autorun; one tap while running changes the pace |
| N | Earplugs in or out |
| Pause/Break | Welcome panel |
| End | Activate/deactivate COT (admins only) |
| Y | (Only when COT active) Brings up Admin tools menu (admins only) |
| Insert | (Only when COT active) Activate/deactivate freelook mode (flying) (admins only) |
| H | (Only when COT active) Teleport to the location in the crosshairs (admins only) |
| Delete | (Only when COT active) Delete the object in the crosshairs (admins only) |
| U, then I | Advanced Groups' admin mode, then its admin menu (admins only) |

## Loot added or changed by mods

DayZ's own loot is unchanged, except that digital code locks replace combination locks (`locks.xml`). "Amount" is how many of the mod's items the game tries to keep in the world. Tables that come from a mod's author are read from the mod at each start, with our changes from `authors.toml` (D31).

| Loot table | Amount | Compared with the author's |
|---|---|---|
| `windstride.xml` | 559 | Half |
| `uncuepa_clothing.xml` | 456 | The author gives none. Three of each, found where the matching normal item is found |
| `mmg_storage.xml` | 109 | Same, without names that Livonia or the mod no longer has. The old safes, old table, wall shelf and olive metal crate last 10 days without use, like the other storage, instead of 4 hours |
| `mounts_and_sights.xml` | 91 | Same |
| `carcover.xml` | 30 | Reduced from 120 |
| `raiding.xml` | 64 | Written by us: 4 raid saws and the ingredients for charges |
| `tire_rack.xml` | 0 | Same. Players craft it |
| `rag_basebuilding.xml` | 10 | Same. This is the RaG building book; players craft the kits |

Items meant for Tier 4 areas appear in Tier 3, because Livonia has no Tier 4.

### Digital code locks instead of combination locks

DayZ's two combination locks (3 and 4 digits) no longer appear, and any left lying in the world are removed at each start (D22, D27). DayZ's own digital code lock takes their place. The game keeps up to 120 of them in the world, in industrial and farm buildings: as many as DayZ's three kinds of lock together (D32). They fit DayZ's gates, RaG's gates and doors, and tents, but not MMG storage. The raid saw is the way to break one; see **Flags and raiding**.

### Cars that have been covered

CarCover removes a car when it is covered, and makes a new one when it is uncovered. DayZ would delete that new car soon after its driver walked away, with everything in it. `vehicles.xml` keeps such cars, and cars that an admin creates, for 45 days without use instead (D33). It covers the 16 vehicles of DayZ's own that can be covered, not boats or motorbikes.

## Changes to how the game plays

| What | DayZ's normal | Here | Where | Why |
|---|---|---|---|---|
| View | First or third person | First person only, for everyone | `serverDZ.cfg` | D30 |
| Time | A full day takes 2 hours: about 1 hour 24 minutes of day and 36 minutes of night | The clock runs 3.34 times real time by day and 7.3 times by night. Night is 20:21 to 3:39 game time | `serverDZ.cfg` | D17 |
| Rain | About 14% of the time | About 8%: two or three showers of about 12 minutes in 6 hours | `weather.xml` | D18 |
| Other weather | Livonia's own rules; wind follows the clouds | DayZ picks at random within limits; heavy clouds are capped; each restart begins with fresh weather | `weather.xml` | D18 |
| Starting gear | A bandage, a glowstick, and the clothes chosen in the main menu | Kitchen knife, white glowstick, bandage and potato, with a random T-shirt, jeans and shoes | `loadout.json` | D19 |
| Building | Limits on slopes, overlaps, roofs and so on | [Build Anywhere](https://www.reddit.com/r/dayz/comments/149j2rg/enable_build_anywhere/): all of these checks are off | `gameplay.json` | D14 |
| Damage to bases | Weapons, explosives and tools break walls, gates, tents and barrels | None of them do, anywhere | `gameplay.json`, `RaG_BaseBuilding.json` | D22 |
| Flags | A full flag takes 40 days to drop, and protects nothing from raiders | 7 days, and it protects the base | `PlotpoleConfig.json` | D22, D28 |
| No-build zones | None | 18 circles around military sites, listed below | `NoBuildZones.json` | D21 |

The time of day carries on from where it was after each restart.

### Flags and raiding

A group's flag protects everything within 60 m, and 30 m up and down. Each group can have one, at least 220 m from any other. It takes 7 days to drop from the top, so someone has to raise it every few days. The area must not overlap a no-build zone.

| | Flag raised | No flag, or fully lowered |
|---|---|---|
| Guns, grenades, swung tools | No effect | No effect |
| Dismantling and chainsaws | Group members only | Anyone |
| Building and placing things | Group members only; anyone may place land mines, bear traps and tripwires | Anyone |
| Lowering the flag | Group members only | Anyone may claim it |
| Breaching charges | In raid hours | At any hour |
| Raid saw on code locks | In raid hours | At any hour |

| Raid tool | Works on | How |
|---|---|---|
| Homemade charge | Wooden gates, doors and hatches, including RaG's: 1. Half-metal gates: 2 | Gunpowder is charcoal and sulfur. 5 gunpowder and a burlap sack make an explosive; add a handheld radio |
| Heavy charge | Any gate or door, including full metal: 1 | 2 C4 sticks and duct tape; add a detonator, then an electronic repair kit |
| Raid saw | Code locks on gates, doors and tents: 15 minutes, in 5 rounds. The lock is used up, and so is a saw in perfect condition. A damaged saw may not last that long; a sharpening stone repairs it | Found at top military sites. Ordinary hacksaws don't work |

Charges take 3 seconds to place and 5 minutes to go off. Hands, a screwdriver or pliers can defuse one in 20 seconds. MMG lockers, crates and gun racks can't have locks, so anyone who gets into a base can open them.

**Raid hours** are in `schedule.toml`, in Mountain Time: Monday to Friday 2 PM to 10 PM, Saturday and Sunday 8 AM to 10 PM. Two chat messages, two minutes after joining and then every hour, say whether raiding is allowed now and give the hours. `!raid` answers at any time. The welcome panel (Pause/Break) shows what the hours say, not what an admin has changed.

### No-build zones

Copied from the [Northmen Livonia server](https://thenorthmendayz.com/livonia-guide2/). Inside these circles nobody can place kits, tents, storage or flags. Land mines, bear traps and fireplaces are allowed. Players see the circles on the group map. Admins are exempt only while Advanced Groups' admin mode is on (**U**).

Towns are open for building, including their police stations, clinics and fire stations. Positions are map coordinates in meters, east then north.

| Zone | Center | Radius |
|---|---|---|
| Dambog | 730, 1210 | 705 m |
| Lukow airfield | 4020, 10350 | 755 m |
| Radunin | 7570, 6210 | 705 m |
| Swarog | 5100, 2190 | 400 m |
| Branzow | 2210, 11040 | 450 m |
| Krsnik | 7830, 9820 | 475 m |
| West of Tarnow | 8220, 10930 | 300 m |
| Borek | 9850, 8520 | 190 m |
| Lembork | 8990, 6660 | 250 m |
| Northwest of Rodzanica | 7490, 2700 | 365 m |
| Nidek | 6450, 8190 | 190 m |
| Adamow | 4430, 6740 | 225 m |
| Nadbor | 5610, 3760 | 190 m |
| East of Nadbor | 9920, 3870 | 250 m |
| Rodzanica | 8910, 2050 | 165 m |
| Kopa prison | 5530, 8750 | 90 m |
| Sarnowek | 4460, 4810 | 165 m |
| Polana | 3310, 2050 | 150 m |

## Settings left as DayZ has them

These are listed because people ask about them.

| Setting | Value | What it means |
|---|---|---|
| Night lighting | `lightingConfig` 0 | The brighter of DayZ's two ordinary nights. 1 is much darker. With `cfggameplay.json` in use, change it in `gameplay.json`, under `WorldsData` |
| Personal light | Off | No faint glow around players at night. Set in `gameplay.json` |
| Crosshair | Allowed | |
| Voice chat | On | Not collected for training (D7) |

## Running the server

The files in `server/config/` are what the server actually uses; this page describes them. Update it in the same change as the settings. A test fails if a mod is missing from it.

| Setting | Value | Why |
|---|---|---|
| Slots | 20 | Friends only for now |
| Mod signatures | Checked | Required by Bohemia's hosting rules |
| Built-in admin log | Everything it offers, including each player's position every 5 minutes | D7 |
| Chat log | `DayZChatCommands/Logs` in the profiles folder, one file a day, kept for 90 days | D26 |
| Recording notice | In chat every 5 minutes, and in the welcome panel | D7, N4 |
| Backups | The world and the mods' data at every scheduled restart, kept for two weeks, and the whole disk daily | D25 |
| Clock for logs | Mountain Time | D10 |

## Settings that are not in this repo

These are on the data disk, and so in the daily snapshots:

- **Admins**, because the files contain player IDs. See **Adding an admin** in `HANDOVER.md`.
- **Most of Advanced Groups' settings**, because admins can change them in the game. See the README. The exceptions are the no-build zones, flags and group levels: they are in this repo, and changes made to them in the game are lost at the next start.
- **Default settings files** that CarCover, RaG Core and AutoRun Enhanced made for themselves. We have not changed them.
- **Passwords**, in `secrets.env`.
