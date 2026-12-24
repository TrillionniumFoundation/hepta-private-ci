"""Create 46 retained files, one exact runtime gate and one recovery profile. No science."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

BEGAN = time.monotonic()
CPU = time.process_time_ns()
READ_LIMIT, WRITE_LIMIT = 16 << 20, 4 << 20
ledger = dict(read_attempts=0, read_reserved_bytes=0, read_seen_bytes=0,
              whole_reads=0, read_completed_bytes=0, write_attempts=0, write_bytes=0)
root = None


def need(ok, name):
    if not ok:
        raise ValueError(name)


def check(final=False):
    need(time.monotonic() - BEGAN < (110 if final else 100), "assembly_deadline")
    if root is not None:
        st = os.statvfs(root if root.exists() else root.parent)
        need(st.f_bavail * st.f_frsize >= 256 << 20, "keep_disk_reserve")


def regular(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_regular_path")
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "ordinary_single_link_file")
    return st


def signature(st):
    return tuple(getattr(st, k) for k in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read(path, pin):
    check(final=True)
    st = regular(path)
    need(type(pin["bytes"]) is int and 0 < pin["bytes"] <= 1 << 20
         and st.st_size == pin["bytes"], "bounded_source_size")
    need(ledger["read_reserved_bytes"] + st.st_size <= READ_LIMIT, "read_reservation_cap")
    ledger["read_attempts"] += 1
    ledger["read_reserved_bytes"] += st.st_size
    chunks = []
    with path.open("rb") as stream:
        need(signature(os.fstat(stream.fileno())) == signature(st), "opened_source_identity")
        while block := stream.read(min(65536, st.st_size - sum(map(len, chunks)) + 1)):
            ledger["read_seen_bytes"] += len(block)
            need(ledger["read_seen_bytes"] <= READ_LIMIT, "actual_read_cap")
            chunks.append(block)
            need(sum(map(len, chunks)) <= st.st_size, "source_growth")
            check(final=True)
        need(signature(os.fstat(stream.fileno())) == signature(st), "opened_source_stable")
    data = b"".join(chunks)
    need(signature(regular(path)) == signature(st) and len(data) == st.st_size
         and hashlib.sha256(data).hexdigest() == pin["sha256"], "whole_source_identity")
    ledger["whole_reads"] += 1
    ledger["read_completed_bytes"] += len(data)
    return data


def write(path, data):
    check(final=True)
    need(root is not None and path.is_relative_to(root)
         and ledger["write_bytes"] + len(data) <= WRITE_LIMIT, "owned_write_cap")
    path.parent.mkdir(parents=True, exist_ok=True)
    need(path.parent.resolve(strict=True) == path.parent, "owned_parent")
    ledger["write_attempts"] += 1
    with path.open("xb") as stream:
        need(stream.write(data) == len(data), "complete_write")
        ledger["write_bytes"] += len(data)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def inventory(expected):
    need(root.resolve(strict=True) == root, "owned_root")
    found = {}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink() and (p.is_file() or p.is_dir()), "closed_ordinary_tree")
        if p.is_file():
            rel = str(p.relative_to(root))
            need(rel in expected and len(found) < 51, "exact_output_member")
            read(p, expected[rel])
            found[rel] = expected[rel]
    need(found == expected, "complete_owned_inventory")
    return found


def equal(a, b):
    return encoded(a) == encoded(b)


def make_profile(template, result, h, c):
    need(template["pending_actual_restoration"] is True
         and equal(template["restoration_result"], c["restoration_result"])
         and equal(template["restoration_H_public"], c["restoration_h"])
         and equal(h["result"], c["restoration_result"]), "actual_control_pins")
    need(h["schema"] == "hepta.runtime.libc10-restoration-actual-H.v1"
         and h["job_id"] == template["restoration_job_id"] == "1a2a7617779-d253-1a617"
         and h["request_digest"] == "1d54087cb911a306da45fb388e5e6d397905495627f0742f2929d3baaaacc08b"
         and h["host"] == "rog" and h["state"] == "succeeded"
         and type(h["exit_code"]) is int and h["exit_code"] == 0
         and h["timed_out"] is False and h["cancelled"] is False
         and all(h[n] is True for n in ("output_complete", "output_durable",
             "terminal_publication_confirmed", "stdout_eof", "stderr_eof")), "original_restoration_actual_zero")
    target = template["restored_file"]
    need(result["schema"] == "hepta.runtime.libc10-restoration.v1" and result["passed"] is True
         and result["failure"] is None and result["target_written"] is True
         and result["target_path"] == target["path"] == target["resolved"]
         and result["new_required_nlink"] == 1 and result["preserved_old_nlink_observation"] == 3
         and result["chosen_restore_mode"] == 0o755 and result["complete_wheel_verified"] is False
         and equal(result["prefix"], template["source_prefix"])
         and equal(result["source_before"], result["source_after"]), "actual_restore_result")
    for n in ("downloads", "installations", "hardlinks_created", "model_calls", "reverse_API_calls"):
        need(type(result[n]) is int and result[n] == 0, "no_new_effect:" + n)
    need(equal(result["source_location"], {n: template["source_member"][n] for n in
         ("header_offset", "data_offset", "compressed_bytes", "crc32")}), "same_retained_prefix_member")
    restored, st = result["restored_target"], result["restored_target"]["signature"]
    for n in ("st_dev", "st_ino", "st_nlink", "st_uid", "st_gid", "st_mode", "st_size",
              "st_mtime_ns", "st_ctime_ns"):
        need(type(st[n]) is int and st[n] >= 0, "original_exact_integer_stat:" + n)
    need(restored["bytes"] == st["st_size"] == target["bytes"]
         and restored["sha256"] == target["sha256"] and stat.S_ISREG(st["st_mode"])
         and st["st_nlink"] == 1 and st["st_uid"] == st["st_gid"] == 1000
         and stat.S_IMODE(st["st_mode"]) == 0o755 and st["st_ino"] > 0
         and st["st_mtime_ns"] > 0 and st["st_ctime_ns"] > 0, "exact_new_restoration_identity")
    template["restored_file"] = dict(path=target["path"], resolved=target["resolved"],
        bytes=restored["bytes"], sha256=restored["sha256"], device=st["st_dev"], inode=st["st_ino"],
        nlink=st["st_nlink"], uid=st["st_uid"], gid=st["st_gid"], mode=stat.S_IMODE(st["st_mode"]),
        mtime_ns=st["st_mtime_ns"], ctime_ns=st["st_ctime_ns"])
    template["pending_actual_restoration"] = False
    return encoded(template)


def original_tree(frozen, files):
    need(frozen.resolve(strict=True) == frozen, "old_frozen_canonical")
    names = set()
    for p in frozen.rglob("*"):
        need(not p.is_symlink() and (p.is_file() or p.is_dir()), "old_tree_ordinary")
        if p.is_file():
            names.add(str(p.relative_to(frozen)))
    need(names == set(files), "unchanged_exact_old_47_tree")


def main():
    global root
    ap = argparse.ArgumentParser()
    ap.add_argument("--contract", type=Path, required=True)
    ap.add_argument("--contract-sha256", required=True)
    a = ap.parse_args()
    record = dict(passed=False, errors=[], source_only=True, model_calls=0, array_decodes=0,
                  research_imports=0, AST_calls=0, library_writes=0, automatic_retry=False)
    expected, made = {}, False
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1, "fixed_python_flags")
        cp = dict(bytes=regular(a.contract).st_size, sha256=a.contract_sha256)
        c = json.loads(read(a.contract, cp))
        need(c["schema"] == "hepta.usps.explicit-runtime-recovery-assembly.v1"
             and c["scientific_execution"] is False, "recovery_assembly_contract")
        root = Path(c["output_root"])
        need(root.is_absolute() and root.parent.resolve(strict=True) == root.parent
             and not root.exists() and not root.is_symlink(), "fresh_owned_root")
        disk = os.statvfs(root.parent)
        need(disk.f_bavail * disk.f_frsize >= 512 << 20, "initial_disk_reserve")
        control_names = ("old_source_plan", "old_metadata_failure", "profile_template",
                         "restoration_result", "restoration_h", "new_gate", "assembler_source")
        raw = {n: read(Path(c[n]["path"]), c[n]) for n in control_names}
        need(Path(__file__).resolve(strict=True) == Path(c["assembler_source"]["path"]),
             "fixed_assembler_location")
        prior = json.loads(raw["old_source_plan"])
        failure = json.loads(raw["old_metadata_failure"])
        need(prior["schema"] == "hepta.usps.frozen-evaluation.source-plan.v1"
             and len(prior["files"]) == 47 and failure["passed"] is False, "retained_failed_old_epoch")
        old_root = Path(c["old_frozen_root"])
        need(prior["locations"]["frozen_root"] == str(old_root), "fixed_old_tree")
        original_tree(old_root, prior["files"])
        old_data = {}
        for rel, pin in sorted(prior["files"].items()):
            need(not Path(rel).is_absolute() and ".." not in Path(rel).parts, "safe_old_relative")
            old_data[rel] = read(old_root / rel, pin)
        profile = make_profile(json.loads(raw["profile_template"]),
                               json.loads(raw["restoration_result"]), json.loads(raw["restoration_h"]), c)
        need(json.loads(old_data["PLAN.json"]) == prior["plan"]
             and prior["limits"] == prior["plan"]["limits"], "unchanged_scientific_plan")
        need(c["expected_initial_sources"] == 48 and c["expected_final_sources"] == 50
             and c["metadata_generated"] == ["execution/RUNTIME_EXTRA.json", "SOURCE_FREEZE.json"],
             "48_then_50_sources")
        locations = {n: str(root / Path(p).relative_to(old_root.parent))
                     for n, p in prior["locations"].items()}
        need(equal(locations, c["locations"]), "new_owned_locations_only")
        root.mkdir()
        made = True
        frozen = root / "frozen_v1"
        data = old_data | {"execution/usps_gate.py": raw["new_gate"],
                          "execution/RUNTIME_RECOVERY.json": profile}
        need(len(data) == 48, "exact_46_plus_gate_plus_profile")
        mechanical = json.loads(old_data["MECHANICAL_REFERENCES.json"])["files"]
        need(len(mechanical) == 19 and "execution/usps_gate.py" not in mechanical,
             "new_gate_outside_unchanged_mechanical_set")
        for name, pin in mechanical.items():
            need(prior["files"][name] == {k: pin[k] for k in ("bytes", "sha256")}
                 and data[name] == old_data[name], "all_19_mechanical_bytes_preserved:" + name)
        for rel, content in sorted(data.items()):
            expected["frozen_v1/" + rel] = write(frozen / rel, content)
        source_files = {n: expected["frozen_v1/" + n] for n in data}
        planned = dict(prior, files=source_files, locations=locations)
        expected["SOURCE_PLAN.json"] = write(root / "SOURCE_PLAN.json", encoded(planned))
        original_tree(old_root, prior["files"])
        for rel, pin in sorted(prior["files"].items()):
            read(old_root / rel, pin)
        for n in control_names:
            read(Path(c[n]["path"]), c[n])
        read(a.contract, cp)
        inventory(expected)
        check()
        record.update(passed=True, initial_source_count=48, unchanged_old_sources=46,
            replaced_runtime_gate=1, runtime_gate_path="execution/usps_gate.py",
            unchanged_mechanical_references=19, generated_recovery_profile=1,
            source_bytes=sum(p["bytes"] for p in source_files.values()),
            source_plan=expected["SOURCE_PLAN.json"], recovery_profile=source_files["execution/RUNTIME_RECOVERY.json"],
            restoration_job_id="1a2a7617779-d253-1a617", original_metadata_H="1a2a74e3869-d253-1a366",
            original_metadata_failure=c["old_metadata_failure"], old_source_plan=c["old_source_plan"],
            source_files=source_files, next_phase="metadata_only_not_executed", limits=c["limits"])
    except BaseException:
        record["errors"].append(traceback.format_exc())
    if made:
        record.update(IO=dict(ledger), wall_before_seal_ns=int((time.monotonic() - BEGAN) * 1e9),
                      cpu_before_seal_ns=time.process_time_ns() - CPU)
        expected["assembly_v1/RESULT.json"] = write(root / "assembly_v1/RESULT.json", encoded(record))
        expected["assembly_v1/MANIFEST.json"] = write(root / "assembly_v1/MANIFEST.json", encoded(expected))
        inventory(expected)
        check(final=True)
    print(json.dumps(dict(passed=record["passed"], output_root=str(root) if made else None,
                          files=len(expected), actual_IO=ledger, errors=record["errors"])), flush=True)
    check(final=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
