"""One pinned Actions consumption of the original TT action-value requests."""
import time
START = time.monotonic()
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import sys
import traceback
import types

GATE = "experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/bounded_class_partition/joint_subtree_tightening/tt_action_values/native_consumer/prepared_batch_v2"
RUN = GATE + "/RUN_TT_PREPARED_NATIVE_20261218.json"
FORMAT_BASE = "c48dc9df0021443679094df8d0fbedfa1fdf134e"
CLOSURE_BLOB = "c6219433b2d33db6a416b124202047174a041090"
FORMAT_FILES = {"AGENTS.md", "justfile", "scripts/format.py",
                "scripts/just-shell.py", "codex-rs/rust-toolchain.toml"}
FINAL_CAP = 512 << 10
TOTAL = 8 << 20


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, pin=None, cap=2 << 20):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= cap, "ordinary bounded input")
    raw = path.read_bytes()
    t = path.lstat()
    fields = lambda z: (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns)
    require(fields(s) == fields(t) and len(raw) <= cap, "input changed")
    if pin is not None:
        require(identity(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "source mismatch: " + str(path))
    return raw


def save(path, value, replace=False):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= FINAL_CAP, "metadata cap")
    with path.open("wb" if replace else "xb") as f:
        f.write(raw)
    return identity(raw)


def paths():
    root = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    require(os.environ.get("GITHUB_REPOSITORY") == "TrillionniumFoundation/hepta-private-ci"
            and os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "one original attempt")
    require(platform.python_version() == "3.12.16" and sys.flags.isolated == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode, "pinned isolated Python")
    return root


def checked_run(root):
    raw = read(root / RUN)
    m = json.loads(raw)
    require(m["schema"] == "ndu-tt-prepared-native-actions-v1" and len(m["files"]) == 44
            and m["format_base"] == FORMAT_BASE, "frozen Actions contract")
    rows = m["files"]
    require(len({f["path"] for f in rows}) == 44, "source path uniqueness")
    for f in rows:
        p = Path(f["path"])
        require(not p.is_absolute() and ".." not in p.parts and p.as_posix() == f["path"], "source path")
        read(root / p, f)
    table = {f["path"]: f for f in rows}
    require(GATE + "/native_ci.py" in table, "helper itself is unpinned")
    closure_path = GATE + "/SOURCE_CLOSURE.json"
    require(table[closure_path]["git_blob"] == CLOSURE_BLOB, "frozen closure identity")
    closure = json.loads(read(root / closure_path, table[closure_path]))
    require(len(closure["files"]) == 35 and m["input_paths"] == closure["repository_paths"]
            and len(set(m["input_paths"].values())) == 35, "exact original flat mapping")
    for logical, path in m["input_paths"].items():
        require(Path(logical).name == logical and logical not in ("", ".", "..")
                and identity(read(root / path, table[path])) == closure["files"][logical],
                "original source/data mapping changed")
    require(identity(read(root / GATE / "bounded_runner.py", table[GATE + "/bounded_runner.py"]))
            == closure["runner"], "frozen supervisor changed")
    bundle_path = GATE + "/format_source_bundle.json"
    bundle = json.loads(read(root / bundle_path, table[bundle_path]))
    require(bundle["schema"] == "hepta.tt-native.format-source-bundle.v1"
            and len(bundle["files"]) == 5
            and {f["path"] for f in bundle["files"]} == FORMAT_FILES, "fixed format inputs")
    for f in bundle["files"]:
        data = f["content"].encode("utf-8")
        require(identity(data) == {k: f[k] for k in ("bytes", "sha256", "git_blob")}
                and read(root / f["path"], f) == data, "format input identity")
    return raw, m


def staged_path(out, manifest, repository_path):
    inverse = {path: name for name, path in manifest["input_paths"].items()}
    if repository_path in inverse:
        return out / "inputs" / inverse[repository_path]
    return out / "source" / repository_path


def phase_module(out, manifest):
    path = manifest["input_paths"]["frozen_phase.py"]
    pin = next(f for f in manifest["files"] if f["path"] == path)
    source = staged_path(out, manifest, path)
    raw = read(source, pin)
    m = types.ModuleType("frozen_hia_phase")
    m.__file__ = str(source)
    exec(compile(raw, m.__file__, "exec", dont_inherit=True), m.__dict__)
    return m


def recheck(root, out, m):
    require(read(root / RUN) == read(out / "source" / RUN), "RUN manifest changed")
    for f in m["files"]:
        read(root / f["path"], f)
        read(staged_path(out, m, f["path"]), f)
    bundle = json.loads(read(out / "source" / GATE / "format_source_bundle.json"))
    for f in bundle["files"]:
        read(root / f["path"], f)


def preflight(root, out):
    deadline = START + 60
    out.mkdir()
    raw, m = checked_run(root)
    source = out / "source"
    source.mkdir()
    (source / RUN).parent.mkdir(parents=True, exist_ok=True)
    (source / RUN).write_bytes(raw)
    inputs = out / "inputs"
    inputs.mkdir()
    for f in m["files"]:
        p = staged_path(out, m, f["path"])
        p.parent.mkdir(parents=True, exist_ok=True)
        data = read(root / f["path"], f)
        with p.open("xb") as dst:
            dst.write(data)
        if p.suffix == ".py":
            compile(data, str(p), "exec", dont_inherit=True)
    require(len(m["input_paths"]) == 35, "inner input count")
    format_bundle = json.loads(read(source / GATE / "format_source_bundle.json"))
    for f in format_bundle["files"]:
        if f["path"].endswith(".py"):
            compile(f["content"].encode("utf-8"), f["path"], "exec", dont_inherit=True)
    bundle = json.loads(read(inputs / "upstream_bundle.json"))
    require(len(bundle["files"]) == 56, "upstream count")
    for f in bundle["files"]:
        data = f["content"].encode()
        require(identity(data) == {k: f[k] for k in ("bytes", "sha256", "git_blob")}, "upstream pin")
        if f["path"].endswith(".py"):
            compile(data, f["path"], "exec", dont_inherit=True)
    recheck(root, out, m)
    report = {"passed": time.monotonic() <= deadline, "files": 44, "flat_original_inputs": 35,
              "upstream_files": 56, "format_inputs_in_retained_bundle": 5,
              "archive_source_layout": "flat_inputs_once_other_paths_under_source",
              "source_run_manifest": identity(raw),
              "event": {k: os.environ.get(k) for k in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")},
              "python": platform.python_version(), "elapsed_before_publication": time.monotonic() - START,
              "compile_only_no_module_execution": True}
    save(out / "preflight.json", report)
    if time.monotonic() > deadline:
        report["passed"] = False
        report["late_failure"] = "preflight publication exceeded 60 seconds"
        save(out / "preflight.json", report, replace=True)
    require(report["passed"] is True, "preflight deadline")


def action(root, out, kind):
    deadline = START + 90
    _, m = checked_run(root)
    recheck(root, out, m)
    phase = phase_module(out, m)
    reports = []
    if kind == "format":
        commands = [["just", "--version"], ["just", "fmt", "--base", FORMAT_BASE],
                    ["git", "diff", "--exit-code", "--"]]
    else:
        runner = GATE + "/bounded_runner.py"
        pin = next(f for f in m["files"] if f["path"] == runner)
        commands = [[sys.executable, "-I", "-B", str(out / "source" / runner),
                     "--sources", str(out / "inputs"), "--output", str(out / "run_01"),
                     "--runner-sha256", pin["sha256"]]]
    os.chdir(root / "codex-rs" if kind == "format" else root)
    for i, argv in enumerate(commands):
        r = phase.run_phase(argv, environment=dict(os.environ),
            logs={"stdout": out / (kind + "_" + str(i) + ".stdout"),
                  "stderr": out / (kind + "_" + str(i) + ".stderr")}, deadline=deadline, cap=256 << 10)
        reports.append(r)
        save(out / (kind + "_" + str(i) + ".json"), r)
        require(r["complete"] is True, "declared " + kind + " command failed")
    if kind == "format":
        require(read(out / "format_0.stdout").decode().strip() == "just 1.51.0", "just version")
        summary = {"actual_just_fmt_invoked": True, "format_base": FORMAT_BASE,
                   "experiments_python_owned_by_formatter": False}
    else:
        receipt = json.loads(read(out / "run_01" / "runner_receipt.json"))
        require(receipt["schema"] == "hepta.tt-actual-native.prepared.runner.v1"
                and receipt["passed"] is True and receipt["child_launches"] == 1
                and receipt["phase"]["complete"] is True and receipt["phase"]["group_absent"] is True,
                "inner gate did not close successfully")
        summary = receipt["result"]
    recheck(root, out, m)
    report = {"passed": time.monotonic() <= deadline, "phase": kind, "summary": summary,
              "commands": reports, "elapsed_before_publication": time.monotonic() - START}
    path = out / (kind + "_receipt.json")
    save(path, report)
    print(json.dumps({"phase": kind, "passed": report["passed"], "summary": summary}), flush=True)
    if time.monotonic() > deadline:
        report["passed"] = False
        report["late_failure"] = "post-publication/stdout deadline"
        save(path, report, replace=True)
    require(report["passed"] is True, "Actions phase deadline")


def forward_evidence(out, known, record, deadline):
    names = ("format_receipt.json", "run_01/runner_receipt.json",
             "run_01/results/verification.json", "run_01/child.stderr.txt",
             "run_01/results/actual_request_results.jsonl")
    cap, chunk = 2 << 20, 24 << 10
    record.update(raw_cap=cap, raw_chunk_bytes=chunk, selected_raw_bytes=0,
                  completed_raw_bytes=0, completed_files=0, files={}, status_sweep_complete=False,
                  all_requested_files_forwarded=False, read_error=False, unindexed_file=False)
    def emit(kind, value):
        require(time.monotonic() <= deadline, "inventory evidence deadline before stdout")
        print("HIA_NATIVE_EVIDENCE_" + kind + " " +
              json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
        require(time.monotonic() <= deadline, "inventory evidence deadline after stdout")
    for name in names:
        expected, remaining = known.get(name), cap - record["selected_raw_bytes"]
        try:
            observed = (out / name).lstat()
        except FileNotFoundError:
            row = {"status": "missing", "identity": expected}
            record["files"][name] = row
            record["read_error"] = record["read_error"] or expected is not None
            emit("STATUS", {"path": name, **row})
            continue
        if observed.st_size > remaining:
            row = {"status": "omitted_combined_raw_cap", "identity": expected,
                   "observed_bytes": observed.st_size, "remaining_raw_bytes": remaining}
            record["files"][name] = row
            emit("STATUS", {"path": name, **row})
            continue
        try:
            raw = read(out / name, expected, cap=remaining)
        except Exception as exc:
            row = {"status": "read_failed", "identity": expected,
                   "error_type": type(exc).__name__}
            record["files"][name] = row
            record["read_error"] = True
            emit("STATUS", {"path": name, **row})
            continue
        count = (len(raw) + chunk - 1) // chunk
        row = {"status": "forwarding", "identity": identity(raw), "inventory_bound": expected is not None,
               "chunks": count, "chunks_emitted": 0}
        record["files"][name] = row
        record["unindexed_file"] = record["unindexed_file"] or expected is None
        record["selected_raw_bytes"] += len(raw)
        envelope = {"path": name, "identity": row["identity"], "inventory_bound": row["inventory_bound"],
                    "encoding": "base64", "raw_chunk_bytes": chunk, "chunks": count}
        emit("BEGIN", envelope)
        for index in range(count):
            block = raw[index * chunk:(index + 1) * chunk]
            emit("CHUNK", {"path": name, "index": index, "data": base64.b64encode(block).decode("ascii")})
            row["chunks_emitted"] += 1
        emit("END", envelope)
        row["status"] = "complete_bytes_forwarded"
        record["completed_raw_bytes"] += len(raw)
        record["completed_files"] += 1
    record["all_requested_files_forwarded"] = record["completed_files"] == len(names)
    emit("SUMMARY", {"selected_raw_bytes": record["selected_raw_bytes"],
         "completed_raw_bytes": record["completed_raw_bytes"],
         "completed_files": record["completed_files"],
         "all_requested_files_forwarded": record["all_requested_files_forwarded"]})
    record["status_sweep_complete"] = True


def inventory(out):
    deadline = START + 60
    out.mkdir(exist_ok=True)
    files, total, scan_error = {}, 0, None
    try:
        for p in sorted(out.rglob("*")):
            require(not p.is_symlink(), "artifact symlink")
            if p.is_dir():
                continue
            name = p.relative_to(out).as_posix()
            if name == "artifact_manifest.json":
                continue
            raw = read(p, cap=TOTAL)
            total += len(raw)
            require(total <= TOTAL - FINAL_CAP, "outer artifact envelope")
            files[name] = identity(raw)
    except Exception as exc:
        scan_error = {"type": type(exc).__name__, "message": str(exc)}
    report = {"schema": "ndu-tt-prepared-native-actions-artifact-v1", "files": files,
              "payload_bytes": total, "complete_inventory": scan_error is None,
              "scan_error": scan_error,
              "downloaded_zip_independently_verified": False,
              "all_gates_passed": False, "inner_resource_cleanup_verified": None}
    try:
        inner_path = out / "run_01" / "runner_receipt.json"
        if inner_path.is_file():
            inner = json.loads(read(inner_path))
            phase = inner.get("phase", {})
            report["inner_resource_cleanup_verified"] = phase.get("group_absent") is True
        if all((out / (p + "_receipt.json")).is_file() for p in ("format", "native")):
            report["all_gates_passed"] = all(json.loads(read(out / (p + "_receipt.json"))).get("passed") is True
                                             for p in ("format", "native"))
    except Exception as exc:
        report["receipt_interpretation_error"] = {"type": type(exc).__name__, "message": str(exc)}
    report["elapsed_before_publication"] = time.monotonic() - START
    report["within_deadline"] = time.monotonic() <= deadline
    report["log_forwarding"] = {"status_sweep_complete": False, "all_requested_files_forwarded": False}
    path = out / "artifact_manifest.json"
    save(path, report)
    try:
        forward_evidence(out, files, report["log_forwarding"], deadline)
    except BaseException as exc:
        report["log_forwarding"]["status_sweep_complete"] = False
        report["log_forwarding"]["interruption"] = {"type": type(exc).__name__, "message": str(exc)}
    report["within_deadline"] = time.monotonic() <= deadline
    if not report["within_deadline"] or not report["log_forwarding"]["status_sweep_complete"] or report["log_forwarding"].get("read_error") or report["log_forwarding"].get("unindexed_file"):
        report["complete_inventory"] = False
    report["elapsed_after_final_stdout"] = time.monotonic() - START
    save(path, report, replace=True)
    if time.monotonic() > deadline:
        report["complete_inventory"] = False
        report["within_deadline"] = False
        report["late_failure"] = "inventory stdout or final publication deadline"
        save(path, report, replace=True)
    require(report["within_deadline"] is True and report["complete_inventory"] is True,
            "inventory or evidence forwarding did not complete")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=("preflight", "format", "native", "inventory"), required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    try:
        if a.phase == "inventory":
            inventory(a.out)
        else:
            root = paths()
            if a.phase == "preflight":
                preflight(root, a.out)
            else:
                action(root, a.out, a.phase)
    except BaseException as e:
        if a.out.is_dir():
            value = {"phase": a.phase, "passed": False, "type": type(e).__name__,
                     "message": str(e), "traceback": traceback.format_exc(),
                     "inner_resource_cleanup_verified": None,
                     "elapsed": time.monotonic() - START}
            try:
                save(a.out / (a.phase + "_failure.json"), value)
            except BaseException:
                pass
        print(json.dumps({"phase": a.phase, "passed": False, "error": type(e).__name__}), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
