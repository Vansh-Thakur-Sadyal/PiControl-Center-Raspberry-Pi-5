#!/usr/bin/env python3
"""Narrow, allow-listed boot-config editor. Intended to be invoked with pkexec."""
import glob
import os
import re
import shutil
import sys
from datetime import datetime

BEGIN = "# BEGIN FAN CONTROL V2 OVERCLOCK"
END = "# END FAN CONTROL V2 OVERCLOCK"
PROFILES = {
    "stock": None,
    "balanced": 2600,
    "performance": 2800,
}

def config_path():
    for p in ("/boot/firmware/config.txt", "/boot/config.txt"):
        if os.path.isfile(p):
            return p
    raise RuntimeError("Could not locate config.txt")

def main():
    if os.geteuid() != 0:
        raise SystemExit("Must be run through pkexec/root")
    if len(sys.argv) != 2 or sys.argv[1] not in PROFILES:
        raise SystemExit("Invalid profile")
    profile = sys.argv[1]
    path = config_path()
    with open(path, "r", encoding="utf-8") as f:
        original = f.read()
    backup = path + ".fancontrol-v2.bak"
    if not os.path.exists(backup):
        shutil.copy2(path, backup)

    # Remove only the block owned by this application.
    pattern = re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?"
    updated = re.sub(pattern, "", original, flags=re.S).rstrip() + "\n"
    freq = PROFILES[profile]
    if freq:
        updated += (
            "\n" + BEGIN + "\n"
            "[all]\n"
            f"arm_freq={freq}\n"
            END + "\n"
        )
    temp = path + ".fancontrol-v2.tmp"
    with open(temp, "w", encoding="utf-8") as f:
        f.write(updated)
        f.flush()
        os.fsync(f.fileno())
    shutil.copymode(path, temp)
    os.replace(temp, path)
    print(f"Applied {profile} profile to {path}. Reboot required.")

if __name__ == "__main__":
    main()
