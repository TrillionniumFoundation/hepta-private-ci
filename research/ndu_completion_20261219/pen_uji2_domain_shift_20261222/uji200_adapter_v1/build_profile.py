"""Bind the installed exact compiler and declared host inputs without executing them."""
from pathlib import Path
import json
import os
import stat
from byte_inputs import (SOURCE, require, check_time, raw_file, read_file, file_identity, stamp)

PROFILE_BYTE_CAP = 2 * 1024 ** 3


def snapshot(deadline):
    plan = json.loads(raw_file(SOURCE / "TOOL_PLAN.json", deadline))
    toolroot = Path(plan["toolchain"])
    rows, objects, total = {}, {}, 0
    for row in plan["manifests"] + plan["fixed"]:
