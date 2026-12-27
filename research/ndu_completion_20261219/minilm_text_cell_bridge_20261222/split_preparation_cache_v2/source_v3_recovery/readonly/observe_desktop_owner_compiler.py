"""Fixed desktop identity comparison; no compiler, Owner, child, network or filesystem writes."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE = ROOT / "source_v2"
START = time.monotonic()
WORK, FINAL = START + 270.0, START + 570.0
READ_CAP, READ_CALL_CAP = 8 << 30, 200000
OBJECT_CAP, COMPILER_CAP, OUTPUT_CAP = 512 << 20, 2 << 30, 2 << 20
META_PINS = {
    "source_v2/SOURCE_FREEZE.json": {
        "bytes": 3388,
        "sha256": "a8b11714f15c5ed0499f5676bba7dd2b603e28f99bde4f832d759339e63edaeb"
    },
    "source_v2/HOST_EPOCHS.json": {
        "bytes": 3765,
        "sha256": "9d528a8054ee298ca1d9e1b560edc15270d02c62041708d039416e2bf4f70d72"
    },
    "source_v2/TOOL_PLAN.desktop.json": {
        "bytes": 13780,
        "sha256": "8cf650fec6e085adde2af36ecf0eba1c1c461a288554de5b6783fbe278f8cdc3"
    },
    "source_v2/OWNER_RUNTIME.desktop.json": {
        "bytes": 2408,
        "sha256": "ea14cf4019b3897b0a9e8ec814699c97ecbe17e971d4b89686b4cbfe7cba2c3a"
    },
    "COMPILER_PROFILE.desktop.actual.json": {
        "bytes": 64485,
        "sha256": "74db11fbdac837b135d9124cc1b015f3493deb3b56f33532a2dd41b13e095507"
    }
}
EXPECTED_CONTROL = "3.12.3 (main, Dec 15 2026, 18:28:39) [GCC 13.3.0]"
LIBC = "/usr/lib/x86_64-linux-gnu/libc.so.6"
PRIOR_LIBC = {
    "pin": {"bytes": 2125328,
      "sha256": "18840a43bdeaf17ca5ff5d8f05c1faf72eba59697d0f272594fd35aa6d3a8e8a"},
    "file_info_version": "2050:36488508:2125328:1797868309000000000:1798346058557242893",
    "uid": 0, "gid": 0, "mode": 0o755, "nlink": 2,
}
IO = {"opens": 0, "closes": 0, "read_calls": 0, "read_requested_bytes": 0,
      "read_returned_bytes": 0, "lstat_calls": 0, "resolve_calls": 0, "readlink_calls": 0}
CLEANUP = []
REPORT = {
    "schema": "hepta.minilm.desktop-owner-compiler-link-comparison.v1",
    "host": "desktop", "root": str(ROOT), "first_error": None, "cleanup_errors": CLEANUP,
    "observation_complete": False, "qualification_approved": False,
    "prior_failure_normal": "ef86b0905064e18916b57bed633ae9e5b6f50d22",
    "prior_failure_RESULT": {"bytes": 24294,
        "sha256": "f4af4363f0e4671115d2d82bd218f4c38d48a4cfbef8dea9c655525b621aace9"},
    "inputs_before": {}, "inputs_after": {}, "snapshots": {}, "hash_attempts": [],
    "profile_comparison": None, "fresh_compiler_profile_candidate": None,
    "original_files_modified": False, "hardlink_names_enumerated": False,
    "filesystem_write_calls": 0, "Owner_calls": 0, "compiler_calls": 0,
    "model_calls": 0, "child_processes": 0, "network_calls": 0, "directory_scans": 0,
    "scope": "Fixed15 roles,97 plan paths,5 manifests,7 fixed inputs; filesystem identity, not loaded-library attestation or execution admission.",
    "receipt_scope": "Data snapshot before stdout delivery; original H0 and full stdout/dual EOF required.",
}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def check(deadline):
    need(time.monotonic() < deadline, "readonly_absolute_deadline")

def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out

def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def lst(path):
    need(IO["lstat_calls"] < 8192, "explicit_lstat_cap")
    IO["lstat_calls"] += 1
    return Path(path).lstat()

def resolve(path):
    need(IO["resolve_calls"] < 2048, "explicit_resolve_cap")
    IO["resolve_calls"] += 1
    return Path(path).resolve(strict=True)

def link(path):
    need(IO["readlink_calls"] < 512, "explicit_readlink_cap")
    IO["readlink_calls"] += 1
    return os.readlink(path)

def failure(exc):
    if REPORT["first_error"] is None:
        REPORT["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}

def read_regular(path, deadline, cap, label, single=True, keep=False):
    check(deadline)
    path = Path(path)
    need(path.is_absolute() and resolve(path) == path, "canonical_read_target")
    before = lst(path)
    need(stat.S_ISREG(before.st_mode) and (not single or before.st_nlink == 1),
         "bounded_regular_read_contract")
    need(0 <= before.st_size <= cap, "fixed_object_byte_cap")
    need(len(REPORT["hash_attempts"]) < 256, "hash_attempt_cap")
    attempt = {"label": label, "path": str(path), "complete": False,
               "before": stamp(before), "returned_bytes": 0, "pin": None}
    REPORT["hash_attempts"].append(attempt)
    fd, error, chunks = None, None, []
    digest, total = hashlib.sha256(), 0
    try:
        need(IO["opens"] < 256, "explicit_open_cap")
        IO["opens"] += 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        need(stamp(os.fstat(fd)) == stamp(before), "opened_identity")
        while True:
            check(deadline)
            ask = min(65536, before.st_size - total + 1)
            need(ask > 0 and IO["read_calls"] < READ_CALL_CAP
                 and IO["read_requested_bytes"] + ask <= READ_CAP, "bounded_read_request")
            IO["read_calls"] += 1
            IO["read_requested_bytes"] += ask
            block = os.read(fd, ask)
            IO["read_returned_bytes"] += len(block)
            total += len(block)
            attempt["returned_bytes"] = total
            need(total <= before.st_size, "no_file_growth")
            if not block:
                break
            digest.update(block)
            if keep:
                chunks.append(block)
        need(total == before.st_size, "whole_file_and_EOF")
        need(stamp(os.fstat(fd)) == stamp(before)
             and stamp(lst(path)) == stamp(before) and resolve(path) == path,
             "whole_read_metadata_stable")
    except BaseException as exc:
        error = exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
                IO["closes"] += 1
            except BaseException as exc:
                CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000],
                                "path": str(path)})
                if error is None:
                    error = exc
    if error is not None:
        attempt["error"] = {"type": type(error).__name__, "message": str(error)[:1000]}
        attempt["prefix_sha256"] = digest.hexdigest()
        raise error
    result = {"pin": {"bytes": total, "sha256": digest.hexdigest()},
              "metadata": stamp(before)}
    attempt.update(complete=True, pin=result["pin"])
    return result, b"".join(chunks) if keep else None

def meta_inputs(label, deadline):
    values, raw_values = {}, {}
    for relative, expected in META_PINS.items():
        row, raw = read_regular(ROOT / relative, deadline, 1 << 20,
                                label + ":" + relative, single=True, keep=True)
        REPORT["inputs_" + label][relative] = row
        need(row["pin"] == expected, "original_metadata_full_pin:" + relative)
        values[relative], raw_values[relative] = decode(raw), raw
    return values, raw_values

def alias_row(name, toolroot, deadline):
    check(deadline)
    path = Path(name)
    need(path.is_absolute() and str(path) == name and ".." not in path.parts,
         "fixed_absolute_declared_path")
    before = lst(path)
    target = resolve(path)
    need(target.is_relative_to(toolroot) or target.is_relative_to("/usr"),
         "same_declared_target_domain")
    target_text = link(path) if stat.S_ISLNK(before.st_mode) else None
    need(len(str(target)) <= 512 and (target_text is None or len(target_text) <= 512),
         "bounded_alias_text")
    need(stamp(lst(path)) == stamp(before) and resolve(path) == target,
         "alias_stable_during_observation")
    return {"resolved": str(target), "link_target": target_text,
            "metadata": stamp(before)}

def validate_inputs(values):
    freeze = values["source_v2/SOURCE_FREEZE.json"]
    hosts = values["source_v2/HOST_EPOCHS.json"]
    plan = values["source_v2/TOOL_PLAN.desktop.json"]
    owner = values["source_v2/OWNER_RUNTIME.desktop.json"]
    old_profile = values["COMPILER_PROFILE.desktop.actual.json"]
    need(freeze["source_root"] == str(SOURCE) and len(freeze["files"]) == 24,
         "same_source_v2_descriptor")
    for name in ("HOST_EPOCHS.json", "TOOL_PLAN.desktop.json", "OWNER_RUNTIME.desktop.json"):
        need(freeze["files"][name] == META_PINS["source_v2/" + name],
             "same_frozen_metadata:" + name)
    host = hosts["hosts"]["build"]
    need(host["host_alias"] == "desktop" and host["hostname"] == os.uname().nodename == "qian-qi"
         and host["machine"] == os.uname().machine == "x86_64"
         and host["control_version"] == sys.version == EXPECTED_CONTROL,
         "same_desktop_controller")
    need(host["tool_plan_pin"] == META_PINS["source_v2/TOOL_PLAN.desktop.json"]
         and host["owner_runtime_pin"] == META_PINS["source_v2/OWNER_RUNTIME.desktop.json"]
         and host["compiler_profile_pin"] == META_PINS["COMPILER_PROFILE.desktop.actual.json"],
         "original_profile_descriptors_unchanged")
    need(type(plan["files"]) is list and len(plan["files"]) == 97
         and len(set(plan["files"])) == 97 and len(plan["manifests"]) == 5
         and len(plan["fixed"]) == 7, "fixed97_plus5_plus7_scope")
    roles = host["owner_roles"]
    need(type(roles) is dict and len(roles) == 15 and len(set(roles.values())) == 15
         and set(roles.values()) == set(owner["files"])
         and roles["libc"] == LIBC and owner["files"][LIBC] == PRIOR_LIBC["pin"],
         "all_fifteen_original_roles_and_libc_pin")
    need(old_profile["schema"] == "ndu.owner.compiler-profile.v1"
         and old_profile["toolchain"] == plan["toolchain"]
         and old_profile["target"] == plan["target"]
         and old_profile["scope"] == plan["scope"]
         and old_profile["snapshot_executes_compiler"] is False
         and set(old_profile["rows"]) == set(plan["files"]),
         "same_original97_compiler_profile")
    names = set(plan["files"]) | set(owner["files"]) | {
        row["path"] for row in plan["manifests"] + plan["fixed"]}
    need(len(names) == 116, "fixed116_distinct_named_paths")
    return plan, owner, host, old_profile

def snapshot(label, deadline, plan, owner, host):
    toolroot = Path(plan["toolchain"])
    seeds = plan["manifests"] + plan["fixed"]
    names = sorted(set(plan["files"]) | set(owner["files"]) | {x["path"] for x in seeds})
    out = {"aliases": {}, "objects": {}, "roles": {}, "seed_checks": {},
           "compiler_profile": None, "complete": False}
    REPORT["snapshots"][label] = out
    for name in names:
        out["aliases"][name] = alias_row(name, toolroot, deadline)
    compiler_targets = {out["aliases"][name]["resolved"] for name in plan["files"]}
    owner_targets = {out["aliases"][name]["resolved"] for name in owner["files"]}
    seed_targets = {out["aliases"][x["path"]]["resolved"] for x in seeds}
    targets = sorted(compiler_targets | owner_targets | seed_targets)
    need(len(targets) <= 116, "bounded_resolved_union")
    compiler_total = 0
    for target in targets:
        limits = [OBJECT_CAP]
        if target in owner_targets:
            limits.append(32 << 20)
        if target in seed_targets:
            limits.append(64 << 20)
        if target in compiler_targets:
            limits.append(COMPILER_CAP - compiler_total)
        # Diagnostic-only hashing. No admission helper is imported or changed.
        observed, _ = read_regular(target, deadline, min(limits), label + ":object",
                                   single=False)
        out["objects"][target] = observed
        if target in compiler_targets:
            compiler_total += observed["pin"]["bytes"]
            need(compiler_total <= COMPILER_CAP, "original2GiB_compiler_profile_cap")
    for name in names:
        need(alias_row(name, toolroot, deadline) == out["aliases"][name],
             "whole_pass_alias_metadata_stable:" + name)
    for role, name in host["owner_roles"].items():
        alias = out["aliases"][name]
        observed = out["objects"][alias["resolved"]]
        metadata = observed["metadata"]
        out["roles"][role] = {
            "path": name, "resolved": alias["resolved"], "pin": observed["pin"],
            "metadata": metadata, "expected_pin": owner["files"][name],
            "byte_match": observed["pin"] == owner["files"][name],
            "production_default_single_gate": alias["resolved"] == name
                and stat.S_ISREG(alias["metadata"][2]) and metadata[5] == 1,
        }
    for row in seeds:
        name = row["path"]
        alias = out["aliases"][name]
        observed = out["objects"][alias["resolved"]]
        out["seed_checks"][name] = {
            "pin": observed["pin"], "metadata": observed["metadata"],
            "expected_pin": row["pin"], "byte_match": observed["pin"] == row["pin"],
            "production_default_single_gate": alias["resolved"] == name
                and stat.S_ISREG(alias["metadata"][2]) and observed["metadata"][5] == 1,
        }
    out["compiler_profile"] = {
        "schema": "ndu.owner.compiler-profile.v1", "toolchain": str(toolroot),
        "target": plan["target"],
        "rows": {name: out["aliases"][name] for name in plan["files"]},
        "objects": {name: out["objects"][name] for name in sorted(compiler_targets)},
        "bytes": compiler_total, "scope": plan["scope"], "snapshot_executes_compiler": False,
    }
    out["complete"] = True
    return out

def compare_to_original(snapshot, plan, old):
    profile = snapshot["compiler_profile"]
    changes = {"rows": {}, "objects": {}, "root_fields": {}}
    for key in ("schema", "toolchain", "target", "bytes", "scope", "snapshot_executes_compiler"):
        if profile[key] != old[key]:
            changes["root_fields"][key] = {"old": old[key], "new": profile[key]}
    for name in sorted(set(old["rows"]) | set(profile["rows"])):
        previous, current = old["rows"].get(name), profile["rows"].get(name)
        if previous != current:
            changes["rows"][name] = {"old": previous, "new": current}
    for name in sorted(set(old["objects"]) | set(profile["objects"])):
        previous, current = old["objects"].get(name), profile["objects"].get(name)
        if previous != current:
            changes["objects"][name] = {"old": previous, "new": current}
    role_failures = {name: value for name, value in snapshot["roles"].items()
                     if not value["byte_match"] or not value["production_default_single_gate"]}
    seed_failures = {name: value for name, value in snapshot["seed_checks"].items()
                     if not value["byte_match"] or not value["production_default_single_gate"]}
    current = snapshot["roles"]["libc"]
    m = current["metadata"]
    version = ":".join(str(m[i]) for i in (0, 1, 6, 7, 8))
    libc_rule = {
        "path": LIBC, "pin": current["pin"], "metadata": m,
        "file_info_version": version,
        "same_root_post_failure_identity": version == PRIOR_LIBC["file_info_version"]
            and current["pin"] == PRIOR_LIBC["pin"]
            and m[3] == m[4] == 0 and stat.S_IMODE(m[2]) == 0o755 and m[5] == 2,
        "narrow_readonly_candidate_satisfied": current["resolved"] == LIBC
            and current["pin"] == PRIOR_LIBC["pin"] and stat.S_ISREG(m[2])
            and m[3] == m[4] == 0 and stat.S_IMODE(m[2]) == 0o755 and m[5] == 2,
        "declared_aliases": [name for name, row in snapshot["aliases"].items()
                             if row["resolved"] == LIBC],
        "second_hardlink_name_proved": False,
        "approved_for_production": False,
    }
    return {
        "compiler_profile_semantically_equal": profile == old,
        "all_owner_byte_pins_match": all(r["byte_match"] for r in snapshot["roles"].values()),
        "all_seed_byte_pins_match": all(r["byte_match"] for r in snapshot["seed_checks"].values()),
        "all_old_compiler_objects_byte_match": set(profile["objects"]) == set(old["objects"])
            and all(profile["objects"][name]["pin"] == old["objects"][name]["pin"]
                    for name in profile["objects"]),
        "changed": changes, "owner_default_single_gate_failures": role_failures,
        "manifest_or_fixed_default_single_gate_failures": seed_failures,
        "libc_readonly_rule_candidate": libc_rule,
        "production_byte_inputs_single_default_unchanged": True,
        "interpretation": "Differences are observed, not waived. Root must accept any new profile and a separately frozen local libc rule before a new build.",
    }

def main():
    values = raws = plan = owner = host = old_profile = None
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and sys.executable == "/usr/bin/python3.12"
             and sys.version_info[:2] == (3, 12) and sys.version == EXPECTED_CONTROL
             and os.getpriority(os.PRIO_PROCESS, 0) == 10, "fixed_readonly_controller")
        need(resolve(ROOT) == ROOT and stat.S_ISDIR(lst(ROOT).st_mode), "existing_canonical_root")
        values, raws = meta_inputs("before", WORK)
        plan, owner, host, old_profile = validate_inputs(values)
        first = snapshot("before", WORK, plan, owner, host)
        last = snapshot("after", FINAL, plan, owner, host)
        need(first == last, "all_named_aliases_full_bytes_and_metadata_equal_across_passes")
        REPORT["profile_comparison"] = compare_to_original(last, plan, old_profile)
        fresh = last["compiler_profile"]
        raw = raws["COMPILER_PROFILE.desktop.actual.json"] if fresh == old_profile else canonical(fresh)
        need(len(raw) <= 1 << 20, "fresh_profile_raw_bound")
        REPORT["fresh_compiler_profile_candidate"] = {
            "raw_utf8": raw.decode("utf-8"), "pin": pin(raw),
            "uses_original_raw_if_semantically_equal": fresh == old_profile,
            "written_to_filesystem": False, "Root_accepted": False,
        }
    except BaseException as exc:
        failure(exc)
    finally:
        if REPORT["inputs_before"]:
            try:
                meta_inputs("after", FINAL)
                need(REPORT["inputs_before"] == REPORT["inputs_after"],
                     "all_five_original_input_pins_and_metadata_unchanged")
            except BaseException as exc:
                failure(exc)
        if CLEANUP:
            failure(RuntimeError("readonly_close_error"))
        REPORT["io"] = dict(IO)
        REPORT["elapsed_before_stdout"] = time.monotonic() - START
        REPORT["observation_complete"] = (
            REPORT["first_error"] is None and not CLEANUP
            and REPORT["snapshots"].get("before", {}).get("complete") is True
            and REPORT["snapshots"].get("after", {}).get("complete") is True
            and REPORT["fresh_compiler_profile_candidate"] is not None)
    raw = canonical(REPORT)
    if len(raw) > OUTPUT_CAP:
        raw = canonical({
            "schema": REPORT["schema"], "observation_complete": False,
            "first_error": {"type": "ValueError", "message": "bounded_stdout_report"},
            "unemitted_report_pin": pin(raw), "full_report_delivered": False, "io": IO})
        code = 1
    else:
        code = 0 if REPORT["observation_complete"] else 1
    try:
        check(FINAL)
        count = sys.stdout.buffer.write(raw)
        need(count == len(raw), "whole_stdout_write")
        sys.stdout.buffer.flush()
        check(FINAL)
    except BaseException as exc:
        try:
            sys.stderr.write("readonly_stdout_delivery_failed:" + type(exc).__name__ + "\n")
            sys.stderr.flush()
        except BaseException:
            pass
        return 1
    return code

if __name__ == "__main__":
    raise SystemExit(main())
