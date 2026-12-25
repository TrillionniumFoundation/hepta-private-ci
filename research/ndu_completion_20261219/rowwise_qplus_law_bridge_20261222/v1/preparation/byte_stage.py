"""Create one ordinary source tree from a fully pinned small byte capsule; no candidate imports."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-v1")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def read(path, sha):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and path.resolve(strict=True) == path
         and st.st_size <= 1048576, "ordinary_bounded_transport_file")
    raw = path.read_bytes()
    need(len(raw) == st.st_size and hashlib.sha256(raw).hexdigest() == sha, "transport_identity")
    after = path.lstat()
    need(all(getattr(st, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")), "transport_stable")
    return raw


def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()


def main():
    began = time.monotonic()
    parser = argparse.ArgumentParser()
    for name in ("capsule", "plan"):
        parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--" + name + "-sha256", required=True)
    a = parser.parse_args()
    result, output = dict(passed=False, scientific_imports=0, arrays_decoded=0, errors=[]), None
    try:
        plan_raw, capsule_raw = read(a.plan, a.plan_sha256), read(a.capsule, a.capsule_sha256)
        plan, capsule = json.loads(plan_raw), json.loads(capsule_raw)
        need(plan["schema"] == "hepta.rowwise-qplus-bridge.source-plan.v1"
             and plan["locations"]["frozen_root"] == str(ROOT / "frozen_v1")
             and capsule["schema"] == "hepta.rowwise-qplus-bridge.byte-capsule.v1"
             and set(plan["files"]) == set(capsule["files"]), "fixed_transport_contract")
        data = {}
        for name, encoded in capsule["files"].items():
            relative = PurePosixPath(name)
            need(name == str(relative) and not relative.is_absolute() and ".." not in relative.parts,
                 "relative_ordinary_source_member")
            raw = base64.b64decode(encoded, validate=True)
            need(dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == plan["files"][name], "member_identity")
            if name.endswith(".py"):
                ast.parse(raw, filename=name)
            data[name] = raw
        need(sum(map(len, data.values())) <= 1048576 and not ROOT.exists() and not ROOT.is_symlink()
             and ROOT.parent.resolve(strict=True) == ROOT.parent, "new_owned_root")
        free = os.statvfs(ROOT.parent)
        need(free.f_bavail * free.f_frsize >= 16777216 and time.monotonic() - began < 60, "stage_resource_gate")
        ROOT.mkdir()
        output = ROOT / "byte_stage_v1"
        output.mkdir()
        save(ROOT / "OWNERSHIP.json", encode(dict(purpose="rowwise-qplus-law-bridge-v1", source_plan_sha256=a.plan_sha256)))
        frozen = ROOT / "frozen_v1"
        frozen.mkdir()
        for name, raw in sorted(data.items()):
            target = frozen / name
            target.parent.mkdir(parents=True, exist_ok=True)
            save(target, raw)
        actual = {}
        for target in sorted(frozen.rglob("*")):
            need(not target.is_symlink(), "ordinary_written_source")
            if target.is_file():
                raw = target.read_bytes()
                actual[str(target.relative_to(frozen))] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        need(actual == plan["files"] and read(a.plan, a.plan_sha256) == plan_raw
             and read(a.capsule, a.capsule_sha256) == capsule_raw and time.monotonic() - began < 60,
             "all_written_bytes_and_transport_unchanged")
        result.update(passed=True, frozen_root=str(frozen), files=actual, source_members=len(actual))
    except BaseException:
        result["errors"].append(traceback.format_exc())
    finally:
        result["elapsed_before_seal_seconds"] = time.monotonic() - began
        if output is not None:
            save(output / "RESULT.json", encode(result))
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
