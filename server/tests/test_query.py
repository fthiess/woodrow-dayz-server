"""Tests for scripts/query.py."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import query  # noqa: E402

REPLY = (
    b"\xff\xff\xff\xffI\x11Test Server\0enoch\0dayz\0\0"
    + bytes([0, 0, 3, 20, 0, ord("d"), ord("l"), 1, 1])
    + b"1.30.1\0\xb1\xfe\x08battleye,etm12.000000,mod,15:24\0"
)


class ParseTest(unittest.TestCase):
    def test_reads_the_fields(self):
        self.assertEqual(
            query.parse_info(REPLY),
            {
                "name": "Test Server",
                "map": "enoch",
                "players": 3,
                "max_players": 20,
                "password": True,
                "modded": True,
                "game_time": "15:24",
            },
        )

    def test_rejects_other_replies(self):
        for reply in (b"", b"\xff\xff\xff\xffA1234"):
            with self.subTest(reply), self.assertRaises(ValueError):
                query.parse_info(reply)


if __name__ == "__main__":
    unittest.main()
