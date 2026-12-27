#!/usr/bin/env python3
"""Ask the DayZ server for its public status, as Steam's server browser does.

Use it before a restart, to see whether anyone is playing. Standard library only.
"""

import argparse
import re
import socket
import sys

REQUEST = b"\xff\xff\xff\xffTSource Engine Query\0"
CHALLENGE = 0x41
INFO = 0x49


def parse_info(reply: bytes) -> dict:
    """Parse a Steam A2S_INFO reply."""
    if len(reply) < 6 or reply[4] != INFO:
        raise ValueError("not a server information reply")
    name, world, _folder, _game, rest = reply[6:].split(b"\0", 4)
    clock = re.search(rb",(\d\d:\d\d)", rest)
    return {
        "name": name.decode("utf-8", "replace"),
        "map": world.decode("utf-8", "replace"),
        "players": rest[2],
        "max_players": rest[3],
        "password": bool(rest[7]),
        "modded": b",mod" in rest,
        "game_time": clock[1].decode() if clock else "unknown",
    }


def query(host: str, port: int, timeout: float) -> dict:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.connect((host, port))
        sock.send(REQUEST)
        reply = sock.recv(4096)
        if len(reply) >= 9 and reply[4] == CHALLENGE:
            sock.send(REQUEST + reply[5:9])
            reply = sock.recv(4096)
    return parse_info(reply)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("host", nargs="?", default="dayz.broadsky.net")
    parser.add_argument("--port", type=int, default=27016, help="Steam query port (default: 27016)")
    parser.add_argument("--timeout", type=float, default=5, help="seconds to wait (default: 5)")
    args = parser.parse_args()
    try:
        info = query(args.host, args.port, args.timeout)
    except (OSError, ValueError) as error:
        print(f"No usable answer from {args.host}:{args.port}: {error}", file=sys.stderr)
        return 1
    for key, value in info.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
