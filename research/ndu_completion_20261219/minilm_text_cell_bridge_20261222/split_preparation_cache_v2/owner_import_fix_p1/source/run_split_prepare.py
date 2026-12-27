"""Bounded fixed split preparation/transport; only the optional local cat-file uses Owner."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE = ROOT / "prepare_source_v1"
EARLY = {"read_bytes": 0, "requested_bytes": 0, "files": {}, "compile_only": []}
STARTED = time.monotonic()


def need(ok, name):
    if not ok:
        raise RuntimeError(name)


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant")))


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def early_read(path, cap):
    need(time.monotonic() < STARTED + 30 and path.resolve(strict=True) == path,
         "bounded_canonical_bootstrap")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, "ordinary_bootstrap_member")
    need(EARLY["requested_bytes"] + before.st_size + 1 <= 16 << 20,
         "bootstrap_16MiB_read_cap")
    EARLY["requested_bytes"] += before.st_size + 1
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        need(stamp(os.fstat(f.fileno())) == stamp(before), "bootstrap_open_identity")
        raw = f.read(before.st_size + 1)
        EARLY["read_bytes"] += len(raw)
        need(len(raw) == before.st_size and stamp(os.fstat(f.fileno())) == stamp(before),
             "bootstrap_complete_file")
    need(stamp(path.lstat()) == stamp(before), "bootstrap_named_identity")
    row = {"pin": pin(raw), "metadata": stamp(before)}
    EARLY["files"][str(path)] = row
    return raw, row


def bootstrap():
    need(len(sys.argv) == 3 and __debug__ and sys.byteorder == "little"
         and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
         "isolated_fixed_two_pin_invocation")
    freeze_sha, config_sha = sys.argv[1:]
    raw, freeze_row = early_read(SOURCE / "SOURCE_FREEZE.json", 65536)
    need(freeze_row["pin"]["sha256"] == freeze_sha, "Root_selected_prepare_source_freeze")
    freeze = decode(raw)
    need(freeze["schema"] == "hepta.minilm.split-preparation-freeze.v1"
         and freeze["source_root"] == str(SOURCE) and len(freeze["files"]) <= 20,
         "fixed_prepare_source_schema")
    entries = list(SOURCE.iterdir())
    need(len(entries) == len(freeze["files"]) + 1 and {p.name for p in entries} ==
         set(freeze["files"]) | {"SOURCE_FREEZE.json"}, "complete_prepare_source_set")
    raw_files = {}
    for name, expected in sorted(freeze["files"].items()):
        need(Path(name).name == name, "flat_prepare_member")
        raw, row = early_read(SOURCE / name, 4 << 20)
        need(row["pin"] == expected, "full_prepare_source_pin:" + name)
        raw_files[name] = raw
    for name, raw in raw_files.items():
        if name.endswith(".py"):
            compile(raw, str(SOURCE / name), "exec", dont_inherit=True)
            EARLY["compile_only"].append(name)
    need(len(EARLY["compile_only"]) == 8, "eight_preparation_Python_syntax_only")
    config_raw = sys.stdin.buffer.read((128 << 10) + 1)
    need(len(config_raw) <= 128 << 10 and pin(config_raw)["sha256"] == config_sha,
         "whole_Root_selected_small_config")
    cfg = decode(config_raw)
    need(cfg["schema"] == "hepta.minilm.split-preparation-request.v1"
         and cfg["approved"] is True and cfg["source_review_complete"] is True
         and cfg["source_freeze"] == freeze_row["pin"]
         and type(cfg["source_publication"]) is str and len(cfg["source_publication"]) == 40,
         "explicit_approved_source_request")
    host = cfg["host"]
    need(host in ("desktop", "rog") and cfg["hostname"] == os.uname().nodename
         and os.uname().machine == "x86_64" and sys.version == cfg["control_version"]
         and sys.executable == ("/usr/bin/python3.12" if host == "desktop"
                                else "/usr/bin/python3.14"), "actual_control_host")
    need(cfg["action"] in ("locate", "pack", "install", "pack_build",
                          "receive_build", "git_export"), "fixed_preparation_action")
    need(cfg["scope"] == ("all" if (host == "desktop" and cfg["action"] in ("locate", "install"))
                          or (host == "rog" and cfg["action"] == "pack") else "workspace"),
         "fixed_host_material_scope")
    sys.path.insert(0, str(SOURCE))
    return cfg, pin(config_raw), freeze_row


def root_top(io):
    if not os.path.lexists(ROOT):
        return {"exists": False, "identity": None, "entries": {}}
    s = io.meta(ROOT)
    need(stat.S_ISDIR(s.st_mode) and not ROOT.is_symlink()
         and s.st_uid == os.getuid() and s.st_mode & 0o7777 == 0o700, "private_existing_split_root")
    found = {}
    with os.scandir(ROOT) as scan:
        for entry in scan:
            need(len(found) < 64, "bounded_split_top_inventory")
            found[entry.name] = stamp(io.meta(entry.path))
    return {"exists": True, "identity": stamp(s)[:5], "metadata": stamp(s), "entries": found}


def record_error(record, exc, field="first_error"):
    value = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if record.get(field) is None:
        record[field] = value
    else:
        record["cleanup_errors"].append(value)


def pack_materials(io, materials, cfg, record):
    from split_prepare_io import complete_H, verify_content
    from split_pack import pack, output_directory
    peer = "desktop" if cfg["host"] == "rog" else "rog"
    need(materials.scope == ("all" if peer == "desktop" else "workspace"),
         "only_fixed_opposite_host_material_scope")
    if cfg["host"] == "desktop":
        accepted_install = cfg["accepted_install"]
        complete_H(accepted_install["H"])
        path = ROOT / "prepare_install_desktop_v1/RESULT.json"
        installed, installed_row, _ = io.json(path, accepted_install["pin"], 32 << 20)
        need(installed["schema"] == "hepta.minilm.split-preparation-result.v1"
             and installed["action"] == "install" and installed["host"] == "desktop"
             and installed["scope"] == "all" and installed["complete"] is True
             and installed["first_error"] is None and installed["cleanup_errors"] == []
             and installed["late_output_error"] is None
             and installed["material_pin"] == materials_module.MATERIAL_PIN
             and installed["source_unchanged"] is True
             and installed["destination_full_readback"] is True,
             "accepted_desktop_materialization_before_workspace_export")
        materials.inputs["accepted_desktop_install"] = {"path": str(path), **installed_row}
        need(cfg["candidate_roots"] == {
            "checkout_v1": [str(ROOT / "checkout_v1")], "cargo_home": []},
            "only_completed_desktop_workspace_for_ROG")
    else:
        need(cfg["accepted_install"] is None, "ROG_original_material_export_no_new_install")
    accepted = cfg["accepted_locate"]
    complete_H(accepted["H"])
    source = ROOT / "prepare_inputs_v1" / ("LOCATE." + peer + ".json")
