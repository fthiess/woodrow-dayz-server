"""Tests for manage.py. Run from server/: python -m unittest discover tests"""

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))

import manage  # noqa: E402

CF = manage.Mod(id=1559212036, folder="@cf", side="both", why="library")
RECORDER = manage.Mod(id=42, folder="@recorder", side="server", why="ours")
SECRETS = {"SERVER_PASSWORD": "join-me", "ADMIN_PASSWORD": "admin.1", "STEAM_USERNAME": "someone"}
MISSION = '        template = "dayzOffline.enoch";\n'


class TempCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.paths = manage.Paths(data=self.root / "data", config=self.root / "config")
        self.paths.server.mkdir(parents=True)
        self.paths.config.mkdir()

    def write(self, path: Path, text: str = "x") -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class LoadModsTest(TempCase):
    def load(self, text: str):
        return manage.load_mods(self.write(self.root / "mods.toml", text))

    def test_keeps_load_order(self):
        text = "".join(
            f'[[mod]]\nid = {number}\nfolder = "@m{number}"\nside = "both"\nwhy = "x"\n'
            for number in (3, 1, 2)
        )
        self.assertEqual([mod.id for mod in self.load(text)], [3, 1, 2])

    def test_empty_list_is_valid(self):
        self.assertEqual(self.load("mod = []"), [])

    def test_rejects_bad_entries(self):
        good = {"id": "7", "folder": '"@a"', "side": '"both"', "why": '"x"'}
        bad = {
            "text id": {"id": '"7"'},
            "negative id": {"id": "-7"},
            "true as id": {"id": "true"},
            "capitals": {"folder": '"@CF"'},
            "path escape": {"folder": '"@a/../b"'},
            "separator": {"folder": '"@a;@b"'},
            "side": {"side": '"client"'},
            "no reason": {"why": '""'},
            "unknown field": {"extra": "1"},
        }
        for name, change in bad.items():
            with self.subTest(name), self.assertRaises(manage.ServerError):
                self.load("[[mod]]\n" + "\n".join(f"{k} = {v}" for k, v in {**good, **change}.items()))

    def test_rejects_duplicates(self):
        entry = '[[mod]]\nid = 7\nfolder = "@a"\nside = "both"\nwhy = "x"\n'
        with self.assertRaises(manage.ServerError):
            self.load(entry + entry)


class ConfigTest(unittest.TestCase):
    def test_real_config_renders(self):
        template = (SERVER_DIR / "config/serverDZ.cfg").read_text(encoding="utf-8")
        text = manage.render_config(template, SECRETS)
        self.assertIn('password = "join-me";', text)
        self.assertIn('passwordAdmin = "admin.1";', text)
        self.assertNotIn("$", text)
        description = re.search(r'^description = "(.*)";', text, re.MULTILINE)[1]
        self.assertLessEqual(len(description.encode()), 180)  # more can break the server list

    def test_refuses_blank_or_unsafe_passwords(self):
        for value in ("", "a b", 'x";', "two\nlines"):
            with self.subTest(value), self.assertRaises(manage.ServerError):
                manage.render_config("${SERVER_PASSWORD}", {**SECRETS, "SERVER_PASSWORD": value})

    def test_unknown_placeholder_is_an_error(self):
        with self.assertRaises(manage.ServerError):
            manage.render_config("${TYPO}", SECRETS)

    def test_command_separates_client_and_server_mods(self):
        paths = manage.Paths(data=Path("/data"), config=Path("/config"))
        command = manage.server_command(Path("/tmp/c.cfg"), paths, [CF, RECORDER], ["@ours"])
        self.assertIn("-mod=@cf", command)
        self.assertIn("-serverMod=@recorder;@ours", command)
        self.assertFalse(
            [word for word in manage.server_command(Path("c"), paths, [], []) if "mod" in word.lower()]
        )


class SteamTest(TempCase):
    def test_parses_manifest(self):
        text = '"AppState"\n{\n\t"buildid"\t\t"123"\n\t"UserConfig"\n\t{\n\t}\n\t"name" "a \\"b\\""\n}\n'
        self.assertEqual(manage.parse_vdf(text)["AppState"]["buildid"], "123")

    def test_rejects_unbalanced_manifest(self):
        with self.assertRaises(manage.ServerError):
            manage.parse_vdf('"a" "b" }')

    def run_steamcmd(self, script: str, successes: list[str]) -> None:
        with (
            mock.patch.object(manage, "steamcmd_program", return_value=sys.executable),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            manage.steamcmd(self.paths, ["-c", script], successes)

    def test_steamcmd_accepts_reported_success(self):
        self.run_steamcmd("print('Success one'); print('Success two')", ["Success one", "Success two"])

    def test_steamcmd_ignores_terminal_colors(self):
        self.run_steamcmd("print('info...\\x1b[0mOK')", ["info...OK"])

    def test_steamcmd_fails_if_one_item_is_missing_despite_exit_code_zero(self):
        with self.assertRaises(manage.ServerError):
            self.run_steamcmd("print('Success one')", ["Success one", "Success two"])


class InstallTest(TempCase):
    def download(self, mod: manage.Mod, *files: str) -> None:
        for file in files:
            self.write(self.paths.workshop_item(mod) / file, file)

    def test_installs_lowercase_and_copies_keys(self):
        self.download(CF, "Addons/Scripts.PBO", "Keys/Jacob.bikey")
        manage.install_mods(self.paths, [CF])
        self.assertEqual((self.paths.server / "@cf/addons/scripts.pbo").read_text(), "Addons/Scripts.PBO")
        self.assertTrue((self.paths.server / "keys/jacob.bikey").exists())

    def test_corrects_a_missing_workshop_id_without_touching_steams_copy(self):
        self.download(CF, "addons/a.pbo", "keys/a.bikey", "meta.cpp")
        original = self.paths.workshop_item(CF) / "meta.cpp"
        original.write_text('protocol = 1;\npublishedid = 0;\nname = "x";\n')
        with contextlib.redirect_stdout(io.StringIO()):
            manage.install_mods(self.paths, [CF])
        self.assertIn("publishedid = 1559212036;", (self.paths.server / "@cf/meta.cpp").read_text())
        self.assertIn("publishedid = 0;", original.read_text())

    def test_removes_mods_and_keys_no_longer_listed(self):
        self.write(self.paths.server / "keys/dayz.bikey")
        self.download(CF, "addons/a.pbo", "keys/cf.bikey")
        manage.install_mods(self.paths, [CF])
        manage.install_mods(self.paths, [])
        self.assertEqual([p.name for p in (self.paths.server / "keys").iterdir()], ["dayz.bikey"])
        self.assertFalse((self.paths.server / "@cf").exists())
        self.assertTrue((self.paths.workshop_item(CF) / "addons/a.pbo").exists())

    def test_failed_download_leaves_installed_mods_alone(self):
        self.write(self.paths.server / "@old/addons/a.pbo")
        with self.assertRaises(manage.ServerError):
            manage.install_mods(self.paths, [CF])
        self.assertTrue((self.paths.server / "@old/addons/a.pbo").exists())

    def test_player_mod_without_key_is_an_error_but_server_mod_is_fine(self):
        self.download(CF, "addons/a.pbo")
        self.download(RECORDER, "addons/a.pbo")
        manage.install_mods(self.paths, [RECORDER])
        with self.assertRaises(manage.ServerError):
            manage.install_mods(self.paths, [CF])

    def test_records_versions(self):
        self.write(self.paths.server / "steamapps/appmanifest_223350.acf", '"AppState" { "buildid" "999" }')
        self.write(
            self.paths.workshop / "steamapps/workshop/appworkshop_221100.acf",
            f'"AppWorkshop" {{ "WorkshopItemsInstalled" {{ "{CF.id}" '
            '{ "timeupdated" "1700000000" "manifest" "55" } } }',
        )
        self.write(self.paths.config / "REVISION", "abc123\n")
        for _ in range(2):
            record = manage.record_versions(self.paths, [CF], datetime(2026, 12, 23, tzinfo=UTC))
        self.assertEqual(record["server_build"], "999")
        self.assertEqual(record["repo_commit"], "abc123")
        self.assertEqual(record["mods"][0]["updated"], "1700000000")
        self.assertEqual(json.loads((self.paths.versions / "current.json").read_text()), record)
        self.assertEqual(len((self.paths.versions / "history.jsonl").read_text().splitlines()), 2)


class SettingsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.mission = self.paths.server / "mpmissions/dayzOffline.enoch"
        self.live = self.mission / "cfggameplay.json"
        self.write(self.live, '{"version": 1, "Building": {"check": false, "other": false}}')
        self.write(self.mission / "cfgeconomycore.xml", "<economycore>\n</economycore>")
        self.write(self.mission / "cfgweather.xml", "<weather/>")
        self.write(self.mission / "db/messages.xml", "<messages/>")
        manage.save_originals(self.paths, MISSION)

    def change(self, text: str) -> dict:
        self.write(self.paths.config / "gameplay.json", text)
        manage.apply_settings(self.paths, MISSION)
        return json.loads(self.live.read_text())

    def test_changes_only_what_is_listed_and_can_be_undone(self):
        self.assertEqual(
            self.change('{"Building": {"check": true}}'),
            {"version": 1, "Building": {"check": True, "other": False}},
        )
        self.assertFalse(self.change("{}")["Building"]["check"])

    def test_refuses_unknown_or_misplaced_settings(self):
        for text in ('{"Typo": 1}', '{"Building": {"typo": true}}', '{"Building": true}', '{"version": {}}'):
            with self.subTest(text), self.assertRaises(manage.ServerError):
                self.change(text)

    def test_copies_mod_settings_and_keeps_other_files(self):
        self.write(self.paths.config / "profiles/Panel/Panel.json", '{"a": 1}')
        other = self.write(self.paths.profiles / "Panel/seen.json", "{}")
        self.change("{}")
        self.assertEqual(manage.read_json(self.paths.profiles / "Panel/Panel.json"), {"a": 1})
        self.assertTrue(other.exists())

    def test_the_welcome_panel_says_whether_raiding_is_allowed(self):
        self.write(self.paths.config / "gameplay.json", "{}")
        panel = "ServerPanel/ServerPanel.json"
        source = (SERVER_DIR / "config/profiles" / panel).read_text("utf-8")
        self.write(self.paths.config / "profiles" / panel, source)
        schedule = manage.load_schedule(SERVER_DIR / "config/schedule.toml")
        for hour, text in ((14, "Raiding is ALLOWED now"), (22, "Raiding is NOT ALLOWED now")):
            manage.apply_settings(self.paths, MISSION, schedule, datetime(2026, 12, 25, hour))
            written = manage.read_json(self.paths.profiles / panel)
            for tab in ("sServerTab0", "sServerTab1"):
                self.assertIn(text, "".join(written[tab]))
            self.assertNotIn("{raid", json.dumps(written))
            raid = manage.read_json(self.paths.profiles / "DayZChatCommands/raid.json")
            self.assertEqual(raid["open"], hour == 14)
            self.assertIn(text, raid["status"])
            self.assertEqual(raid["restart"], {14: "6 PM", 22: "2 AM"}[hour] + " Mountain Time")
            self.assertEqual(raid["restart_in"], 4 * 3600)

    def test_points_dayz_at_loot_tables_and_can_be_undone(self):
        table = self.write(self.paths.config / "loot/a.xml", '<types><type name="Hat"/></types>')
        economy = self.mission / "cfgeconomycore.xml"
        for _ in range(2):  # a second start must not list the table twice
            self.change("{}")
            entries = ElementTree.fromstring(economy.read_text()).findall("ce[@folder='woodrow']/file")
            self.assertEqual([entry.attrib for entry in entries], [{"name": "a.xml", "type": "types"}])
            self.assertTrue((self.mission / "woodrow/a.xml").exists())
        table.unlink()
        self.change("{}")
        self.assertEqual(economy.read_text(), "<economycore>\n</economycore>")
        self.assertFalse((self.mission / "woodrow/a.xml").exists())

    def test_refuses_bad_loot_tables(self):
        good = '<types><type name="Hat"/></types>'
        for name, text in {
            "broken": "<types>",
            "wrong root": '<type name="Cap"/>',
            "no name": "<types><type/></types>",
            "twice": '<types><type name="Cap"/><type name="cap"/></types>',
            "in two files": '<types><type name="hat"/></types>',
        }.items():
            with self.subTest(name), self.assertRaises(manage.ServerError):
                self.write(self.paths.config / "loot/a.xml", good)
                self.write(self.paths.config / "loot/b.xml", text)
                self.change("{}")

    def write_author(self, entry: str, table: str) -> None:
        self.write(self.paths.config / "gameplay.json", "{}")
        self.write(self.paths.config / "loot/authors.toml", f"[hats]\n{entry}")
        self.write(self.paths.server / "@hats/types.xml", table)
        self.write(
            self.mission / "cfglimitsdefinition.xml",
            '<lists><category name="clothes"/><value name="Tier2"/><value name="Tier3"/></lists>',
        )
        self.write(
            self.mission / "cfglimitsdefinitionuser.xml",
            '<user_lists><v><user name="Tier23"><value name="Tier2"/></user></v></user_lists>',
        )

    def author_table(self) -> dict[str, ElementTree.Element]:
        manage.apply_settings(self.paths, MISSION)
        root = ElementTree.parse(self.mission / "woodrow/hats.xml").getroot()
        return {item.get("name"): item for item in root}

    def test_changes_the_amounts_in_an_authors_table(self):
        table = "".join(
            f'<type name="{name}"><nominal>{nominal}</nominal><min>3</min></type>'
            for name, nominal in (("Cap", 1), ("Old", 9), ("cap", 15), ("Top", 40), ("Rare", 1))
        )
        self.write_author(
            'file = "@hats/types.xml"\nscale = 0.5\nskip = ["old"]\namounts = { Top = [4, 1] }',
            f"<types>{table}</types>",
        )
        items = self.author_table()
        self.assertEqual(
            {name: (item.findtext("nominal"), item.findtext("min")) for name, item in items.items()},
            # The later of two entries counts, and min can't be above nominal.
            {"cap": ("8", "2"), "Top": ("4", "1"), "Rare": ("1", "1")},
        )
        self.assertIn('name="hats.xml"', (self.mission / "cfgeconomycore.xml").read_text())

    def test_changes_lifetimes_in_an_authors_table(self):
        self.write_author(
            'file = "@hats/types.xml"\nlifetimes = { Cap = 100, Top = 200 }',
            '<types><type name="cap"><lifetime>1</lifetime></type><type name="Top"/>'
            '<type name="Old"><lifetime>3</lifetime></type></types>',
        )
        found = {name: item.findtext("lifetime") for name, item in self.author_table().items()}
        self.assertEqual(found, {"cap": "100", "Top": "200", "Old": "3"})

    def test_fits_an_authors_table_to_the_map(self):
        self.write_author(
            'file = "@hats/types.xml"',
            '<types><type name="A"><value name="Tier4"/></type>'
            '<type name="B"><category name="magic"/><value name="Tier3"/><value name="Tier4"/></type>'
            '<type name="C"><category name="clothes"/><value user="Tier23"/><value user="Tier67"/></type>'
            "</types>",
        )
        kept = {
            name: [next(iter(entry.attrib.values())) for entry in item]
            for name, item in self.author_table().items()
        }
        self.assertEqual(kept, {"A": ["Tier3"], "B": ["Tier3"], "C": ["clothes", "Tier23"]})

    def test_an_authors_table_must_be_there_and_not_overlap(self):
        self.write_author('file = "@hats/types.xml"', '<types><type name="Hat"/></types>')
        self.write(self.paths.config / "loot/a.xml", '<types><type name="hat"/></types>')
        with self.assertRaisesRegex(manage.ServerError, "both list hat"):
            self.author_table()
        (self.paths.server / "@hats/types.xml").unlink()
        with self.assertRaisesRegex(manage.ServerError, "is missing"):
            self.author_table()

    def test_refuses_mistakes_in_authors_toml(self):
        for entry in (
            "",
            'file = "types.xml"',
            'file = "@hats/../x.xml"',
            'url = "https://example.com"',
            'file = "@hats/a.xml"\ntypo = 1',
            'file = "@hats/a.xml"\namounts = { Cap = 4 }',
            'file = "@hats/a.xml"\nlifetimes = { Cap = "4" }',
            'file = "@hats/a.xml"\nlifetimes = { Cap = 0 }',
        ):
            with self.subTest(entry), self.assertRaises(manage.ServerError):
                manage.load_author_tables(self.write(self.root / "authors.toml", f"[hats]\n{entry}"))

    def test_downloads_only_the_reviewed_version(self):
        content = b"<types/>"
        entry = '[hats]\nurl = "https://example.com/x"\nsha256 = "{}"'
        listed = self.paths.config / "loot/authors.toml"
        with mock.patch.object(manage.urllib.request, "urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = content
            self.write(listed, entry.format("0" * 64))
            with self.assertRaisesRegex(manage.ServerError, "has changed"):
                manage.download_author_tables(self.paths)
            self.write(listed, entry.format(hashlib.sha256(content).hexdigest()))
            for _ in range(2):
                manage.download_author_tables(self.paths)
        self.assertEqual(urlopen.call_count, 2)  # the last run already had it
        self.assertEqual((self.paths.server / "loot-tables/hats.xml").read_bytes(), content)

    def test_loadout_and_weather_are_optional(self):
        self.write(self.live, '{"PlayerData": {"light": true}}')
        manage.save_originals(self.paths, MISSION)
        self.assertEqual(self.change("{}"), {"PlayerData": {"light": True}})
        self.assertEqual((self.mission / "cfgweather.xml").read_text(), "<weather/>")
        self.write(self.paths.config / "loadout.json", '{"name": "x"}')
        self.write(self.paths.config / "weather.xml", '<weather enable="1"/>')
        self.assertEqual(
            self.change("{}")["PlayerData"],
            {"light": True, "spawnGearPresetFiles": ["woodrow/loadout.json"]},
        )
        self.assertEqual((self.mission / "woodrow/loadout.json").read_text(), '{"name": "x"}')
        self.assertIn("enable", (self.mission / "cfgweather.xml").read_text())

    def test_real_settings_are_valid(self):
        config = SERVER_DIR / "config"
        folder = manage.mission_folder(self.paths, (config / "serverDZ.cfg").read_text("utf-8"))
        self.assertEqual(folder, self.mission)
        manage.read_json(config / "gameplay.json")
        self.assertIsNotNone(manage.load_schedule(config / "schedule.toml"))
        manage.read_json(config / "loadout.json")
        manage.read_weather(config / "weather.xml")
        self.assertTrue(manage.own_loot(manage.Paths(data=self.root, config=config)))
        mods = {mod.folder for mod in manage.load_mods(config / "mods.toml")}
        for table in manage.load_author_tables(config / "loot/authors.toml"):
            self.assertTrue(table.url or table.file.split("/")[0] in mods, table.name)

    def test_one_raid_saw_is_enough_for_a_code_lock(self):
        folder = SERVER_DIR / "config/profiles/RaG_Core/Configs/RaG_Core"
        lock = manage.read_json(folder / "DigitalCodeLock.json")
        # The damage is done after each round, and a raid saw has 100 health.
        damage = lock["DigitalCodeLockRaidToolDamage"] * lock["DigitalCodeLockRaidIncrements"]
        self.assertEqual(damage, 100)

    def test_vehicles_that_can_be_covered_are_kept(self):
        cars = manage.read_types(SERVER_DIR / "config/loot/vehicles.xml")
        self.assertEqual(len(cars), 16)
        for car in cars:
            # 45 days, as CarCover gives a car when it is uncovered. DayZ's own 3 seconds lose the car.
            self.assertEqual(car.findtext("lifetime"), "3888000", car.get("name"))
            # events.xml decides how many there are; an amount here would add more.
            self.assertEqual((car.findtext("nominal"), car.findtext("min")), ("0", "0"), car.get("name"))

    def test_charges_only_target_gates_and_doors(self):
        settings = manage.read_json(SERVER_DIR / "config/profiles/BreachingCharge/breachingcharge.json")
        # A target whose tier does not exist cannot be raided, and the mod does not say so.
        targets = settings["DestroyableObjects"]
        self.assertLessEqual(set(targets.values()), {tier["Name"] for tier in settings["Tiers"]})
        for target in targets:
            self.assertRegex(target, "Gate|Door|Hatch")
        # The names RaG BaseBuilding reports for these, which are not their class names.
        self.assertLessEqual({"RaG_BB_Door_Metal", "RaG_BB_Gate_Frame", "RaG_BB_FloorHatch"}, set(targets))


class OurModsTest(TempCase):
    def test_packs_the_source_where_dayz_finds_it(self):
        self.write(
            self.paths.config / "our-mods.txt", f"# a comment\nOurMod https://example.org/x {'a' * 40}\n"
        )
        self.write(self.paths.server / "DayZServer")
        with self.assertRaisesRegex(manage.ServerError, "OurMod.*deploy"):
            manage.require_installed(self.paths, [])
        self.write(self.paths.config / "mods/OurMod/config.cpp", "class CfgPatches {};")
        manage.require_installed(self.paths, [])
        self.write(self.paths.config / "mods/OurMod/scripts/a.c", "// a")
        manage.install_our_mods(self.paths)
        packed = (self.paths.server / "@ourmod/addons/ourmod.pbo").read_bytes()
        self.assertTrue(packed.startswith(b"\0sreV" + bytes(16) + b"prefix\0OurMod\0\0config.cpp\0"))
        self.assertIn(b"scripts\\a.c\0", packed)
        self.assertEqual(packed[-20:], hashlib.sha1(packed[:-21]).digest())
        self.assertTrue(packed[:-21].endswith(b"class CfgPatches {};// a"))
        command = manage.server_command(Path("/x"), self.paths, [CF], list(manage.our_mods(self.paths)))
        self.assertIn("-serverMod=@ourmod", command)

    def test_refuses_an_inexact_version(self):
        for line in (
            "OurMod https://example.org/x main",
            "OurMod https://example.org/x",
            "../x y " + "a" * 40,
        ):
            self.write(self.paths.config / "our-mods.txt", line)
            with self.subTest(line), self.assertRaises(manage.ServerError):
                manage.our_mods(self.paths)

    def test_deletes_only_old_chat(self):
        logs = self.paths.profiles / "DayZChatCommands/Logs"
        for day in ("2026-09-25", "2026-09-26", "2026-12-25"):
            self.write(logs / f"chat-{day}.jsonl")
        manage.delete_old_chat(self.paths, datetime(2026, 12, 25))
        self.assertEqual(sorted(file.name[5:15] for file in logs.iterdir()), ["2026-09-26", "2026-12-25"])


class SayTest(TempCase):
    def setUp(self):
        super().setUp()
        self.file = self.paths.profiles / "DayZChatCommands/say.txt"
        self.file.parent.mkdir(parents=True)

    def say(self, *words: str) -> str:
        with contextlib.redirect_stdout(io.StringIO()) as output:
            manage.command_say(self.paths, argparse.Namespace(text=list(words)))
        return output.getvalue()

    def test_reports_success_only_when_the_mod_took_the_message(self):
        taken = []

        def mod(_seconds):
            taken.append(self.file.read_text("utf-8"))
            self.file.unlink()

        with mock.patch.object(manage.clock_time, "sleep", mod):
            self.assertIn("Sent: Back in 5", self.say("Back in\n", "5"))
        self.assertEqual(taken, ["Back in 5"])

        with (
            mock.patch.object(manage.clock_time, "sleep"),
            self.assertRaisesRegex(manage.ServerError, "not sent"),
        ):
            self.say("hello")
        self.assertFalse(self.file.exists())

    def test_refuses_what_players_would_not_see(self):
        for text in ("", " ", "!help", "+hi", "x" * 201):
            with self.assertRaises(manage.ServerError):
                self.say(text)
        self.file.write_text("first")
        with self.assertRaisesRegex(manage.ServerError, "waiting"):
            self.say("second")
        self.assertEqual(self.file.read_text(), "first")


class FakeGame:
    """Closes when told to, unless it hangs."""

    def __init__(self, hangs=False):
        self.returncode = None
        self.hangs = hangs
        self.received = []

    def poll(self):
        return self.returncode

    def send_signal(self, number):
        self.received.append(number)
        if not self.hangs:
            self.returncode = 0

    def wait(self, timeout=None):
        if self.returncode is None:
            raise subprocess.TimeoutExpired("game", timeout)
        return self.returncode

    def kill(self):
        self.received.append("kill")
        self.returncode = -9


class RunGameTest(TempCase):
    def run_game(self, game, seconds=None, each_step=None):
        """Run with a clock that moves only when run_game sleeps."""
        self.now = 0.0
        self.request = self.root / "restart.txt"
        self.request.write_text("left over")
        self.handlers = {}

        def sleep(duration):
            self.now += duration
            if each_step:
                each_step()
            self.assertLess(self.now, 1000, "never closed")

        output = io.StringIO()
        with (
            mock.patch.object(manage.subprocess, "Popen", return_value=game),
            mock.patch.object(manage.signal, "signal", self.handlers.__setitem__),
            mock.patch.object(manage.clock_time, "monotonic", lambda: self.now),
            mock.patch.object(manage.clock_time, "sleep", sleep),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
        ):
            code = manage.run_game(["game"], self.root, seconds, self.request)
        self.assertFalse(self.request.exists())
        return code

    def test_closes_at_the_scheduled_time(self):
        game = FakeGame()
        self.assertEqual(self.run_game(game, seconds=60), 0)
        self.assertEqual((self.now, game.received), (60, [signal.SIGINT]))

    def test_closes_when_the_mod_asks_but_ignores_an_old_request(self):
        def ask():
            if self.now == 20:
                self.request.write_text("")

        game = FakeGame()
        self.run_game(game, seconds=60, each_step=ask)
        self.assertEqual((self.now, game.received), (20, [signal.SIGINT]))

    def test_closes_when_docker_stops_it(self):
        game = FakeGame()
        self.run_game(game, each_step=lambda: self.handlers[signal.SIGINT](signal.SIGINT, None))
        self.assertEqual(game.received, [signal.SIGINT])

    def test_kills_a_game_that_hangs(self):
        game = FakeGame(hangs=True)
        self.assertEqual(self.run_game(game, seconds=60), -9)
        self.assertEqual(game.received, [signal.SIGINT, "kill"])

    def test_passes_on_a_crash(self):
        game = FakeGame()
        game.returncode = 3
        self.assertEqual(self.run_game(game), 3)
        self.assertEqual(game.received, [])


class BackupTest(TempCase):
    def setUp(self):
        super().setUp()
        self.world = self.paths.server / "mpmissions/dayzOffline.enoch/storage_1"
        self.write(self.world / "data/dynamic_000.bin", "world")
        self.write(self.paths.profiles / "LBmaster/Data/group.json")
        self.write(self.paths.profiles / "Admin/Logs/today.txt")
        self.write(self.paths.profiles / "DataCache/cache.bin")
        self.write(self.paths.profiles / "server.RPT")
        self.paths.backups.mkdir()

    def back_up(self, now: datetime) -> Path | None:
        file = manage.back_up_world(self.paths, MISSION, now)
        if file:
            os.utime(file, (now.timestamp(), now.timestamp()))
        return file

    def test_holds_the_world_and_the_mods_data_but_no_logs(self):
        with tarfile.open(self.back_up(datetime(2026, 12, 25, 14))) as archive:
            files = {entry.name for entry in archive if entry.isfile()}
        self.assertEqual(
            files,
            {
                "server/mpmissions/dayzOffline.enoch/storage_1/data/dynamic_000.bin",
                "profiles/LBmaster/Data/group.json",
            },
        )

    def test_repeated_starts_do_not_push_out_good_copies(self):
        start = datetime(2026, 12, 25, 14)
        self.assertIsNotNone(self.back_up(start))
        self.assertIsNone(self.back_up(start + timedelta(minutes=30)))
        self.assertIsNotNone(self.back_up(start + timedelta(hours=4)))

    def test_keeps_only_the_newest(self):
        with mock.patch.object(manage, "BACKUPS_KEPT", 3):
            made = [self.back_up(datetime(2026, 12, 20 + day)) for day in range(5)]
        self.assertEqual(sorted(self.paths.backups.iterdir()), made[2:])

    def test_a_new_server_has_no_world_yet(self):
        shutil.rmtree(self.world)
        self.assertIsNone(self.back_up(datetime(2026, 12, 25)))


class ScheduleTest(TempCase):
    def load(self, text: str):
        return manage.load_schedule(self.write(self.root / "schedule.toml", text))

    def test_hours_are_the_ones_agreed(self):
        schedule = manage.load_schedule(SERVER_DIR / "config/schedule.toml")
        monday = datetime(2026, 12, 28)
        for day in range(7):
            opens = 8 if day >= 5 else 14
            hours = [
                hour
                for hour in range(24)
                if schedule.raiding_open(monday.replace(hour=hour) + timedelta(day))
            ]
            self.assertEqual(hours, list(range(opens, 22)))

    def test_next_restart_and_change(self):
        schedule = manage.load_schedule(SERVER_DIR / "config/schedule.toml")
        friday = datetime(2026, 12, 25)
        for now, restart, change in (
            (friday.replace(hour=14), friday.replace(hour=18), friday.replace(hour=22)),
            (friday.replace(hour=22), friday.replace(day=26, hour=2), friday.replace(day=26, hour=8)),
            (
                friday.replace(hour=23, minute=59),
                friday.replace(day=26, hour=2),
                friday.replace(day=26, hour=8),
            ),
        ):
            self.assertEqual(schedule.next_restart(now), restart)
            self.assertEqual(schedule.next_change(now), change)

    def test_waits_until_the_restart(self):
        schedule = self.load('restarts = ["06:00"]')
        self.assertEqual(manage.seconds_to_restart(schedule, datetime(2026, 12, 25, 5, 59, 29, 500000)), 31)
        self.assertIsNone(schedule.next_change(datetime(2026, 12, 25)))

    def test_messages_tell_players_what_comes_next(self):
        schedule = manage.load_schedule(SERVER_DIR / "config/schedule.toml")
        for hour, text in (
            (14, "Raiding is ALLOWED now until Friday at 10 PM Mountain Time."),
            (22, "Raiding is NOT ALLOWED now. It opens Saturday at 8 AM Mountain Time."),
        ):
            self.assertEqual(manage.raid_status(schedule, datetime(2026, 12, 25, hour)), text)
        messages = ElementTree.fromstring(manage.server_messages(schedule).split("?>", 1)[1])
        self.assertIn("Mon-Fri 2 PM to 10 PM, Sat-Sun 8 AM to 10 PM", messages.findtext("message/text"))
        self.assertIsNone(messages.find("message/deadline"))  # the mod warns about restarts

    def test_describes_unusual_hours(self):
        now = datetime(2026, 12, 25)  # a Friday
        never = self.load('restarts = ["06:00"]')
        self.assertEqual(manage.raid_status(never, now), "Raiding is NOT ALLOWED now.")
        self.assertIn("cannot be raided", manage.raid_hours(never))
        self.assertEqual(manage.raid_status(None, now), "Raiding is ALLOWED now.")
        self.assertIn("any time", manage.raid_hours(None))
        gaps = self.load(
            'restarts = ["06:00", "09:30"]\n[raiding]\n'
            'monday = ["06:00", "09:30"]\nwednesday = ["06:00", "09:30"]'
        )
        self.assertIn("Mon 6 AM to 9:30 AM, Wed 6 AM to 9:30 AM", manage.raid_hours(gaps))

    def test_refuses_bad_schedules(self):
        for text in (
            "",
            "restarts = []",
            'restarts = ["25:00"]',
            'restarts = ["06:00"]\ntypo = 1',
            'restarts = ["06:00", "09:00"]\n[raiding]\nmoonday = ["06:00", "09:00"]',
            'restarts = ["06:00", "09:00"]\n[raiding]\nmonday = ["09:00", "06:00"]',
            'restarts = ["06:00", "09:00"]\n[raiding]\nmonday = ["06:00", "10:00"]',
            'restarts = ["06:00", "09:00"]\n[raiding]\nmonday = ["06:00"]',
        ):
            with self.subTest(text), self.assertRaises(manage.ServerError):
                self.load(text)


class NoBuildZonesTest(unittest.TestCase):
    def test_zones_are_well_formed_and_documented(self):
        file = SERVER_DIR / "config/profiles/LBmaster/Config/LBGroup/NoBuildZones.json"
        settings = manage.read_json(file)
        page = (SERVER_DIR.parent / "SERVER-GUIDE-FOR-PLAYERS.md").read_text(encoding="utf-8")
        self.assertEqual(settings["enabled"], 1)
        self.assertTrue(settings["zones"])
        for zone in settings["zones"]:
            with self.subTest(zone=zone):
                # The mod ignores keys it does not know, and Livonia is 12,800 m wide.
                self.assertEqual(set(zone), {"name", "x", "y", "r"})
                self.assertTrue(0 < zone["x"] < 12800 and 0 < zone["y"] < 12800)
                self.assertTrue(0 < zone["r"] < 1000)
                self.assertIn(f"| {zone['name']} | {zone['x']}, {zone['y']} | {zone['r']} m |", page)


class PlayerGuideTest(unittest.TestCase):
    def test_lists_exactly_the_installed_mods(self):
        page = (SERVER_DIR.parent / "SERVER-GUIDE-FOR-PLAYERS.md").read_text(encoding="utf-8")
        listed = [int(number) for number in re.findall(r"filedetails/\?id=(\d+)", page)]
        installed = [mod.id for mod in manage.load_mods(SERVER_DIR / "config/mods.toml")]
        self.assertEqual(listed, installed)


class RunTest(TempCase):
    def setUp(self):
        super().setUp()
        self.write(self.paths.config / "mods.toml", "mod = []")
        self.write(self.paths.config / "serverDZ.cfg", "${SERVER_PASSWORD}\n" + MISSION)
        self.write(self.paths.config / "gameplay.json", "{}")
        environment = mock.patch.dict(os.environ, SECRETS)
        environment.start()
        self.addCleanup(environment.stop)

    def test_refuses_to_start_when_not_installed(self):
        with self.assertRaises(manage.ServerError):
            manage.command_run(self.paths, argparse.Namespace(dry_run=False))

    def test_check_can_require_installed_mods(self):
        self.write(self.paths.server / "DayZServer")
        self.write(
            self.paths.config / "mods.toml", '[[mod]]\nid = 7\nfolder = "@a"\nside = "both"\nwhy = "x"\n'
        )
        with contextlib.redirect_stdout(io.StringIO()):
            manage.command_check(self.paths, argparse.Namespace(installed=False))
        with self.assertRaisesRegex(manage.ServerError, "@a"):
            manage.command_check(self.paths, argparse.Namespace(installed=True))

    def test_launch_record_uses_the_deployed_commit(self):
        self.write(self.paths.versions / "current.json", '{"repo_commit": "old", "server_build": "9"}')
        self.write(self.paths.config / "REVISION", "new\n")
        manage.record_launch(self.paths, datetime(2026, 12, 23, tzinfo=UTC), raiding_open=False)
        launch = json.loads((self.paths.versions / "launches.jsonl").read_text())
        self.assertEqual((launch["repo_commit"], launch["installed"]["server_build"]), ("new", "9"))
        self.assertIs(launch["raiding_open"], False)


if __name__ == "__main__":
    unittest.main()
