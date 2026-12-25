"""Create-only byte staging of approved sources and retained evidence; no candidate imports."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
import traceback

REMOTE = "/home/qian-qi/.cache/ndu-ordered-f64-qualification-282018167c22-v1"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def ident(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ordinary(path):
    path = Path(path)
    need(all(not p.is_symlink() for p in (path, *path.parents)), "No linked input/output path")
    return path


def read(path):
    path = ordinary(path)
    need(path.is_file(), "Only existing regular input")
    return path.read_bytes()


def serial(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def safe(name):
    path = PurePosixPath(name)
    need(str(path) == name and not path.is_absolute() and ".." not in path.parts
         and name not in ("", "."), "Safe complete relative file path")
    return name


def write_new(path, raw):
    path = ordinary(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    need(read(path) == raw, "Actual complete destination byte equality")
    return ident(raw)


def actual_host(locations, science):
    observed = {}
    for group in ("tools", "headers"):
        observed[group] = {name: ident(read(path)) for name, path in locations[group].items()}
        need(observed[group] == science["host"][group], "Actual host still matches source-only probe")
    need(Path(sys.executable).resolve() == Path(locations["tools"]["python"]).resolve()
         and list(sys.version_info[:3]) == science["host"]["python_version"],
         "Same actual interpreter identity/version")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True)
    parser.add_argument("--index-sha256", required=True)
    parser.add_argument("--self-sha256", required=True)
    args = parser.parse_args()
    need(sys.dont_write_bytecode and sys.flags.optimize == 0 and sys.flags.isolated == 1,
         "Fixed isolated nonoptimized byte-only Python")
    need(ident(read(Path(__file__).resolve()))["sha256"] == args.self_sha256, "Actual staging source identity")
    need(ident(read(Path(sys.executable).resolve()))["sha256"] == PYTHON_SHA, "Actual fixed host interpreter")
    index_path = ordinary(Path(args.index).absolute())
    index_raw = read(index_path)
    need(ident(index_raw)["sha256"] == args.index_sha256, "Exact reviewed transfer index")
    index = json.loads(index_raw)
    need(index["schema"] == "hepta.ordered-f64-actor.byte-staging.v1"
         and index["target_root"] == REMOTE + "/fixed"
         and index["receipt_root"] == REMOTE + "/staging_v1"
         and index["publication_required_before_science"] is True,
         "Fixed task-owned roots; staging is not science authorization")
    target, receipts = ordinary(index["target_root"]), ordinary(index["receipt_root"])
    need(not target.exists() and not receipts.exists(), "Never overwrite or resume a partial staging")
    need(not index_path.is_relative_to(target) and not index_path.is_relative_to(receipts), "Immutable input outside outputs")
    payload, part_identities = {}, {}
    for name, expected in sorted(index["parts"].items()):
        safe(name)
        raw = read(index_path.parent / name)
        need(len(raw) <= 1 << 20 and ident(raw) == expected, "Bounded exact transfer part")
        part_identities[name] = ident(raw)
        for item in json.loads(raw):
            need(set(item) == {"path", "identity", "data_base64"}, "Exact transfer entry fields")
            key = safe(item["path"])
            need(key not in payload and key in index["files"], "Unique predeclared transfer member")
            data = base64.b64decode(item["data_base64"], validate=True)
            need(len(data) <= 1 << 20 and ident(data) == item["identity"] == index["files"][key],
                 "Exact original bytes before creating any target")
            payload[key] = data
    need(len(payload) == 106 and set(payload) == set(index["files"])
         and sum(len(v) for v in payload.values()) < 4 << 20, "Complete bounded 106-file payload")
    science = json.loads(payload["science/SOURCE_FREEZE.json"])
    outer = json.loads(payload["execution/SOURCE_FREEZE.json"])
    locations = json.loads(payload["control/LOCATIONS.json"])
    need(ident(payload["science/SOURCE_FREEZE.json"]) == index["science_freeze"]
         and ident(payload["execution/SOURCE_FREEZE.json"]) == index["execution_freeze"]
         and outer["science_freeze"] == index["science_freeze"], "Two freeze bindings")
    for folder, expected in (("science", science["sources"]), ("execution", outer["files"]),
            ("kernel", science["kernel_sources"]), ("compiler", science["compiler_sources"])):
        found = {k[len(folder) + 1:]: ident(v) for k, v in payload.items()
                 if k.startswith(folder + "/") and not k.endswith("/SOURCE_FREEZE.json")}
        need(found == expected, "Exact approved source inventory before write")
    need(ident(payload["ownership/ownership.py"]) == outer["owner"], "Original unchanged Owner")
    host_before = actual_host(locations, science)
    receipts.mkdir(mode=0o700, exist_ok=False)
    record = dict(schema="hepta.ordered-f64-actor.actual-byte-staging.v1", passed=False, exit_code=1,
        candidate_imports=0, compiler_invocations=0, native_calls=0, automatic_retry=False,
        index=ident(index_raw), staging_source=ident(read(Path(__file__).resolve())),
        parts=part_identities, host_before=host_before, copied={}, started_unix_ns=time.time_ns(),
        scientific_execution_authorized=False, publication_receipt_not_yet_installed=True)
    write_new(receipts / "START.json", serial(record))
    try:
        target.mkdir(mode=0o700, exist_ok=False)
        for name, raw in sorted(payload.items()):
            record["copied"][name] = write_new(target / name, raw)
        observed = {}
        for path in sorted(target.rglob("*")):
            need(not path.is_symlink() and (path.is_dir() or path.is_file()), "Only copied regular members")
            if path.is_file():
                observed[path.relative_to(target).as_posix()] = ident(read(path))
        need(observed == index["files"], "Actual complete destination closure")
        need(ident(read(index_path)) == ident(index_raw), "Original transfer index unchanged")
        for name, expected in part_identities.items():
            need(ident(read(index_path.parent / name)) == expected, "Original transfer part unchanged")
        record["host_after"] = actual_host(locations, science)
        need(record["host_after"] == host_before, "Host tool/header bytes unchanged")
        record.update(passed=True, exit_code=0, destination=observed)
    except BaseException:
        record["first_failure"] = traceback.format_exc()
    record["ended_unix_ns"] = time.time_ns()
    write_new(receipts / "RESULT.json", serial(record))
    members = {p.name: ident(read(p)) for p in sorted(receipts.iterdir()) if p.is_file()}
    write_new(receipts / "MANIFEST.json", serial(dict(files=members, output_complete=True, science_executed=False)))
    print(json.dumps(dict(passed=record["passed"], exit_code=record["exit_code"],
        copied=len(record["copied"]), native_calls=0, receipts=str(receipts))), flush=True)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())

