"""Read-only verification and exact extraction of the collected Uniformization V3 originals."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zipfile

ROOT = Path(sys.argv[1])
OUTPUT = ROOT / "readback_v1"
EXTRACTED = ROOT / "originals"
assert not OUTPUT.exists() and not EXTRACTED.exists()
OUTPUT.mkdir()
EXTRACTED.mkdir()
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
started = time.monotonic()
checks, originals, collection = [], [], []
primary = None
secondary = []

def timeout(signum, frame):
    raise TimeoutError("READ_ONLY_ARCHIVE_DEADLINE")
signal.signal(signal.SIGALRM, timeout)
signal.alarm(60)

def check(value, name, detail=None):
    checks.append({"name": name, "passed": bool(value), "detail": detail})
    if not value:
        raise ValueError(name)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_regular(path, maximum=33554432):
    mode = path.lstat().st_mode
    check(stat.S_ISREG(mode), "regular", str(path.relative_to(ROOT)))
    check(path.stat().st_size <= maximum, "bounded", str(path.relative_to(ROOT)))
    return path.read_bytes()

def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    os.chmod(path, 0o600)
    check(path.read_bytes() == raw, "copy_exact", str(path.relative_to(ROOT)))

try:
    expected = json.loads((ROOT / "control/EXPECTED_COLLECTION_V3.json").read_bytes())["files"]
    check({p.name for p in (ROOT / "collection").iterdir()} == {r["name"] for r in expected},
          "exact_five_collected_paths")
    for row in expected:
        raw = read_regular(ROOT / "collection" / row["name"])
        check(pin(raw) == {k: row[k] for k in ("bytes", "sha256")},
              "formal_collection_identity", row["name"])
        collection.append({"path": row["name"], **pin(raw)})
    delivery_raw = (ROOT / "collection/UNIFORMIZATION41_DELIVERY.json").read_bytes()
    delivery = json.loads(delivery_raw)
    check(delivery["schema"] == "hepta.uniformization41.delivery.v1", "delivery_schema")
    check(delivery["complete_tree_quiescent"] is True, "delivery_echild")
    check(delivery["scientific_passed"] is True, "delivery_saved_scientific_pass")
    check(delivery["passed_before_final_exit"] is True, "delivery_saved_pass")
    check(delivery["incomplete_archives"] == [], "no_incomplete_archives")
    check([r["name"] for r in delivery["archives"]] ==
          ["UNIFORMIZATION41_EVIDENCE_00.zip", "UNIFORMIZATION41_EVIDENCE_01.zip"],
          "two_declared_archives")
    seen = set()
    for archive_row in delivery["archives"]:
        data = (ROOT / "collection" / archive_row["name"]).read_bytes()
        check(pin(data) == {k: archive_row[k] for k in ("bytes", "sha256")},
              "delivery_archive_identity", archive_row["name"])
        z = None
        error = None
        try:
            z = zipfile.ZipFile(io.BytesIO(data), "r")
            infos = z.infolist()
            wanted = {r["path"]: r for r in archive_row["members"]}
            check(len(wanted) == len(archive_row["members"]), "declared_unique_members")
            check(len(infos) == len(wanted) and {i.filename for i in infos} == set(wanted),
                  "exact_archive_member_set", archive_row["name"])
            for info in infos:
                name = info.filename
                check(name not in seen and name.isascii() and len(name) <= 240 and
                      not name.startswith("/") and all(x not in ("", ".", "..") for x in name.split("/")),
                      "safe_unique_member_path", name)
                seen.add(name)
                check(not info.is_dir() and stat.S_ISREG(info.external_attr >> 16) and
                      info.compress_type == zipfile.ZIP_STORED and not (info.flag_bits & 1),
                      "stored_regular_unencrypted_member", name)
                check(info.file_size <= 2097152, "member_two_mib", name)
                raw = z.read(info)
                expected_pin = {k: wanted[name][k] for k in ("bytes", "sha256")}
                check(pin(raw) == expected_pin and len(raw) == info.file_size,
                      "crc_and_member_sha256", name)
                put(EXTRACTED / name, raw)
                originals.append({"path": name, **pin(raw), "archive": archive_row["name"],
                                  "crc32": info.CRC})
            check(sum(r["bytes"] for r in archive_row["members"]) == archive_row["member_bytes"],
                  "archive_member_total")
        except BaseException as exc:
            error = exc
            raise
        finally:
            if z is not None:
                try:
                    z.close()
                except BaseException as exc:
                    if error is None:
                        raise
                    secondary.append({"stage": "zip.close", "type": type(exc).__name__})
    total = sum(r["bytes"] for r in originals)
    check(len(originals) == delivery["original_files"] and total == delivery["original_bytes"],
          "delivery_original_count_and_bytes")
    check(len(originals) == 153, "actual_153_originals")
    check(delivery["archive_bytes"] == sum(r["bytes"] for r in delivery["archives"]),
          "archive_total")
    check(delivery["delivery_bytes"] == len(delivery_raw), "delivery_self_size")
    check(sum(r["bytes"] for r in collection) <= 62914560, "actual_collect_cap")
    check(all(r["bytes"] <= 33554432 for r in delivery["archives"]), "per_archive_cap")
    source = next(r for r in originals if r["path"] == "PUBLIC_SOURCE.py")
    check(source["bytes"] == 196328 and source["sha256"] ==
          "9998a9ffa88348120979be00f7ee5ee2d0dcc0be8fab62824ea529c407e9a1b0",
          "exact_executed_public_source")
    for row in collection:
        check(pin((ROOT / "collection" / row["path"]).read_bytes()) ==
              {k: row[k] for k in ("bytes", "sha256")}, "collection_after_unchanged", row["path"])
except BaseException as exc:
    primary = {"type": type(exc).__name__, "message": str(exc)}
finally:
    signal.alarm(0)
report = {"schema": "hepta.uniformization41.collected-archive-readback.v1",
          "passed": primary is None, "primary": primary, "secondary": secondary,
          "checks": checks, "originals": originals, "collected_files": collection,
          "candidate_calls": 0, "reference_calls": 0, "model_imports": 0,
          "archive_crc_checked_during_member_reads": True,
          "elapsed_seconds": time.monotonic() - started}
raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
put(OUTPUT / "ARCHIVE_READBACK_V1.json", raw)
print(json.dumps({"passed": primary is None, "checks": len(checks), "originals": len(originals),
                  "bytes": sum(r["bytes"] for r in originals), "report": pin(raw),
                  "primary": primary, "output": str(OUTPUT)}, sort_keys=True))
sys.exit(0 if primary is None else 1)
