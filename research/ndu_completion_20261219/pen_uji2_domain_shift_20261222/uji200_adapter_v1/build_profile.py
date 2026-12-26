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
        require(file_identity(row["path"], deadline) == row["pin"], "fixed_tool_or_manifest_identity")
    for name in plan["files"]:
        path = Path(name)
        before = path.lstat()
        resolved = path.resolve(strict=True)
        require(resolved.is_relative_to(toolroot) or resolved.is_relative_to("/usr"), "declared_tool_target")
        link = os.readlink(path) if stat.S_ISLNK(before.st_mode) else None
        if str(resolved) not in objects:
            st = resolved.lstat()
            require(st.st_size <= PROFILE_BYTE_CAP - total, "compiler_profile_byte_cap")
            pin, _, metadata = read_file(resolved, deadline, single=False)
            total += pin["bytes"]
            objects[str(resolved)] = {"pin": pin, "metadata": metadata}
        require(stamp(path.lstat()) == stamp(before) and path.resolve(strict=True) == resolved,
                "compiler_alias_stable")
        rows[name] = {"resolved": str(resolved), "link_target": link, "metadata": list(stamp(before))}
        check_time(deadline)
    return {"schema": "ndu.owner.compiler-profile.v1", "toolchain": str(toolroot),
            "target": plan["target"], "rows": rows, "objects": objects, "bytes": total,
            "scope": plan["scope"], "snapshot_executes_compiler": False}
