#!/usr/bin/env python3
"""Install, update and run the DayZ server inside its container.

Usually called through the ./dayz script on the server. Standard library only.
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import signal
import string
import struct
import subprocess
import sys
import tarfile
import time as clock_time
import tomllib
import urllib.request
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

SERVER_APP = "223350"
WORKSHOP_APP = "221100"
GAME_PORT = 2302
STEAM_ATTEMPTS = 3
SAFE_VALUE = re.compile(r"[A-Za-z0-9._-]+")
SAFE_FOLDER = re.compile(r"@[a-z0-9_-]+")
TERMINAL_CODE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
MISSION = re.compile(r'^\s*template\s*=\s*"([A-Za-z0-9._-]+)"', re.MULTILINE)
# Our folder inside the mission, for the files that DayZ has to be pointed to.
OUR_FOLDER = "woodrow"
# Files that Steam restores on every update, and that each start rewrites.
ORIGINALS = ("cfggameplay.json", "cfgeconomycore.xml", "cfgweather.xml", "db/messages.xml")
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# How long DayZ may take to save and close at a restart. Same as stop_grace_period.
SAVE_SECONDS = 90
# Copies of the world, made just before a start. 70 is two weeks of scheduled restarts.
BACKUPS_KEPT = 70
# A server that keeps failing to start must not push out the good copies.
BACKUP_GAP = timedelta(hours=1)
CHAT_DAYS = 90  # how long the chat log is kept
SAY_LENGTH = 200  # characters in one message to the players
XML_HEADER = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
# What to use instead, on maps that do not have it.
OTHER_TIER = {"Tier4": "Tier3"}
SAY_WAIT = 10  # seconds; our mod looks for a message every second
PUBLISHED_ID = re.compile(r"(publishedid\s*=\s*)\d+")
VDF_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')


class ServerError(Exception):
    """A problem to report to the operator without a traceback."""


@dataclass(frozen=True)
class Mod:
    id: int
    folder: str
    side: str
    why: str


@dataclass(frozen=True)
class AuthorTable:
    """A loot table that a mod's author publishes, and our changes to it."""

    name: str
    file: str = ""  # inside the installed mod
    url: str = ""  # instead of file
    sha256: str = ""
    scale: float = 1
    skip: list[str] = field(default_factory=list)
    amounts: dict[str, list[int]] = field(default_factory=dict)  # item to nominal and min
    lifetimes: dict[str, int] = field(default_factory=dict)  # seconds without use until DayZ deletes it


@dataclass(frozen=True)
class Schedule:
    """Restarts and raid hours, in the container's time zone."""

    restarts: list[time]
    raiding: dict[int, tuple[time, time]]  # weekday (Monday is 0) to opening and closing time

    def next_restart(self, now: datetime) -> datetime:
        times = [
            datetime.combine(now.date() + timedelta(days=day), restart)
            for day in (0, 1)
            for restart in self.restarts
        ]
        return min(moment for moment in times if moment > now)

    def raiding_open(self, now: datetime) -> bool:
        hours = self.raiding.get(now.weekday())
        return hours is not None and hours[0] <= now.time() < hours[1]

    def next_change(self, now: datetime) -> datetime | None:
        """Return when raiding next opens or closes."""
        times = [
            datetime.combine(day, moment)
            for day in (now.date() + timedelta(days=offset) for offset in range(8))
            for moment in self.raiding.get(day.weekday(), ())
        ]
        return min((moment for moment in times if moment > now), default=None)


@dataclass(frozen=True)
class Paths:
    data: Path
    config: Path

    @property
    def server(self) -> Path:
        return self.data / "server"

    @property
    def workshop(self) -> Path:
        return self.data / "workshop"

    @property
    def profiles(self) -> Path:
        return self.data / "profiles"

    @property
    def versions(self) -> Path:
        return self.data / "versions"

    @property
    def backups(self) -> Path:
        return self.data / "backups"

    @property
    def steam_home(self) -> Path:
        return self.data / "steam"

    def workshop_item(self, mod: Mod) -> Path:
        return self.workshop / "steamapps/workshop/content" / WORKSHOP_APP / str(mod.id)


# --- Configuration -----------------------------------------------------------


def load_mods(path: Path) -> list[Mod]:
    """Read and validate mods.toml."""
    try:
        entries = tomllib.loads(path.read_text(encoding="utf-8")).get("mod", [])
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ServerError(f"Cannot read {path}: {error}") from error

    mods: list[Mod] = []
    for number, entry in enumerate(entries, start=1):
        try:
            mod = Mod(**entry)
        except TypeError as error:
            raise ServerError(f"Mod {number}: needs exactly id, folder, side and why") from error
        if type(mod.id) is not int or mod.id <= 0:
            raise ServerError(f"Mod {number}: id must be a Workshop number")
        if not isinstance(mod.folder, str) or not SAFE_FOLDER.fullmatch(mod.folder):
            raise ServerError(f"Mod {number}: folder must look like @name, in lowercase")
        if mod.side not in ("both", "server"):
            raise ServerError(f'Mod {number}: side must be "both" or "server"')
        if not mod.why:
            raise ServerError(f"Mod {number}: say why it is installed")
        mods.append(mod)

    for name in ("id", "folder"):
        values = [getattr(mod, name) for mod in mods]
        if len(values) != len(set(values)):
            raise ServerError(f"Two mods share the same {name}")
    return mods


def load_schedule(path: Path) -> Schedule | None:
    """Read schedule.toml. Without it, the server never restarts itself and raiding is always open."""
    if not path.exists():
        return None
    try:
        settings = tomllib.loads(path.read_text(encoding="utf-8"))
        restarts = sorted(time.fromisoformat(text) for text in settings.pop("restarts"))
        raiding = {
            DAYS.index(day): (time.fromisoformat(opens), time.fromisoformat(closes))
            for day, (opens, closes) in settings.pop("raiding", {}).items()
        }
    except (OSError, tomllib.TOMLDecodeError, KeyError, ValueError, TypeError, AttributeError) as error:
        raise ServerError(f"Cannot read {path.name}: {error}") from error
    if settings or not restarts:
        raise ServerError(f"{path.name}: needs restarts, and may have raiding, but nothing else")
    for day, (opens, closes) in raiding.items():
        if opens >= closes:
            raise ServerError(f"{path.name}: raiding on {DAYS[day]} must close later the same day")
        if not {opens, closes} <= set(restarts):
            raise ServerError(f"{path.name}: raiding on {DAYS[day]} must open and close at a restart")
    return Schedule(restarts, raiding)


def require_value(env: dict[str, str], name: str) -> str:
    """Return a setting from secrets.env, refusing blanks and unsafe characters."""
    value = env.get(name, "")
    if not SAFE_VALUE.fullmatch(value):
        raise ServerError(f"{name} in secrets.env is blank or has characters other than A-Z a-z 0-9 . _ -")
    return value


def render_config(template: str, env: dict[str, str]) -> str:
    """Fill the passwords into serverDZ.cfg."""
    values = {name: require_value(env, name) for name in ("SERVER_PASSWORD", "ADMIN_PASSWORD")}
    try:
        return string.Template(template).substitute(values)
    except (KeyError, ValueError) as error:
        raise ServerError(f"serverDZ.cfg has an unknown or malformed placeholder: {error}") from error


def merge_settings(base: dict, changes: dict, where: str = "gameplay.json") -> dict:
    """Return `base` with `changes` applied, refusing settings that `base` does not have.

    DayZ silently ignores a setting it does not know, so a typo, or a name changed
    by a DayZ update, would otherwise go unnoticed.
    """
    merged = dict(base)
    for key, value in changes.items():
        if key not in base:
            raise ServerError(f"{where}: DayZ's cfggameplay.json has no setting {key}")
        if isinstance(base[key], dict) != isinstance(value, dict):
            raise ServerError(f"{where}: {key} has the wrong shape")
        merged[key] = (
            merge_settings(base[key], value, f"{where}: {key}") if isinstance(value, dict) else value
        )
    return merged


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ServerError(f"Cannot read {path}: {error}") from error


def mission_folder(paths: Paths, server_config: str) -> Path:
    match = MISSION.search(server_config)
    if not match:
        raise ServerError("serverDZ.cfg does not name a mission template")
    return paths.server / "mpmissions" / match[1]


def original_file(mission: Path, name: str) -> Path:
    path = Path(name)
    return mission / f"{path.stem}.original{path.suffix}"


def save_originals(paths: Paths, server_config: str) -> None:
    """Keep DayZ's own copies of the files we change. Steam has just restored them."""
    mission = mission_folder(paths, server_config)
    for name in ORIGINALS:
        shutil.copyfile(mission / name, original_file(mission, name))


def read_original(paths: Paths, server_config: str, name: str) -> str:
    original = original_file(mission_folder(paths, server_config), name)
    if not original.exists():
        raise ServerError(f"DayZ's original {name} is missing. Run `./dayz update`.")
    return original.read_text(encoding="utf-8-sig")


def gameplay_settings(paths: Paths, server_config: str) -> dict:
    """Combine DayZ's own gameplay settings with gameplay.json and the starting gear."""
    original = json.loads(read_original(paths, server_config, "cfggameplay.json"))
    settings = merge_settings(original, read_json(paths.config / "gameplay.json"))
    if (paths.config / "loadout.json").exists():
        # DayZ's file does not list this setting, so merge_settings would refuse it.
        settings["PlayerData"]["spawnGearPresetFiles"] = [f"{OUR_FOLDER}/loadout.json"]
    return settings


def read_types(path: Path, repeats: bool = False) -> ElementTree.Element:
    """Read a loot table, refusing mistakes that DayZ would ignore."""
    try:
        root = ElementTree.parse(path).getroot()
    except (OSError, ElementTree.ParseError) as error:
        raise ServerError(f"Cannot read {path}: {error}") from error
    names = [item.get("name", "").lower() for item in root]
    if root.tag != "types" or any(item.tag != "type" for item in root) or "" in names:
        raise ServerError(f"{path.name}: expected <types> holding only named <type> entries")
    if not repeats and len(names) != len(set(names)):
        raise ServerError(f"{path.name}: lists an item twice")
    return root


def read_weather(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
        if ElementTree.fromstring(text.encode()).tag != "weather":
            raise ServerError(f"{path.name}: expected <weather>")
    except (OSError, ElementTree.ParseError) as error:
        raise ServerError(f"Cannot read {path}: {error}") from error
    return text


def own_loot(paths: Paths) -> dict[str, str]:
    """Return the loot tables that are in this repo, by file name."""
    tables = {}
    for file in sorted((paths.config / "loot").glob("*.xml")):
        read_types(file)
        tables[file.name] = file.read_text("utf-8")
    return tables


def load_author_tables(path: Path) -> list[AuthorTable]:
    """Read and validate authors.toml."""
    if not path.exists():
        return []
    try:
        entries = tomllib.loads(path.read_text(encoding="utf-8"))
        tables = [AuthorTable(name, **entry) for name, entry in entries.items()]
    except (OSError, tomllib.TOMLDecodeError, TypeError) as error:
        raise ServerError(f"Cannot read {path.name}: {error}") from error
    for table in tables:
        if bool(table.file) == bool(table.url) or bool(table.url) != bool(table.sha256):
            raise ServerError(f"{path.name}: {table.name} needs either file, or url and sha256")
        if table.file and (not SAFE_FOLDER.fullmatch(table.file.split("/")[0]) or ".." in table.file):
            raise ServerError(f"{path.name}: {table.name}: file must be inside a mod's folder")
        if (path.parent / f"{table.name}.xml").exists():
            raise ServerError(f"{path.name}: there is also a {table.name}.xml")
        if any(not isinstance(pair, list) or len(pair) != 2 for pair in table.amounts.values()):
            raise ServerError(f"{path.name}: {table.name}: amounts are [nominal, min]")
        if any(type(seconds) is not int or seconds <= 0 for seconds in table.lifetimes.values()):
            raise ServerError(f"{path.name}: {table.name}: lifetimes are whole seconds")
    return tables


def author_file(paths: Paths, table: AuthorTable) -> Path:
    return paths.server / (table.file or f"loot-tables/{table.name}.xml")


def download_author_tables(paths: Paths) -> None:
    """Fetch the tables that no mod contains, unless we already have the right version."""
    for table in load_author_tables(paths.config / "loot/authors.toml"):
        target = author_file(paths, table)
        if not table.url or (
            target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == table.sha256
        ):
            continue
        try:
            # Pastebin refuses Python's default name for itself.
            request = urllib.request.Request(table.url, headers={"User-Agent": "loot-table-download/1.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                content = response.read()
        except OSError as error:
            raise ServerError(f"Cannot download {table.url}: {error}") from error
        found = hashlib.sha256(content).hexdigest()
        if found != table.sha256:
            raise ServerError(
                f"{table.url} has changed. Look at it, then set sha256 in authors.toml to {found}"
            )
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)


def map_limits(mission: Path) -> set[tuple[str, str, str]]:
    """Return the places, tiers, tags and categories that the map has."""
    limits = set()
    for file, attribute in (("cfglimitsdefinition.xml", "name"), ("cfglimitsdefinitionuser.xml", "user")):
        try:
            root = ElementTree.parse(mission / file).getroot()
        except (OSError, ElementTree.ParseError) as error:
            raise ServerError(f"Cannot read {mission / file}: {error}") from error
        # The second file names groups of the first file's entries: <user name="Tier12">.
        for entry in root.iter():
            if attribute == "name" and "name" in entry.attrib:
                limits.add((entry.tag, "name", entry.attrib["name"]))
            elif entry.tag == "user":
                limits.update((child.tag, "user", entry.attrib["name"]) for child in entry)
    return limits


def adapt_table(root: ElementTree.Element, table: AuthorTable, limits: set) -> None:
    """Make our changes to an author's table, and fit it to the map."""
    skip = {name.lower() for name in table.skip}
    amounts = {name.lower(): values for name, values in table.amounts.items()}
    lifetimes = {name.lower(): seconds for name, seconds in table.lifetimes.items()}
    unknown = (skip | set(amounts) | set(lifetimes)) - {item.get("name", "").lower() for item in root}
    if unknown:  # the author may have removed them, which is no reason not to start
        print(f"Warning: {table.name}: the author's table has no {', '.join(sorted(unknown))}", flush=True)
    latest = {item.get("name", "").lower(): item for item in root}  # authors sometimes list one twice
    for item in list(root):
        name = item.get("name", "").lower()
        if name in skip or latest[name] is not item:
            root.remove(item)
            continue
        for index, tag in enumerate(("nominal", "min")):
            number = item.find(tag)
            if name in amounts:
                if number is None:
                    number = ElementTree.SubElement(item, tag)
                number.text = str(amounts[name][index])
            elif number is not None and table.scale != 1:
                number.text = str(math.ceil(int(number.text) * table.scale))
        if name in lifetimes:
            lifetime = item.find("lifetime")
            if lifetime is None:
                lifetime = ElementTree.SubElement(item, "lifetime")
            lifetime.text = str(lifetimes[name])
        nominal, least = item.find("nominal"), item.find("min")
        if table.scale != 1 and nominal is not None and least is not None:
            least.text = str(min(int(least.text), int(nominal.text)))  # some authors have it higher
        seen = set()
        for entry in list(item):
            attribute = next((key for key in ("name", "user") if key in entry.attrib), None)
            if attribute is None:
                continue
            if (entry.tag, attribute, entry.attrib[attribute]) not in limits:
                other = OTHER_TIER.get(entry.attrib[attribute], "")
                if (entry.tag, attribute, other) in limits:
                    entry.set(attribute, other)
            key = (entry.tag, attribute, entry.attrib[attribute])
            if key not in limits or key in seen:
                item.remove(entry)
            seen.add(key)


def loot_tables(paths: Paths, mission: Path) -> dict[str, str]:
    """Return every loot table that we add to DayZ's own, by file name."""
    tables = own_loot(paths)
    authors = load_author_tables(paths.config / "loot/authors.toml")
    limits = map_limits(mission) if authors else set()
    for table in authors:
        file = author_file(paths, table)
        if not file.exists():
            raise ServerError(f"{file} is missing. Run `./dayz update`, or correct authors.toml.")
        root = read_types(file, repeats=True)
        adapt_table(root, table, limits)
        tables[f"{table.name}.xml"] = XML_HEADER + ElementTree.tostring(root, "unicode") + "\n"
    owners: dict[str, str] = {}
    for file, text in sorted(tables.items()):
        for item in ElementTree.fromstring(text.encode()):
            name = item.get("name", "").lower()
            if name in owners:
                raise ServerError(f"{file} and {owners[name]} both list {name}")
            owners[name] = file
    return dict(sorted(tables.items()))


def economy_settings(original: str, files: list[str]) -> str:
    """Point DayZ at our loot tables, in addition to its own."""
    if not files:
        return original
    entries = "".join(f'\t\t<file name="{file}" type="types" />\n' for file in files)
    head, end, tail = original.rpartition("</economycore>")
    if not end:
        raise ServerError("cfgeconomycore.xml does not end as expected")
    return f'{head}\t<ce folder="{OUR_FOLDER}">\n{entries}\t</ce>\n{end}{tail}'


def clock(moment: datetime | time) -> str:
    minutes = f":{moment:%M}" if moment.minute else ""
    return f"{moment.hour % 12 or 12}{minutes} {'AM' if moment.hour < 12 else 'PM'}"


def raid_status(schedule: Schedule | None, now: datetime) -> str:
    """Say whether raiding is allowed. This stays true until the next restart."""
    change = schedule and schedule.next_change(now)
    if schedule is None or schedule.raiding_open(now):
        until = f" until {change:%A} at {clock(change)} Mountain Time" if change else ""
        return f"Raiding is ALLOWED now{until}."
    opens = f" It opens {change:%A} at {clock(change)} Mountain Time." if change else ""
    return f"Raiding is NOT ALLOWED now.{opens}"


def raid_hours(schedule: Schedule | None) -> str:
    """Describe the week's raid hours, joining days in a row that have the same hours."""
    if schedule is None:
        return "Bases can be raided at any time."
    groups: list[tuple[int, int, tuple[time, time]]] = []
    for day, hours in sorted(schedule.raiding.items()):
        if groups and groups[-1][1:] == (day - 1, hours):
            groups[-1] = (groups[-1][0], day, hours)
        else:
            groups.append((day, day, hours))
    if not groups:
        return "Bases with a raised flag cannot be raided. Others can, at any time."
    parts = [
        DAYS[first][:3].title()
        + (f"-{DAYS[last][:3].title()}" if last > first else "")
        + f" {clock(opens)} to {clock(closes)}"
        for first, last, (opens, closes) in groups
    ]
    return (
        f"Bases with a raised flag can only be raided {', '.join(parts)}, Mountain Time. "
        "Others can be raided at any time."
    )


def server_messages(schedule: Schedule) -> str:
    """Write DayZ's chat message: the raid hours.

    DayZ Chat Commands warns about restarts, and says whether raiding is allowed now,
    because an admin can change that.
    """
    root = ElementTree.Element("messages")
    message = ElementTree.SubElement(root, "message")
    for name, value in (("delay", "2"), ("repeat", "60"), ("onconnect", "1")):
        ElementTree.SubElement(message, name).text = value
    ElementTree.SubElement(message, "text").text = raid_hours(schedule)
    ElementTree.indent(root)
    return XML_HEADER + ElementTree.tostring(root, "unicode")


def apply_settings(
    paths: Paths, server_config: str, schedule: Schedule | None = None, now: datetime | None = None
) -> None:
    """Put our settings, loot tables and the mods' settings files where DayZ reads them."""
    mission = mission_folder(paths, server_config)
    settings = json.dumps(gameplay_settings(paths, server_config), indent=2)
    tables = loot_tables(paths, mission)
    economy = economy_settings(read_original(paths, server_config, "cfgeconomycore.xml"), list(tables))
    ours = mission / OUR_FOLDER
    if ours.exists():
        shutil.rmtree(ours)  # holds only copies made by an earlier start
    ours.mkdir()
    for name, text in tables.items():
        (ours / name).write_text(text, "utf-8")
    if (paths.config / "loadout.json").exists():
        shutil.copyfile(paths.config / "loadout.json", ours / "loadout.json")
    (mission / "cfggameplay.json").write_text(settings + "\n", "utf-8")
    (mission / "cfgeconomycore.xml").write_text(economy, "utf-8")
    weather = paths.config / "weather.xml"
    (mission / "cfgweather.xml").write_text(
        read_weather(weather) if weather.exists() else read_original(paths, server_config, "cfgweather.xml"),
        "utf-8",
    )
    messages = read_original(paths, server_config, "db/messages.xml")
    if schedule:
        messages = server_messages(schedule)
    (mission / "db/messages.xml").write_text(messages, "utf-8")
    mod_settings = paths.config / "profiles"
    for source in sorted(mod_settings.rglob("*.json")):
        text = json.dumps(read_json(source), indent=4, ensure_ascii=False)
        # The welcome panel uses these.
        text = text.replace("{raid_status}", raid_status(schedule, now))
        text = text.replace("{raid_hours}", raid_hours(schedule))
        target = paths.profiles / source.relative_to(mod_settings)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", "utf-8")
    raid = {
        "open": schedule is None or schedule.raiding_open(now),
        "status": raid_status(schedule, now),
        "restart": f"{clock(schedule.next_restart(now))} Mountain Time" if schedule else "next time",
        "restart_in": seconds_to_restart(schedule, now) if schedule else 0,
    }
    ours = paths.profiles / "DayZChatCommands"
    ours.mkdir(parents=True, exist_ok=True)
    (ours / "raid.json").write_text(json.dumps(raid, indent=4) + "\n", "utf-8")


def delete_old_chat(paths: Paths, now: datetime) -> None:
    oldest = f"chat-{now - timedelta(days=CHAT_DAYS):%Y-%m-%d}.jsonl"
    for file in (paths.profiles / "DayZChatCommands/Logs").glob("chat-*.jsonl"):
        if file.name < oldest:
            file.unlink()


def back_up_world(paths: Paths, server_config: str, now: datetime) -> Path | None:
    """Copy the world and the mods' data while nothing is writing to them."""
    world = mission_folder(paths, server_config) / "storage_1"
    old = sorted(paths.backups.glob("world-*.tgz"))
    if not world.is_dir():
        return None
    if old and timedelta(0) <= now - datetime.fromtimestamp(old[-1].stat().st_mtime) < BACKUP_GAP:
        return None

    def keep(entry: tarfile.TarInfo) -> tarfile.TarInfo | None:
        name = Path(entry.name).name.lower()
        return None if name in ("logs", "datacache") or name.endswith(".log") else entry

    target = paths.backups / f"world-{now:%Y%m%d-%H%M%S}.tgz"
    partial = target.with_suffix(".partial")
    with tarfile.open(partial, "w:gz", compresslevel=6) as archive:
        for folder in (world, *sorted(item for item in paths.profiles.iterdir() if item.is_dir())):
            archive.add(folder, folder.relative_to(paths.data).as_posix(), filter=keep)
    partial.chmod(0o600)  # it holds player IDs
    partial.rename(target)
    for extra in old[: max(0, len(old) + 1 - BACKUPS_KEPT)]:
        extra.unlink()
    return target


def seconds_to_restart(schedule: Schedule, now: datetime) -> int:
    # astimezone() makes the wait right on the days the clocks change.
    return math.ceil((schedule.next_restart(now).astimezone() - now.astimezone()).total_seconds())


def run_game(command: list[str], folder: Path, seconds: int | None, request: Path) -> int:
    """Run DayZ until it ends or has to close, and return its exit code. Docker then starts it again.

    It has to close after `seconds`, when our mod makes the file `request` (!restart),
    or when Docker stops us. SIGINT makes DayZ save the world first. The kill is for
    when it hangs while closing (HANDOVER.md).
    """
    request.unlink(missing_ok=True)
    stopping = []
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda number, _frame: stopping.append(number))
    deadline = math.inf if seconds is None else clock_time.monotonic() + seconds
    game = subprocess.Popen(command, cwd=folder)
    while game.poll() is None:
        if stopping or request.exists() or clock_time.monotonic() >= deadline:
            print("Closing the game", flush=True)
            game.send_signal(signal.SIGINT)
            try:
                game.wait(SAVE_SECONDS)
            except subprocess.TimeoutExpired:
                print("The game hung while closing, so it was killed", file=sys.stderr, flush=True)
                game.kill()
                game.wait()
            break
        clock_time.sleep(0.5)
    request.unlink(missing_ok=True)
    return game.returncode


def server_command(config_file: Path, paths: Paths, mods: list[Mod], ours: list[str]) -> list[str]:
    """Build the DayZServer command line."""
    command = [
        "./DayZServer",
        f"-config={config_file}",
        f"-port={GAME_PORT}",
        f"-profiles={paths.profiles}",
        "-dologs",
        "-adminlog",
        "-netlog",
        "-freezecheck",
    ]
    for flag, side, more in (("-mod", "both", []), ("-serverMod", "server", ours)):
        folders = [mod.folder for mod in mods if mod.side == side] + more
        if folders:
            command.append(f"{flag}={';'.join(folders)}")
    return command


# --- Steam -------------------------------------------------------------------


def parse_vdf(text: str) -> dict:
    """Parse the key/value format Steam uses for its manifests."""
    root: dict = {}
    stack = [root]
    key = None
    for match in VDF_TOKEN.finditer(text):
        value, brace = match.groups()
        if brace == "{":
            if key is None:
                raise ServerError("Unreadable Steam manifest")
            stack.append(stack[-1].setdefault(key, {}))
            key = None
        elif brace == "}":
            if len(stack) == 1:
                raise ServerError("Unreadable Steam manifest")
            stack.pop()
        elif key is None:
            key = value
        else:
            stack[-1][key] = value
            key = None
    return root


def steam_environment(paths: Paths) -> dict[str, str]:
    return {**os.environ, "HOME": str(paths.steam_home)}


def steamcmd_program(paths: Paths) -> str:
    """Return SteamCMD's path, keeping a copy on the data disk so it can update itself."""
    folder = paths.steam_home / "steamcmd"
    if not (folder / "steamcmd.sh").exists():
        shutil.copytree("/opt/steamcmd", folder, dirs_exist_ok=True)
    return str(folder / "steamcmd.sh")


def steamcmd(paths: Paths, arguments: list[str], successes: list[str]) -> None:
    """Run SteamCMD until it reports every expected success; its exit codes are unreliable."""
    command = [steamcmd_program(paths), *arguments, "+quit"]
    for attempt in range(1, STEAM_ATTEMPTS + 1):
        print(f"SteamCMD, attempt {attempt} of {STEAM_ATTEMPTS}", flush=True)
        missing = set(successes)
        with subprocess.Popen(
            command,
            env=steam_environment(paths),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        ) as process:
            for line in process.stdout:
                print(line, end="", flush=True)
                plain = TERMINAL_CODE.sub("", line)
                missing = {text for text in missing if text not in plain}
        if not missing:
            return
    raise ServerError("SteamCMD did not succeed. If it asked for a password, run `./dayz login`.")


# --- Installing mods ---------------------------------------------------------


def link_lowercase(source: Path, target: Path) -> None:
    """Hard-link a mod's files into `target` with lowercase names.

    The Linux server does not find mod files that have capitals in their names.
    Hard links take no extra space.
    """
    for item in sorted(source.rglob("*")):
        if item.is_dir():
            continue
        destination = target / str(item.relative_to(source)).lower()
        if destination.exists():
            raise ServerError(f"{source.name}: two files differ only in capitals: {destination.name}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.link(item, destination)


def set_workshop_id(folder: Path, mod: Mod) -> None:
    """Make meta.cpp name the mod's real Workshop ID.

    The server tells launchers which mods to download using this ID. DayZ's
    Publisher leaves it at 0 the first time an item is published.
    """
    meta = folder / "meta.cpp"
    if not meta.exists():
        return
    text = meta.read_text(encoding="utf-8")
    fixed = PUBLISHED_ID.sub(rf"\g<1>{mod.id}", text)
    if fixed != text:
        meta.unlink()  # a hard link: do not change Steam's own copy
        meta.write_text(fixed, encoding="utf-8")
        print(f"{mod.folder}: corrected the Workshop ID in meta.cpp")


def install_mods(paths: Paths, mods: list[Mod]) -> None:
    """Make the server's mod folders and signing keys match mods.toml exactly."""
    for mod in mods:
        if (
            not (paths.workshop_item(mod) / "addons").is_dir()
            and not (paths.workshop_item(mod) / "Addons").is_dir()
        ):
            raise ServerError(f"{mod.folder} ({mod.id}) has no addons folder; was it downloaded?")

    # These folders hold only links made by an earlier run.
    for old in paths.server.glob("@*"):
        shutil.rmtree(old)
    keys = paths.server / "keys"
    keys.mkdir(exist_ok=True)
    for old in keys.glob("*.bikey"):
        if old.name != "dayz.bikey":
            old.unlink()

    for mod in mods:
        folder = paths.server / mod.folder
        link_lowercase(paths.workshop_item(mod), folder)
        set_workshop_id(folder, mod)
        found = sorted(folder.rglob("*.bikey"))
        if mod.side == "both" and not found:
            raise ServerError(f"{mod.folder} has no signing key, so players could not join")
        for key in found:
            shutil.copyfile(key, keys / key.name)


def require_installed(paths: Paths, mods: list[Mod]) -> None:
    if not (paths.server / "DayZServer").exists():
        raise ServerError("The server is not installed yet. Run `./dayz update`.")
    missing = [mod.folder for mod in mods if not (paths.server / mod.folder).is_dir()]
    unsent = [source.name for source in our_mods(paths).values() if not (source / "config.cpp").exists()]
    if unsent:
        raise ServerError(f"Our own mods are missing: {', '.join(unsent)}. Run scripts/deploy.sh again.")
    if missing:
        raise ServerError(f"Mods not installed: {', '.join(missing)}. Run `./dayz update`.")


def pack_pbo(source: Path, prefix: str) -> bytes:
    """Pack a mod's folder into the archive format that DayZ loads."""
    files = sorted(item for item in source.rglob("*") if item.is_file())
    # The first entry has no name and holds the properties. Another without a name ends the list.
    head = b"\0" + struct.pack("<5I", 0x56657273, 0, 0, 0, 0) + f"prefix\0{prefix}\0\0".encode()
    body = b""
    for file in files:
        content = file.read_bytes()
        name = str(file.relative_to(source)).replace("/", "\\")
        head += name.encode() + b"\0" + struct.pack("<5I", 0, len(content), 0, 0, len(content))
        body += content
    packed = head + b"\0" + bytes(20) + body
    return packed + b"\0" + hashlib.sha1(packed).digest()


def our_mods(paths: Paths) -> dict[str, Path]:
    """Return the sources of the mods in our-mods.txt, by the folder they are installed in."""
    listed = paths.config / "our-mods.txt"
    lines = listed.read_text("utf-8").splitlines() if listed.exists() else []
    mods = {}
    for line in lines:
        words = line.split("#")[0].split()
        if not words:
            continue
        if (
            len(words) != 3
            or not re.fullmatch(r"\w+", words[0])
            or not re.fullmatch(r"[0-9a-f]{40}", words[2])
        ):
            raise ServerError(f"our-mods.txt: needs a folder, a repo and a full commit: {line}")
        mods[f"@{words[0].lower()}"] = paths.config / "mods" / words[0]
    return mods


def install_our_mods(paths: Paths) -> None:
    for folder, source in our_mods(paths).items():
        addons = paths.server / folder / "addons"
        addons.mkdir(parents=True, exist_ok=True)
        (addons / f"{source.name.lower()}.pbo").write_bytes(pack_pbo(source, source.name))


# --- Version records ---------------------------------------------------------


def repo_commit(paths: Paths) -> str:
    """Return the commit that scripts/deploy.sh sent."""
    revision = paths.config / "REVISION"
    return revision.read_text("utf-8").strip() if revision.exists() else "unknown"


def record_versions(paths: Paths, mods: list[Mod], now: datetime) -> dict:
    """Write down exactly what is installed, for the recordings and for diagnosis."""
    app = parse_vdf((paths.server / f"steamapps/appmanifest_{SERVER_APP}.acf").read_text("utf-8"))
    items = {}
    if mods:
        manifest = paths.workshop / f"steamapps/workshop/appworkshop_{WORKSHOP_APP}.acf"
        workshop = parse_vdf(manifest.read_text("utf-8"))
        items = workshop.get("AppWorkshop", {}).get("WorkshopItemsInstalled", {})
    record = {
        "recorded_at": now.isoformat(timespec="seconds"),
        "repo_commit": repo_commit(paths),
        "server_build": app.get("AppState", {}).get("buildid", "unknown"),
        "mods": [
            {
                "id": mod.id,
                "folder": mod.folder,
                "side": mod.side,
                "updated": items.get(str(mod.id), {}).get("timeupdated", "unknown"),
                "manifest": items.get(str(mod.id), {}).get("manifest", "unknown"),
            }
            for mod in mods
        ],
    }
    paths.versions.mkdir(exist_ok=True)
    (paths.versions / "current.json").write_text(json.dumps(record, indent=2) + "\n", "utf-8")
    with (paths.versions / "history.jsonl").open("a", encoding="utf-8") as history:
        history.write(json.dumps(record) + "\n")
    return record


def record_launch(paths: Paths, now: datetime, raiding_open: bool) -> None:
    """Log each start, so recordings can be matched to the settings and versions in use."""
    current = paths.versions / "current.json"
    launch = {
        "started_at": now.isoformat(timespec="seconds"),
        "repo_commit": repo_commit(paths),
        "raiding_open": raiding_open,
        "installed": json.loads(current.read_text("utf-8")) if current.exists() else None,
    }
    with (paths.versions / "launches.jsonl").open("a", encoding="utf-8") as launches:
        launches.write(json.dumps(launch) + "\n")


# --- Commands ----------------------------------------------------------------


def command_check(paths: Paths, args: argparse.Namespace) -> None:
    mods = load_mods(paths.config / "mods.toml")
    template = (paths.config / "serverDZ.cfg").read_text(encoding="utf-8")
    render_config(template, dict(os.environ))
    mission_folder(paths, template)
    load_schedule(paths.config / "schedule.toml")
    our_mods(paths)
    read_json(paths.config / "gameplay.json")
    for file in (paths.config / "profiles").rglob("*.json"):
        read_json(file)
    if (paths.config / "loadout.json").exists():
        read_json(paths.config / "loadout.json")
    if (paths.config / "weather.xml").exists():
        read_weather(paths.config / "weather.xml")
    own_loot(paths)
    load_author_tables(paths.config / "loot/authors.toml")
    if args.installed:
        require_installed(paths, mods)
        loot_tables(paths, mission_folder(paths, template))
        gameplay_settings(paths, template)
    print(f"Configuration is valid: {len(mods)} mods")


def command_login(paths: Paths, _args: argparse.Namespace) -> None:
    user = require_value(dict(os.environ), "STEAM_USERNAME")
    # Interactive: the operator types the password and Steam Guard code into SteamCMD.
    subprocess.run(
        [steamcmd_program(paths), "+login", user, "+quit"], env=steam_environment(paths), check=False
    )


def command_update(paths: Paths, args: argparse.Namespace) -> None:
    mods = load_mods(paths.config / "mods.toml")
    user = require_value(dict(os.environ), "STEAM_USERNAME")
    if args.dry_run:
        print(f"Would update server app {SERVER_APP} and {len(mods)} mods:")
        for mod in mods:
            print(f"  {mod.folder} ({mod.id}, {mod.side})")
        return

    download_author_tables(paths)
    steamcmd(
        paths,
        ["+force_install_dir", str(paths.server), "+login", user, "+app_update", SERVER_APP, "validate"],
        [f"Success! App '{SERVER_APP}'"],
    )
    if mods:
        downloads = [word for mod in mods for word in ("+workshop_download_item", WORKSHOP_APP, str(mod.id))]
        steamcmd(
            paths,
            ["+force_install_dir", str(paths.workshop), "+login", user, *downloads],
            [f"Success. Downloaded item {mod.id} " for mod in mods],
        )

    # The server needs Steam's client library, but must not see the Steam login.
    library = paths.steam_home / "steamcmd/linux64/steamclient.so"
    shutil.copyfile(library, paths.server / "steamclient.so")

    install_mods(paths, mods)
    template = (paths.config / "serverDZ.cfg").read_text(encoding="utf-8")
    save_originals(paths, template)
    gameplay_settings(paths, template)
    loot_tables(paths, mission_folder(paths, template))
    print(json.dumps(record_versions(paths, mods, datetime.now(UTC)), indent=2))


def command_run(paths: Paths, args: argparse.Namespace) -> None:
    mods = load_mods(paths.config / "mods.toml")
    template = (paths.config / "serverDZ.cfg").read_text(encoding="utf-8")
    settings = render_config(template, dict(os.environ))
    config_file = Path("/tmp/serverDZ.cfg")
    schedule = load_schedule(paths.config / "schedule.toml")
    now = datetime.now()
    command = server_command(config_file, paths, mods, list(our_mods(paths)))
    if args.dry_run:
        print(" ".join(command))
        return

    require_installed(paths, mods)
    try:
        backup = back_up_world(paths, template, now)
        print(f"World backed up to {backup.name}" if backup else "No new backup of the world", flush=True)
    except (OSError, tarfile.TarError) as error:  # better to play without a new backup than not to play
        print(f"Warning: the world was NOT backed up: {error}", file=sys.stderr, flush=True)
    install_our_mods(paths)
    delete_old_chat(paths, now)
    apply_settings(paths, template, schedule, now)
    config_file.touch(mode=0o600)
    config_file.write_text(settings, encoding="utf-8")
    sdk = Path.home() / ".steam/sdk64"
    sdk.mkdir(parents=True, exist_ok=True)
    library = sdk / "steamclient.so"
    library.unlink(missing_ok=True)
    library.symlink_to(paths.server / "steamclient.so")

    record_launch(paths, datetime.now(UTC), schedule is None or schedule.raiding_open(now))
    print("Starting:", " ".join(command), flush=True)
    # The start took a while (the backup), so take the time again.
    seconds = seconds_to_restart(schedule, datetime.now()) if schedule else None
    code = run_game(command, paths.server, seconds, paths.profiles / "DayZChatCommands/restart.txt")
    sys.exit(code if code >= 0 else 128 - code)  # negative: ended by that signal


def command_say(paths: Paths, args: argparse.Namespace) -> None:
    """Hand a message to our mod, which deletes the file when it has sent it."""
    text = " ".join(" ".join(args.text).split())
    if not text or len(text) > SAY_LENGTH:
        raise ServerError(f"A message needs 1 to {SAY_LENGTH} characters; this has {len(text)}.")
    if text[0] in "!+":
        raise ServerError("Players' games hide messages that start with ! or +.")
    folder = paths.profiles / "DayZChatCommands"
    waiting = folder / "say.txt"
    if not folder.is_dir():
        raise ServerError("The server has not run with our chat mod yet.")
    if waiting.exists():
        raise ServerError("Another message is still waiting. Is the game still starting?")
    new = folder / "say.new"
    new.write_text(text, "utf-8")
    new.replace(waiting)  # so the mod never sees half a message
    for _ in range(SAY_WAIT * 5):
        clock_time.sleep(0.2)
        if not waiting.exists():
            print(f"Sent: {text}")
            return
    waiting.unlink(missing_ok=True)
    raise ServerError("The game did not pick up the message, so it was not sent. Is it still starting?")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=Path("/data"), help="data folder (default: /data)")
    parser.add_argument(
        "--config", type=Path, default=Path("/config"), help="config folder (default: /config)"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="validate mods.toml, serverDZ.cfg and secrets.env")
    check.add_argument("--installed", action="store_true", help="also check that every mod is installed")
    check.set_defaults(handler=command_check)
    login = commands.add_parser("login", help="sign in to Steam; the login is remembered")
    login.set_defaults(handler=command_login)
    update = commands.add_parser("update", help="download the server and mods, then record versions")
    update.add_argument("--dry-run", action="store_true", help="only show what would be updated")
    update.set_defaults(handler=command_update)
    run = commands.add_parser("run", help="start the server")
    run.add_argument("--dry-run", action="store_true", help="only show the command line")
    run.set_defaults(handler=command_run)
    say = commands.add_parser("say", help="show everyone in the game a chat message")
    say.add_argument("text", nargs="+", help="the message")
    say.set_defaults(handler=command_say)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.handler(Paths(data=args.data, config=args.config), args)
    except ServerError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
