"""Copy5 exact original readback and archives; never imports scientific code."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

BASE = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution")
A = BASE / "shared_capture_copy5_actual_rog_v1"
B = BASE / "shared_capture_copy5_bundle_v1"
O = BASE / "shared_capture_copy5_completed_readback_v1"
PINS = {
 "RUN_FREEZE.json": (83250, "9c981051f42a4d30e7c18defcb887de94e51817f7853697a0f5cbc416a5df3a1"),
 "RUN_RECEIPT.json": (52301, "b4b08747864703f9be92c9b5036ee686631af0c3c43d5c7993f23092d7f8f9b3"),
 "SUPERVISION_RECEIPT.json": (793, "91827c7976aa8201cdac60386b492b7dd4d3aad186bfaca37d3dcf62988f1fce"),
 "RETENTION_MANIFEST.json": (120421, "fdf27c99f9bc76f751cf3d057a67e6c7bb047d4dee34ba83f70d56d23f6eddcf"),
 "INCLUSIVE_CAPACITY.json": (142900, "9e4ab87d4c966cac441797b071233935e26479ee428610b3e31420043456cd24"),
 "results/QUALIFICATION.json": (9653, "06cd53be04e954b56f11ac12156eed1f4c1ffb448cc9346df3338a0c4c41faf2")}
BEGAN = time.monotonic()
EXPIRED = False
CHECKS = 0


def alarm(signum, frame):
    global EXPIRED
    EXPIRED = True
    raise TimeoutError("READ_ONLY_DEADLINE")


def check(value, label):
    global CHECKS
    CHECKS += 1
    if EXPIRED or time.monotonic() - BEGAN > 90:
        raise TimeoutError("READ_ONLY_DEADLINE")
    if value is not True:
        raise ValueError(label)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def identity(path, maximum=268435456):
    before = path.lstat()
    check(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum,
          "REGULAR_BOUNDED_ORIGINAL")
    count, digest = 0, hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block); count += len(block)
            check(True, "HASH_DEADLINE")
    after = path.lstat()
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    check(count == before.st_size and all(getattr(before, k) == getattr(after, k) for k in keys),
          "ORIGINAL_UNCHANGED_DURING_READ")
    return {"bytes": count, "sha256": digest.hexdigest()}


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=pairs,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))


def write(name, value):
    data = encoded(value)
    check(len(data) <= 4 * 1024**2, "METADATA_FILE_CAP")
    with (O / name).open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    check(identity(O / name) == pin(data), "METADATA_WRITE_EXACT")
    return pin(data)


def inventory(root):
    result = {}
    for current, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            check(not (Path(current) / name).is_symlink(), "NO_SYMLINK_DIRECTORY")
        for name in files:
            path = Path(current) / name; rel = path.relative_to(root).as_posix()
            check(rel not in result and len(result) < 8192, "BOUNDED_UNIQUE_NAMES")
            result[rel] = identity(path)
    return dict(sorted(result.items()))


def archive(name, rows):
    target = O / name
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for row in rows:
            check(identity(A / row["relative_path"]) == {k: row[k] for k in ("bytes", "sha256")},
                  "ARCHIVE_ORIGINAL_PIN")
            z.write(A / row["relative_path"], arcname=row["relative_path"])
    check(target.stat().st_size <= 16777216, "ARCHIVE_CAP")
    with zipfile.ZipFile(target) as z:
        check(z.namelist() == [r["relative_path"] for r in rows], "ARCHIVE_NAMES")
        for row in rows:
            check(pin(z.read(row["relative_path"])) == {k: row[k] for k in ("bytes", "sha256")},
                  "ARCHIVE_CRC_SHA_BYTES")
    return identity(target)


def run():
    for root in (BASE, A, B):
        for parent in (root, *root.parents):
            check(parent.is_dir() and not parent.is_symlink(), "DIRECTORY_CHAIN")
    check(not os.path.lexists(O), "FRESH_OUTPUT")
    for name, (size, sha) in PINS.items():
        check(identity(A / name) == {"bytes": size, "sha256": sha}, "PINNED_CONTROL:" + name)
    controls = {name: read_json(A / name) for name in PINS}
    run = controls["RUN_FREEZE.json"]; rec = controls["RUN_RECEIPT.json"]
    sup = controls["SUPERVISION_RECEIPT.json"]; retained = controls["RETENTION_MANIFEST.json"]
    cap = controls["INCLUSIVE_CAPACITY.json"]; q = controls["results/QUALIFICATION.json"]
    check(sup["passed"] is True and sup["complete_tree_quiescent"] is True
          and sup["scientific_exit_code"] == 0, "ORIGINAL_ECHILD")
    check(rec["scientific_passed"] is True and rec["scientific_exit_code"] == 0
          and rec["supervisor_exit_code"] == 0 and not rec["errors"], "ORIGINAL_TRANSPORT")
    check(q["passed"] is True and q["execution_complete"] is True and all(q["gates"].values()), "ORIGINAL_Q")
    O.mkdir(mode=0o700)
    before = {"actual": inventory(A), "bundle": inventory(B)}
    fixed = {r["relative_path"]: {k: r[k] for k in ("bytes", "sha256")} for r in run["bundle_files"]}
    check(len(fixed) == 206 and before["bundle"] == fixed, "BUNDLE_206")
    for name, value in fixed.items():
        check(before["actual"][name] == value, "ACTUAL_206")
    source_rows = retained["source_rows"]; public = retained["public_copies"]
    check(len(source_rows) == 305 and len(public) == 257 and len(set(public)) == 257, "RETAINED_COUNTS")
    allowed = run["public_paths"]
    check(len(allowed["exact"]) == 307 and allowed["fullmatch_rules"] == []
          and set(public) <= set(allowed["exact"]), "EXACT_PUBLIC_BOUNDARY")
    check(set(public) == {r["relative_path"] for r in source_rows if r["classification"] == "public"},
          "PUBLIC_CLASSIFICATION")
    for row in source_rows:
        name = row["relative_path"]; expected = {k: row[k] for k in ("bytes", "sha256")}
        check(before["actual"][name] == expected, "RETAINED_PIN")
        if name in public:
            check(before["actual"]["public_review/" + name] == expected, "PUBLIC_COPY_PIN")
    additions = {"RETENTION_MANIFEST.json", "RUN_RECEIPT.json", "INCLUSIVE_CAPACITY.json"}
    check(set(before["actual"]) == {r["relative_path"] for r in source_rows}
          | {"public_review/" + n for n in public} | additions, "FULL_ACTUAL_SET")
    count_rows = [{"root": root, "relative_path": name, "bytes": value["bytes"]}
                  for root in ("actual", "bundle") for name, value in before[root].items()
                  if not (root == "actual" and name == "INCLUSIVE_CAPACITY.json")]
    check(count_rows == cap["files_excluding_this_record"], "ORIGINAL_CAPACITY_ROWS")
    file_count = sum(len(v) for v in before.values())
    byte_count = sum(v["bytes"] for group in before.values() for v in group.values())
    check(file_count == cap["files_including_this_record"] and byte_count == cap["bytes_including_this_record"]
          and cap["passed"] is True, "FULL_CAPACITY")
    pubrows = [{"relative_path": n, **before["actual"][n]} for n in sorted(set(public) | additions)]
    private = [r for r in source_rows if r["classification"] == "private"]
    novel = [r for r in private if r["relative_path"].startswith("results/")
             and not r["relative_path"].startswith("results/fresh_inputs/")]
    check({r["relative_path"] for r in novel} == {"results/normal_owner/owner.sqlite3",
          "results/failed_owner/owner.sqlite3"}, "NOVEL_PRIVATE_SCOPE")
    archives = {"PUBLIC_ORIGINALS_V1.zip": archive("PUBLIC_ORIGINALS_V1.zip", pubrows),
                "PRIVATE_NEW_OUTPUTS_V1.zip": archive("PRIVATE_NEW_OUTPUTS_V1.zip", novel)}
    after = {"actual": inventory(A), "bundle": inventory(B)}
    check(before == after, "ALL_771_ORIGINALS_UNCHANGED")
    identities = write("ORIGINAL_IDENTITIES_V1.json", {"before": before, "after": after,
                        "originals_unchanged": True, "scientific_reexecuted": False})
    public_manifest = write("PUBLIC_ORIGINALS_MANIFEST_V1.json", {"source_actual": str(A),
        "frozen_allowlist_count": 307, "original_public_copies": 257, "extra_metadata": sorted(additions),
        "files": pubrows, "archive": archives["PUBLIC_ORIGINALS_V1.zip"]})
    private_manifest = write("PRIVATE_NEW_OUTPUTS_MANIFEST_V1.json", {"all_private_originals": private,
        "novel_private_results": novel, "archive": archives["PRIVATE_NEW_OUTPUTS_V1.zip"],
        "frozen_inputs_and_fresh_assets_retained_exact_on_rog": True, "sqlite_deserialized": False})
    native = read_json(A / "results/normal_owner/native/00/RECEIPT.json")
    valid = read_json(A / "results/normal_owner/native/00/VALIDATION.json")
    root = [r.split("\t") for r in (A / "results/normal_owner/native/00/OUTPUT.tsv").read_text().splitlines()
            if r.startswith("ROOT\t")]
    check(len(root) == 1 and int(root[0][-1]) == valid["native_completed_work"] == 55810, "ORIGINAL_NATIVE_WORK")
    check(native["native_completed_work"] is None, "ORIGINAL_NATIVE_NULL_UNCHANGED")
    check(q["actual_total_native_calls"] == 1 and q["actual_total_neural_calls"] == 8
          and q["actual_total_refusals"] == 24 and q["actual_retained_prefixes"] == 11, "ACTUAL_COUNTS")
    check(q["actual_normal_physical"] == {"dense_macs": 2193408, "events": 448, "neural_calls": 8},
          "ACTUAL_PHYSICAL")
    check(len(set(q["phase_pids"].values())) == 3
          and all(r["returncode"] == 0 for r in q["phase_receipts"]), "THREE_FRESH_CHILDREN")
    summary = {"schema": "hepta.copy5-completed-readback.v1", "passed": True,
        "read_only": True, "scientific_reexecuted": False, "raw_inputs_decoded": False,
        "model_imported": False, "sqlite_opened": False, "original_job": "1a2cc1e011c-13a23-479a",
        "original_whole_tree_quiescent": True, "original_files": file_count, "original_bytes": byte_count,
        "original_outer_stdout_bytes": 497, "original_outer_stderr_bytes": 0,
        "original_bytes_with_host_streams": byte_count + 497, "public_originals": len(pubrows),
        "novel_private_outputs": len(novel), "archives": archives, "identities": identities,
        "public_manifest": public_manifest, "private_manifest": private_manifest,
        "actual_native_calls": 1, "original_spawn_receipt_work": None, "validated_native_work": 55810,
        "actual_neural_calls": 8, "actual_dense_macs": 2193408, "actual_events": 448,
        "actual_refusals": 24, "actual_retained_prefixes": 11, "phase_pids": q["phase_pids"],
        "normal_owner_operations": q["actual_normal_owner_operations"],
        "charged_owner_operations": q["actual_charged_owner_operations"],
        "natural_calibration_proved": False, "performance_advantage_claimed": False,
        "root_independent_review_pending": True, "checks": CHECKS, "elapsed_seconds": time.monotonic() - BEGAN}
    summary_pin = write("READBACK_SUMMARY_V1.json", summary)
    extra = sum(p.stat().st_size for p in O.iterdir() if p.is_file())
    check(extra <= 16777216 and byte_count + extra + 497 <= 1073741824, "TOTAL_EXTERNAL_AND_ORIGINAL_CAP")
    print(json.dumps({"passed": True, "summary": summary_pin, "readback_directory": str(O),
                      "original_files": file_count, "original_bytes": byte_count,
                      "extra_readback_bytes": extra, "checks": CHECKS}, sort_keys=True), flush=True)
    check(True, "FINAL_FLUSH_DEADLINE")


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16777216, 16777216))
    available = sorted(os.sched_getaffinity(0)); check(bool(available), "CPU_AVAILABLE")
    os.sched_setaffinity(0, {available[0]})
    signal.signal(signal.SIGALRM, alarm); signal.setitimer(signal.ITIMER_REAL, 90)
    primary = None
    try:
        run()
    except BaseException as error:
        primary = (error, error.__traceback__)
        try:
            if O.is_dir() and not (O / "READBACK_FAILED_V1.json").exists():
                data = encoded({"passed": False, "originals_modified": False, "scientific_reexecuted": False,
                    "type": type(error).__name__, "message": str(error)[:2048],
                    "traceback": traceback.format_exc(limit=16)[-16384:], "checks": CHECKS})
                with (O / "READBACK_FAILED_V1.json").open("xb") as handle:
                    handle.write(data); handle.flush(); os.fsync(handle.fileno())
        except BaseException:
            pass
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    if primary is not None:
        raise primary[0].with_traceback(primary[1])


if __name__ == "__main__":
    main()
