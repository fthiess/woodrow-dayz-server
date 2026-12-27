#!/usr/bin/env python3
"""Pack and sign workshop/WoodrowTweaks into Woodrow Serverpack, ready to publish.

Runs on the owner's PC, because it needs DayZ Tools. It publishes nothing.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "server"))

import manage  # noqa: E402

TOOLS = Path("C:/Program Files (x86)/Steam/steamapps/common/DayZ Tools/Bin/DsUtils")
KEY = "WoodrowTweaks"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pack", type=Path, default=REPO.parent / "lbmaster/workshop/@woodrow_serverpack")
    parser.add_argument("--keys", type=Path, default=REPO.parent / "signing", help="never put this in git")
    parser.add_argument("--dry-run", action="store_true", help="only show what would be written")
    args = parser.parse_args()

    addon = args.pack / "Addons/WoodrowTweaks.pbo"
    if args.dry_run:
        print(f"Would write {addon}, its signature and {args.pack / 'keys' / f'{KEY}.bikey'}")
        return 0
    if not addon.parent.is_dir():
        print(f"Error: {args.pack} is not the pack's folder", file=sys.stderr)
        return 1

    private = args.keys / f"{KEY}.biprivatekey"
    if not private.exists():
        args.keys.mkdir(exist_ok=True)
        subprocess.run([TOOLS / "DSCreateKey.exe", KEY], cwd=args.keys, check=True)
        print(f"Made a new signing key: {private}")

    addon.write_bytes(manage.pack_pbo(REPO / "workshop/WoodrowTweaks", "WoodrowTweaks"))
    for old in addon.parent.glob(f"{addon.name}.*.bisign"):
        old.unlink()
    subprocess.run([TOOLS / "DSSignFile.exe", private, addon], check=True)
    shutil.copyfile(args.keys / f"{KEY}.bikey", args.pack / "keys" / f"{KEY}.bikey")
    signatures = list(addon.parent.glob(f"{addon.name}.*.bisign"))
    if len(signatures) != 1:
        print("Error: the file was not signed", file=sys.stderr)
        return 1
    print(f"Ready to publish: {addon} and {signatures[0].name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
