"""Create-only, finite byte staging. No project source is imported or executed."""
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

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-null-tail-v2")
PLAN = ROOT / ".transport" / "STAGE_PLAN.json"
PLAN_BYTES = 25158
PLAN_SHA256 = "b72dab2e31149dcab0f9345dc95f50bcac96f37646b9e3d91f746e2f0a139731"
START_WALL, START_CPU = time.monotonic(), time.process_time()
STATE = {"checks": 0, "read_calls": 0, "read_bytes": 0, "created": [], "stage": "admission"}


def require(ok, reason):
    STATE["checks"] += 1
    if not ok:
        raise ValueError(reason)


def check(final=False):
    cpu, wall = (12, 60) if final else (10, 55)
    if time.process_time() - START_CPU >= cpu or time.monotonic() - START_WALL >= wall:
        raise TimeoutError("fixed metadata staging time")
    if not final and (STATE["read_calls"] > 1024 or STATE["read_bytes"] > 134217728):
        raise ValueError("fixed complete metadata read budget")


def alarm(_signum, _frame):
    raise TimeoutError("fixed metadata publication deadline")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def no_duplicates(rows):
    answer = {}
    for key, value in rows:
        require(key not in answer, "duplicate JSON key")
        answer[key] = value
    return answer


def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read_pinned(pin, allow_interpreter_symlink=False):
    check()
    path = Path(pin["path"])
    require(path.is_absolute() and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 8388608,
            "bounded absolute original file")
    original_lstat = path.lstat()
    resolved = path.resolve(strict=True)
    require(allow_interpreter_symlink or resolved == path, "no noninterpreter symlink input")
    with resolved.open("rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"],
                "complete original regular-file size")
        raw = handle.read(pin["bytes"] + 1)
        after = os.fstat(handle.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(stamp(before) == stamp(after) == stamp(resolved.stat())
            and stamp(original_lstat) == stamp(path.lstat())
            and path.resolve(strict=True) == resolved, "stable original file identity")
    require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete original SHA256")
    STATE["read_calls"] += 1
    STATE["read_bytes"] += len(raw)
    check()
    return raw


def destination(row):
    path = Path(row["destination"])
    require(path.is_absolute() and path.resolve() == path and path.is_relative_to(ROOT),
            "new canonical output path under exact task")
    relative = path.relative_to(ROOT).parts
    require((len(relative) == 2 and relative[0] in ("source", "inputs"))
            or relative in (("INPUT.json",), ("science_bootstrap.py",)),
            "only fixed source/input/bootstrap destinations")
    require(all(part not in ("", ".", "..") for part in relative), "no path traversal")
    return path


def create(path, raw):
    require(not path.exists() and not path.is_symlink(), "never replace an existing target")
    path.parent.mkdir(parents=True, exist_ok=True)
    require(path.parent.resolve() == path.parent, "new parent has no symlink")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def emit(name, document):
    check(final=True)
    raw = (json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False) + "\n").encode("ascii")
    require(len(raw) <= 262144, "bounded complete metadata receipt")
    path = ROOT / name
    create(path, raw)
    require(path.read_bytes() == raw, "entire new metadata receipt readback")
    return {"name": name, "bytes": len(raw), "sha256": sha(raw)}


def run():
    require(ROOT.is_dir() and ROOT.resolve() == ROOT, "ROOT-created transport namespace")
    for name in ("actual_one", "tmp", "ROOT_BOOTSTRAP.json", "ROOT_STAGE.json", "ROOT_STAGE_FAILURE.json"):
        require(not (ROOT / name).exists() and not (ROOT / name).is_symlink(),
                "new scientific and staging outputs absent")
    raw_plan = read_pinned({"path": str(PLAN), "bytes": PLAN_BYTES, "sha256": PLAN_SHA256})
    plan = parse(raw_plan)
    require(plan["schema"] == "video-null-tail-create-only-byte-staging.v1"
            and plan["task_root"] == str(ROOT) and plan["science_dispatch"] is False,
            "fixed exact metadata contract")
    rows, external = plan["create"], plan["read_only"]
    require(len(rows) == 40 and len(external) == 21, "fixed complete file menus")
    require(len({row["destination"] for row in rows}) == len(rows), "unique destinations")
    require(sum(row["bytes"] for row in rows) == 1159069
            and sum(row["bytes"] for row in external) == 26693549, "complete byte totals")
    for row in rows:
        require(not destination(row).exists(), "all final targets absent before any write")
    STATE["stage"] = "read_only_preimages"
    originals = []
    bank_receipt = None
    for row in external:
        raw = read_pinned(row, row["allow_interpreter_symlink"])
        originals.append({key: row[key] for key in ("path", "bytes", "sha256")})
        if row["path"] == plan["bank"]["receipt"]["path"]:
            bank_receipt = parse(raw)
    require(bank_receipt is not None and bank_receipt["normal"] is True
            and bank_receipt["metadata_only"] is True
            and bank_receipt["root"] == plan["bank"]["root"]
            and bank_receipt["file_count"] == 145 and bank_receipt["total_bytes"] == 1789527,
            "complete original bank identity; no decode")
    bank_root = Path(plan["bank"]["root"])
    bank_rows = []
    for item in bank_receipt["files"]:
        relative = Path(item["path"])
        require(not relative.is_absolute() and all(part not in ("", ".", "..") for part in relative.parts),
                "canonical original bank relative path")
        bank_rows.append({"path": str(bank_root / relative), "bytes": item["bytes"], "sha256": item["sha256"]})
    require(len(bank_rows) == 145 and len({row["path"] for row in bank_rows}) == 145
            and sum(row["bytes"] for row in bank_rows) == 1789527, "all bank entries")
    for row in bank_rows:
        read_pinned(row)
    incoming = {}
    STATE["stage"] = "verify_complete_sources"
    for row in rows:
        key = "read_only_origin" if "read_only_origin" in row else "preuploaded_input"
        require(set(row) <= {"destination", "bytes", "sha256", "git_blob", key},
                "one declared origin per new file")
        source_path = Path(row[key])
        require(source_path != destination(row), "copy origin distinct from new destination")
        if key == "preuploaded_input":
            require(source_path.parent == ROOT / ".transport"
                    and source_path.name == row["git_blob"] + ".utf8",
                    "normal complete pinned Git transport object")
        incoming[row["destination"]] = read_pinned(
            {"path": str(source_path), "bytes": row["bytes"], "sha256": row["sha256"]})
    cfg = parse(incoming[str(ROOT / "INPUT.json")])
    require(cfg["schema"] == "neural-media-full-theta-phase1-video-null-tail.v1"
            and cfg["task_root"] == str(ROOT) and len(cfg["sources"]) == 20,
            "frozen complete scientific INPUT metadata only")
    staged = {row["destination"]: row for row in rows}
    for pin in cfg["sources"].values():
        require(pin["path"] in staged
                and (pin["bytes"], pin["sha256"]) ==
                    (staged[pin["path"]]["bytes"], staged[pin["path"]]["sha256"]),
                "all 20 exact scientific sources in stage closure")
    STATE["stage"] = "create_new_files"
    for row in rows:
        check()
        path = destination(row)
        create(path, incoming[row["destination"]])
        STATE["created"].append({key: row[key] for key in ("destination", "bytes", "sha256")})
        read_pinned({"path": str(path), "bytes": row["bytes"], "sha256": row["sha256"]})
    del incoming
    STATE["stage"] = "complete_original_postimages"
    for row in rows:
        key = "read_only_origin" if "read_only_origin" in row else "preuploaded_input"
        read_pinned({"path": row[key], "bytes": row["bytes"], "sha256": row["sha256"]})
    for row in external:
        read_pinned(row, row["allow_interpreter_symlink"])
    for row in bank_rows:
        read_pinned(row)
    require(not (ROOT / "actual_one").exists(), "no scientific output entered")
    STATE["stage"] = "complete_byte_stage"
    return {"schema": "video-null-tail-ROOT-byte-stage.v1", "normal": True, "metadata_only": True,
            "plan_sha256": PLAN_SHA256, "plan_bytes": PLAN_BYTES, "root": str(ROOT),
            "created_files": STATE["created"], "file_count": 40, "total_bytes": 1159069,
            "read_only_files": originals, "bank_file_count": 145, "bank_bytes": 1789527,
            "all_complete_preimages_and_postimages_equal": True,
            "source_imports": 0, "model_calls": 0, "codec_calls": 0, "solver_calls": 0,
            "H_dispatch_calls": 0, "ref_writes": 0, "actual_one_created": False}


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 60 - (time.monotonic() - START_WALL)))
    code = 1
    try:
        result = run()
        code = 0
    except Exception as error:
        result = {"schema": "video-null-tail-ROOT-byte-stage-failure.v1", "normal": False,
                  "metadata_only": True, "exception_type": type(error).__name__,
                  "exception": str(error), "traceback": traceback.format_exc(limit=8),
                  "scientific_execution_started": False, "partial_new_files_retained": STATE["created"]}
    try:
        result["counts_before_receipt"] = {key: value for key, value in STATE.items() if key != "created"}
        result["runtime_before_receipt"] = {"CPU_seconds": time.process_time() - START_CPU,
            "wall_seconds": time.monotonic() - START_WALL,
            "peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
        receipt = emit("ROOT_STAGE.json" if code == 0 else "ROOT_STAGE_FAILURE.json", result)
        print(json.dumps({"normal": code == 0, "exit_code": code, "receipt": receipt}, sort_keys=True), flush=True)
    except Exception as error:
        print(json.dumps({"normal": False, "publication_complete": False,
                          "exception_type": type(error).__name__, "exception": str(error),
                          "created_files": STATE["created"]}, sort_keys=True), flush=True)
        code = 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
