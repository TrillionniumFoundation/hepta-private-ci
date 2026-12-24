"""SOURCE ONLY entry: root dispatches one bounded official dependency materialization."""
import time
START = time.monotonic()
import base64
import csv
from email.parser import BytesParser
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import stat
import sys
import traceback
import urllib.request
import zipfile

ROOT = Path("/home/qian-qi/.cache/ndu-hia-z3-fixed-wheel-materialization-282018167c22-v1")
OUT = ROOT / "run_v1"
DEADLINE, FINAL = START + 180.0, START + 200.0
PYTHON = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def local_pin(path, cap=32 * 1024 * 1024):
    need(time.monotonic() < FINAL, "bootstrap_deadline")
    need(path.is_absolute() and path.resolve(strict=True) == path, "bootstrap_canonical")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
         "bootstrap_regular_bound")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    digest, size = hashlib.sha256(), 0
    def ident(s):
        return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid,
                s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    try:
        need(ident(os.fstat(fd)) == ident(before), "bootstrap_open_identity")
        while True:
            need(time.monotonic() < FINAL, "bootstrap_read_deadline")
            data = os.read(fd, 1024 * 1024)
            if not data:
                break
            size += len(data)
            need(size <= cap, "bootstrap_read_bound")
            digest.update(data)
        need(ident(os.fstat(fd)) == ident(before), "bootstrap_fd_unchanged")
    finally:
        os.close(fd)
    need(ident(path.lstat()) == ident(before) and size == before.st_size, "bootstrap_path_unchanged")
    return {"bytes": size, "sha256": digest.hexdigest()}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def json_raw(path, cap=1024 * 1024):
    with open(path, "rb") as stream:
        data = stream.read(cap + 1)
    need(len(data) <= cap, "json_bound")
    return json.loads(data, object_pairs_hook=unique_object)


def final_json(path, value):
    need(time.monotonic() < FINAL, "final_write_deadline")
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(data) <= 1024 * 1024, "final_json_cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    result = {"schema": "ndu.hia.fixed_z3_materialization.result.v1", "passed": False,
              "first_error": None, "secondary_errors": [], "http": [],
              "wheel_code_executed": False, "imports_z3": False,
              "system_installation_changed": False, "runtime_probe_executed": False}
    owned, bindings = False, None
    try:
        need(ROOT.resolve(strict=True) == ROOT and Path(__file__).resolve() ==
             ROOT / "source_v1/materialize.py", "owned_source_root")
        OUT.mkdir(mode=0o700, exist_ok=False)
        owned = True
        need(OUT.resolve(strict=True) == OUT and OUT.stat().st_uid == os.getuid(), "fresh_owned_output")
        need(len(sys.argv) == 2 and re.fullmatch(r"[a-f0-9]{64}", sys.argv[1]), "freeze_argument")
        freeze_path = ROOT / "SOURCE_FREEZE.json"
        freeze_pin = local_pin(freeze_path, 1024 * 1024)
        need(freeze_pin["sha256"] == sys.argv[1], "freeze_sha")
        bindings = json_raw(freeze_path)
        need(bindings["schema"] == "ndu.hia.fixed_z3_materialization.freeze.v1", "freeze_schema")
        need(set(bindings["files"]) == {"source_v1/byte_io.py", "source_v1/wheel_bytes.py",
             "source_v1/materialize.py", "WHEEL_SPEC.json", "EXPECTED_MEMBERS.json", "PROVENANCE.json"},
             "exact_six_sources")
        need({p.name for p in (ROOT / "source_v1").iterdir()} ==
             {"byte_io.py", "wheel_bytes.py", "materialize.py"}, "source_directory_exact")
        before = {name: local_pin(ROOT / name) for name in bindings["files"]}
        need(before == bindings["files"], "all_source_inputs")
        need(Path(sys.executable).resolve() == Path("/usr/bin/python3.14") and
             tuple(sys.version_info[:3]) == (3, 14, 4), "runtime_interpreter")
        need(local_pin(Path("/usr/bin/python3.14")) == PYTHON == bindings["python"], "python_identity")
        result.update({"source_before": before, "freeze": freeze_pin, "python_before": PYTHON})
        need(shutil.disk_usage(ROOT).free >= 512 * 1024 * 1024, "initial_free_space")
        sys.path.insert(0, str(ROOT / "source_v1"))
        from byte_io import fetch_once, file_pin, guard, read_pinned, write_json
        from wheel_bytes import extract_exact
        spec = json_raw(ROOT / "WHEEL_SPEC.json")
        members = json_raw(ROOT / "EXPECTED_MEMBERS.json")
        need(spec["output_root"] == str(OUT) and spec["runtime_site"] == str(OUT / "site"),
             "fixed_output_paths")
        metadata_pin = fetch_once(spec["release_json_url"], OUT / "PYPI_RELEASE.json",
                                  spec["metadata_cap"], None, None, DEADLINE, result["http"])
        release = json_raw(OUT / "PYPI_RELEASE.json")
        need(release["info"]["name"].lower().replace("_", "-") == "z3-solver" and
             release["info"]["version"] == "4.15.4.0", "official_release_identity")
        need(isinstance(release["urls"], list) and len(release["urls"]) <= 32, "release_files_bound")
        selected = [row for row in release["urls"] if row["filename"] == spec["filename"]]
        need(len(selected) == 1, "one_exact_release_file")
        row = selected[0]
        need(row["url"] == spec["wheel_url"] and row["packagetype"] == "bdist_wheel"
             and row["python_version"] == "py3" and row["yanked"] is False, "official_url_kind")
        need(type(row["size"]) is int and row["size"] == spec["wheel_bytes"]
             and row["digests"]["sha256"] == spec["wheel_sha256"], "official_size_sha")
        result["official_metadata"] = {"raw": metadata_pin, "selected": row}
        write_json(OUT / "SOURCE_RECEIPT.json", result["official_metadata"], DEADLINE)
        archive = OUT / spec["filename"]
        wheel_pin = fetch_once(spec["wheel_url"], archive, spec["wheel_bytes"],
                               spec["wheel_bytes"], spec["wheel_sha256"], DEADLINE, result["http"])
        result["wheel"] = wheel_pin
        result["extraction"] = extract_exact(archive, OUT / "site", spec, members, DEADLINE)
        result["tree_manifest"] = write_json(OUT / "SITE_MANIFEST.json", result["extraction"], DEADLINE)
        result["runtime_selection"] = write_json(OUT / "RUNTIME_SELECTION.json",
                                                  {"extra_site_root": str(OUT / "site")}, DEADLINE)
        result["whole_wheel_verified"] = True
        need(len(result["http"]) == 2 and all(x["complete"] for x in result["http"]),
             "two_complete_official_gets")
        need(sum(x["observed_body_bytes"] for x in result["http"]) <= 30316928, "wire_total")
        result["payload_bytes_before_result"] = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
        need(result["payload_bytes_before_result"] + 1024 * 1024 <= 128 * 1024 * 1024, "output_cap")
        guard(DEADLINE)
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2048],
                                 "traceback": traceback.format_exc()[-16384:]}
    finally:
        if bindings is not None:
            try:
                after = {name: local_pin(ROOT / name) for name in bindings["files"]}
                result["source_after"] = after
                result["python_after"] = local_pin(Path("/usr/bin/python3.14"))
                need(after == bindings["files"] and result["python_after"] == PYTHON,
                     "final_source_runtime_identity")
            except BaseException as exc:
                result["passed"] = False
                error = {"type": type(exc).__name__, "message": str(exc)[:2048]}
                if result["first_error"] is None:
                    result["first_error"] = error
                else:
                    result["secondary_errors"].append(error)
        result["elapsed_before_result_seconds"] = time.monotonic() - START
        evidence_error = None
        if owned:
            try:
                final_json(OUT / "RESULT.json", result)
            except BaseException as exc:
                result["passed"] = False
                evidence_error = {"type": type(exc).__name__, "message": str(exc)[:2048]}
                if result["first_error"] is None:
                    result["first_error"] = evidence_error
                else:
                    result["secondary_errors"].append(evidence_error)
        print(json.dumps({"passed": result["passed"], "result": str(OUT / "RESULT.json") if owned else None,
                          "first_error": result["first_error"], "evidence_write_error": evidence_error}),
              flush=True)
        need(time.monotonic() < FINAL, "final_return_deadline")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
