#!/usr/bin/env python3
"""Materialize an exact three-crate source leaf; no build, test or model call."""

import argparse
import copy
import json
from pathlib import Path
import re
import shutil
import tomllib

from execution_support_v1 import checked_file
from execution_support_v1 import file_record
from execution_support_v1 import read_freeze
from execution_support_v1 import write_bytes_new
from execution_support_v1 import write_json_new


def checked_templates(work, template):
    original = tomllib.loads((work / "codex-rs/Cargo.toml").read_text())
    scoped = tomllib.loads((template / "Cargo.toml").read_text())
    if scoped["workspace"]["members"] != ["hepta-neuron", "hepta-types", "hepta-infer-core"]:
        raise ValueError("unexpected leaf members")
    for field in ("package", "lints"):
        if original["workspace"][field] != scoped["workspace"][field]:
            raise ValueError(f"workspace {field} changed")
    if original["profile"] != scoped["profile"]:
        raise ValueError("workspace build profiles changed")
    for name, declaration in scoped["workspace"]["dependencies"].items():
        if original["workspace"]["dependencies"].get(name) != declaration:
            raise ValueError(f"workspace dependency changed: {name}")
    key = lambda item: (item["name"], item["version"], item.get("source"))
    complete_lock = tomllib.loads((work / "codex-rs/Cargo.lock").read_text())
    scoped_lock = tomllib.loads((template / "Cargo.lock").read_text())
    complete = {key(item): item for item in complete_lock["package"]}
    for item in scoped_lock["package"]:
        if key(item) not in complete:
            raise ValueError("leaf lock introduced a package version")
        if complete[key(item)].get("checksum") != item.get("checksum"):
            raise ValueError("leaf lock checksum changed")
    stock = tomllib.loads((work / "codex-rs/.config/nextest.toml").read_text())
    selected = tomllib.loads((template / "nextest.toml").read_text())
    projected = copy.deepcopy(stock)
    removed = []
    allowed = {"codex-hepta-neuron", "codex-hepta-types", "codex-hepta-infer-core"}
    for profile_name, profile in projected.get("profile", {}).items():
        if "overrides" not in profile:
            continue
        kept = []
        for override in profile["overrides"]:
            selector = override["filter"]
            packages = re.findall(r"package\(([^)]+)\)", selector)
            if packages and all(package not in allowed for package in packages):
                if len(packages) != 1 or not selector.startswith(f"package({packages[0]}) & "):
                    raise ValueError("unreviewed nonlocal nextest filter form")
                removed.append({"profile": profile_name, "override": override})
            else:
                kept.append(override)
        if kept:
            profile["overrides"] = kept
        else:
            profile.pop("overrides")
    if projected != selected:
        raise ValueError("leaf nextest changes more than unreachable package overrides")
    return {"lock_packages": len(scoped_lock["package"]), "removed_unreachable_overrides": removed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    if not args.evidence_root.is_absolute():
        raise ValueError("absolute owned evidence root required")
    freeze = read_freeze(args.freeze, args.freeze_sha256)
    work = Path(freeze["worktree"])
    template = Path(__file__).resolve().parent / "leaf_templates"
    checked = checked_templates(work, template)
    args.evidence_root.mkdir(parents=True, exist_ok=True)
    leaf = args.evidence_root / "leaf-v1"
    leaf.mkdir(exist_ok=False)
    rows = []
    for item in freeze["crate_files"]:
        source = work / item["path"]
        data = checked_file(source, item)
        target = leaf / item["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        write_bytes_new(target, data)
        shutil.copymode(source, target)
        rows.append(file_record(target))
    for item in freeze["leaf_config_files"]:
        data = checked_file(work / item["source"], item)
        target = leaf / item["destination"]
        target.parent.mkdir(parents=True, exist_ok=True)
        write_bytes_new(target, data)
    receipt = {
        "source_freeze_sha256": args.freeze_sha256,
        "leaf": str(leaf),
        "copied_crate_files": rows,
        "leaf_config_files": freeze["leaf_config_files"],
        "workspace_package_lints_profiles_used_dependencies_unchanged": True,
        "lock_versions_and_checksums_match_original_workspace": True,
        **checked,
        "new_builds": 0,
        "new_tests": 0,
        "new_solver_calls": 0,
        "new_model_calls": 0,
        "scope": "three complete crates; not a full workspace or production qualification",
    }
    write_json_new(args.evidence_root / "LEAF_PREPARATION.json", receipt)
    print(json.dumps({"leaf": str(leaf), "copied_files": len(rows), **checked}, sort_keys=True))


if __name__ == "__main__":
    main()
