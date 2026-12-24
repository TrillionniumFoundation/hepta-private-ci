"""Create one exact 47-file tree. No import/AST of research modules, arrays or science."""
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
            need(rel in expected and len(found) < 50, "exact_output_member")
            read(p, expected[rel])
            found[rel] = expected[rel]
    need(found == expected, "complete_owned_inventory")
    return found


def main():
    global root
    ap = argparse.ArgumentParser()
    ap.add_argument("--contract", type=Path, required=True)
    ap.add_argument("--contract-sha256", required=True)
    a = ap.parse_args()
    record = dict(passed=False, errors=[], source_only=True, model_calls=0,
                  array_decodes=0, research_imports=0, AST_calls=0, automatic_retry=False)
    expected = {}
    made = False
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1, "fixed_python_flags")
        cp = dict(bytes=regular(a.contract).st_size, sha256=a.contract_sha256)
        raw = read(a.contract, cp)
        c = json.loads(raw)
        need(c["schema"] == "hepta.usps.strict-byte-assembly.v1" and c["scientific_execution"] is False,
             "assembly_contract")
        root = Path(c["output_root"])
        need(root.is_absolute() and root.parent.resolve(strict=True) == root.parent
             and not root.exists() and not root.is_symlink(), "fresh_owned_root")
        disk = os.statvfs(root.parent)
        need(disk.f_bavail * disk.f_frsize >= 512 << 20, "initial_disk_reserve")
        mapping = json.loads(read(Path(c["reuse_map"]["path"]), c["reuse_map"]))
        manifest = json.loads(read(Path(c["source_manifest"]["path"]), c["source_manifest"]))
        old = json.loads(read(Path(c["old_freeze"]["path"]), c["old_freeze"]))
        plan = json.loads(read(Path(c["plan_source"]["path"]), c["plan_source"]))
        files = mapping["files"]
        need(mapping["old_freeze"] == c["old_freeze"] and len(files) == c["expected_files"] == 47
             and mapping["metadata_generated"] == c["generated_later"]
             and mapping["expected_final_files"] == 49, "exact_reuse_map")
        counts = dict(unchanged_old_usps_evaluator=0, new_strict_candidate_admission=0)
        for rel, p in files.items():
            need(not Path(rel).is_absolute() and ".." not in Path(rel).parts, "safe_relative_name")
            counts[p["origin"]] += 1
            identity = {k: p[k] for k in ("bytes", "sha256")}
            origin = old["files"] if p["origin"] == "unchanged_old_usps_evaluator" else manifest["files"]
            need(origin[rel] == identity, "original_or_reviewed_member_pin")
        need(counts == dict(unchanged_old_usps_evaluator=44, new_strict_candidate_admission=3),
             "44_plus_3_exact_mapping")
        root.mkdir()
        made = True
        frozen = Path(c["locations"]["frozen_root"])
        need(frozen == root / "frozen_v1" and Path(c["assembly_output"]) == root / "assembly_v1"
             and Path(c["source_plan"]) == root / "SOURCE_PLAN.json", "fixed_owned_layout")
        for rel, p in sorted(files.items()):
            check()
            data = read(Path(p["path"]), p)
            expected["frozen_v1/" + rel] = write(frozen / rel, data)
        planned = dict(schema="hepta.usps.frozen-evaluation.source-plan.v1",
                       files={n: {k: p[k] for k in ("bytes", "sha256")} for n, p in files.items()},
                       locations=c["locations"], plan=plan, limits=plan["limits"])
        expected["SOURCE_PLAN.json"] = write(root / "SOURCE_PLAN.json", encoded(planned))
        for p in files.values():
            read(Path(p["path"]), p)
        for name in ("reuse_map", "source_manifest", "old_freeze", "plan_source"):
            read(Path(c[name]["path"]), c[name])
        read(a.contract, cp)
        inventory(expected)
        check()
        record.update(passed=True, copied_files=47, unchanged=44, replacements=3,
                      copied_bytes=sum(x["bytes"] for n, x in expected.items() if n.startswith("frozen_v1/")),
                      generated_source_plan=expected["SOURCE_PLAN.json"], source_publication=c["source_publication"],
                      next_phase="metadata_only_prepare_identity_not_executed", limits=c["limits"])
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
