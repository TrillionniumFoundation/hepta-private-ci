"""One frozen HIA scalar-gate to real-owner path; preserve all earlier execution costs."""
from datetime import datetime, timezone
import base64
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
ASSET = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
PREFIX = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2")
FINISH = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-finish-5a5f5233-81f0-v1")
EQUAL = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-equal-nfe-63c8b045-81f0-v1/sources")
EXPECTED = {
    "continuation.py": "0d2e5e92bbc23d0973a9a970fce629a969538e90",
    "audit.py": "9d1ebe95d464814156318555f36911e6d42709b3",
    "schema_admission.py": "64e8f1f0ab07e98bc2d5aa73eee2a6e2082357c8",
    "hia_choice.py": "dfa882ba8f593add92121edb9a032009bd38bc97",
    "run_continuation.py": "bad086d5c19253728537a1e96b3ebf53c7f4caab",
    "audit_hia.py": "47cc310b95952b258ec15490ad696c172d21d35e",
    "muni_gate.so": "44e30028f9dd1ddcf5b9aa829cd92d31379f74a6",
    "DESIGN_ZH.md": "6d44b3998ec5772e96a4ce34a5f2760e6cf7fbde",
    "READ_ONLY_ELF.json": "96f1965581a16bdfdaa6a9b82cdd2274bed3fe4d",
    "PROTOCOL.json": "0e6e58a46aa126a92ed600182849727b68b4f106",
    "owner.py": "d996e5914e52bc479d8919493af649fc98f085d6",
    "adapter.py": "ff0e8f60935725ca91ce0b90fe6e1684cdcfc599"
}


PRIOR_FENCE = {"job_id":"1a2891228ac-774e-53cd","request_digest":"a258caabd295d9d1f04e74799a738e5960a7de43298be52b05ca486c18b7a734","fence_sha256":"4ca2c22d5f210b75e46eac1960c5e4f734dfcb78a6adaba2d764618bdb4de9bd","fence_receipt_git_blob":"bfef80951711c75171ea77e88fef712287f30588","fence_evidence_commit":"1d98edfb13a03b9225cd5ba71f835ac711f9787f","state":"retired_unobserved","historical_execution_outcome":"unknown","future_original_launch_fenced":True,"current_process_quiescence_verified":False,"business_effects_reverted":False,"original_request_must_not_be_replayed":True}


def identity(data):
    return {"bytes": len(data), "git_blob": hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest(),
            "sha256": hashlib.sha256(data).hexdigest()}


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


if len(sys.argv) != 3 or not all(re.fullmatch("[0-9a-f]{40}", value) for value in sys.argv[1:]):
    raise ValueError("Full published science commit and launcher Git blob required")
COMMIT, LAUNCHER = sys.argv[1:]
script = sys.orig_argv[sys.orig_argv.index("-c") + 1]
if identity(script.encode())["git_blob"] != LAUNCHER:
    raise ValueError("Executed launcher differs from its frozen Git object")
raw = sys.stdin.buffer.read(1048577)
if len(raw) > 1048576:
    raise ValueError("Source input exceeds one MiB")
bundle = json.loads(raw)
if set(bundle) != {"source_commit", "files"} or bundle["source_commit"] != COMMIT or set(bundle["files"]) != set(EXPECTED):
    raise ValueError("Exactly the registered source set and root commit required")
sources = {}
for name, value in bundle["files"].items():
    if type(value) is not str:
        raise ValueError("Registered string source representation required: " + name)
    data = base64.b64decode(value, validate=True) if name == "muni_gate.so" else value.encode()
    if identity(data)["git_blob"] != EXPECTED[name]:
        raise ValueError("Frozen source content differs: " + name)
    sources[name] = data
protocol = json.loads(sources["PROTOCOL.json"])
destination = ASSET.parent / ("ndu-hia-owner-" + COMMIT[:8] + "-81f0-v1")
destination.mkdir(exist_ok=False)
directory, output = destination / "sources", destination / "results"
directory.mkdir()
science_argv = [sys.executable, "-B", str(directory / "run_continuation.py"), "--asset-root", str(ASSET),
                "--prefix-root", str(PREFIX), "--finish-root", str(FINISH), "--equal-sources", str(EQUAL),
                "--owner-source", str(directory / "owner.py"), "--adapter-source", str(directory / "adapter.py"),
                "--output", str(output)]
audit_argv = [sys.executable, "-B", str(directory / "audit_hia.py"), "--output", str(output),
              "--prefix-root", str(PREFIX), "--protocol", str(directory / "PROTOCOL.json")]
source_binding = {name: identity(data) for name, data in sources.items()}
start = {"schema": "muni-continuation-outer-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
         "source_commit": COMMIT, "launcher_git_blob": LAUNCHER, "source_input_sha256": hashlib.sha256(raw).hexdigest(),
         "source_files": source_binding, "science_argv": science_argv, "audit_argv": audit_argv,
         "destination": str(destination), "resources": protocol["runtime"], "science_dispatched": False,
         "science_profile": "hia-gate-shared-owner-v1", "execution_version": 1, "prior_fence": PRIOR_FENCE,
         "prior_failed_execution": protocol["prior_failure"],
         "prior_continuation_success": protocol["prior_continuation_success"],
         "native_artifact": protocol["native_artifact"], "binary_source_encoding": {"muni_gate.so": "base64"},
         "relationship_to_original": "New HIA bridge path. Earlier known 2 failed plus 16 successful calls remain paid; first-launch history remains unknown."}
write_new(destination / "START.json", start)
started, current, fatal = time.monotonic(), None, None
phases, equal_before, equal_after, reference_before, reference_after, source_after = {}, {}, {}, {}, {}, {}


def run_phase(name, argv, limit):
    global current
    remaining = protocol["runtime"]["outer_seconds"] - (time.monotonic() - started) - 12
    if remaining <= 0:
        raise TimeoutError("No outer time remains for " + name)
    row = {"started_utc": datetime.now(timezone.utc).isoformat(), "argv": argv, "timed_out": False}
    phase_started = time.monotonic()
    with (destination / (name + "_STDOUT.raw.txt")).open("xb") as stdout, (destination / (name + "_STDERR.raw.txt")).open("xb") as stderr:
        current = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
        row["pid"] = current.pid
        phases[name] = row
        write_new(destination / (name + "_DISPATCH.json"), row)
        try:
            row["exit_code"] = current.wait(timeout=min(limit, remaining))
        except subprocess.TimeoutExpired:
            row["timed_out"] = True
            os.killpg(current.pid, signal.SIGKILL)
            row["exit_code"] = current.wait(timeout=5)
        row.update(finished_utc=datetime.now(timezone.utc).isoformat(), wall_seconds=time.monotonic() - phase_started)
        current = None
    return row["exit_code"] == 0 and not row["timed_out"]


try:
    for name, data in sources.items():
        with (directory / name).open("xb") as stream:
            stream.write(data)
        if (directory / name).read_bytes() != data:
            raise RuntimeError("Staged source readback differs")
    if sys.platform != "linux" or platform.python_version() != protocol["runtime"]["python"] or Path(sys.prefix).resolve() != (ASSET / "venv").resolve():
        raise ValueError("The original Linux CPU venv is required")
    versions = {name: importlib.metadata.version(name) for name in protocol["runtime"]["packages"]}
    if versions != protocol["runtime"]["packages"] or any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("Pinned versions and one-thread environment required")
    for name, expected in protocol["equal_sources_git_blobs"].items():
        equal_before[name] = identity((EQUAL / name).read_bytes())
        if equal_before[name]["git_blob"] != expected:
            raise ValueError("Original equal-NFE source differs: " + name)
    if equal_before["PROTOCOL.json"]["sha256"] != protocol["equal_protocol_sha256"]:
        raise ValueError("Final 63c8b admission protocol differs")
    for name, expected in protocol["audit_reference_files"].items():
        reference_before[name] = identity((PREFIX / name).read_bytes())
        if reference_before[name]["sha256"] != expected:
            raise ValueError("Frozen original reference differs: " + name)
    write_new(destination / "ADMISSION.json", {"python": sys.version, "platform": platform.platform(), "versions": versions,
              "equal_sources": equal_before, "old_references": reference_before, "model_imported_by_launcher": False})
    write_new(destination / "SOURCE_BINDING.json", {**start, "phase": "published_source_and_environment_verified",
              "owner_source_commit": protocol["owner_source_commit"], "adapter_source_commit": protocol["adapter_source_commit"],
              "equal_generation_source_commit": protocol["equal_generation_source_commit"]})
    success = run_phase("SCIENCE", science_argv, protocol["runtime"]["science_seconds"] + 10)
    source_after = {name: identity((directory / name).read_bytes()) for name in EXPECTED}
    if source_after != source_binding:
        raise RuntimeError("Scientific source changed during execution")
    if success:
        result = json.loads((output / "RESULT.json").read_text())
        if not result["complete"] or result["failures"]:
            raise RuntimeError("Science exit and result disagree")
        data_admission = json.loads((output / "DATA_ADMISSION.json").read_text())
        if (not data_admission["complete"] or data_admission["model_calls"] != 0
                or data_admission["torch_imported"] or data_admission["model_loaded"]
                or data_admission["old_cohorts"] != 12 or data_admission["old_k1_k7_checkpoints"] != 24):
            raise RuntimeError("The registered pre-model legacy data admission did not close")
        audit_success = run_phase("AUDIT", audit_argv, protocol["runtime"]["audit_seconds"])
        if audit_success:
            audit = json.loads((output / "AUDIT.json").read_text())
            if not audit["complete"] or audit["fatal"] is not None or len(audit["checks"]) != 12:
                raise RuntimeError("Independent audit exit and result disagree")
            hia_audit = json.loads((output / "HIA_AUDIT.json").read_text())
            if (not hia_audit["complete"] or hia_audit["fatal"] is not None
                    or len(hia_audit["checks"]) != 3 or not all(row["passed"] for row in hia_audit["checks"])
                    or hia_audit["native_gate_calls"] != 0 or hia_audit["model_calls"] != 0):
                raise RuntimeError("Independent native/owner audit did not close")
    equal_after = {name: identity((EQUAL / name).read_bytes()) for name in equal_before}
    reference_after = {name: identity((PREFIX / name).read_bytes()) for name in reference_before}
    source_after = {name: identity((directory / name).read_bytes()) for name in EXPECTED}
    if equal_after != equal_before or reference_after != reference_before or source_after != source_binding:
        raise RuntimeError("A frozen source or old reference changed")
except BaseException:
    fatal = traceback.format_exc()
    if current is not None and current.poll() is None:
        os.killpg(current.pid, signal.SIGKILL)
        code = current.wait(timeout=5)
        for row in phases.values():
            if row.get("pid") == current.pid:
                row["exit_code"] = code
                row["outer_exception_cleanup"] = True
complete = fatal is None and set(phases) == {"SCIENCE", "AUDIT"} and all(row.get("exit_code") == 0 and not row["timed_out"] for row in phases.values())
end = {"source_commit": COMMIT, "finished_utc": datetime.now(timezone.utc).isoformat(), "wall_seconds": time.monotonic() - started,
       "complete": complete, "fatal": fatal, "phases": phases, "source_binding": source_binding, "sources_after": source_after,
       "equal_sources_before": equal_before, "equal_sources_after": equal_after,
       "old_references_before": reference_before, "old_references_after": reference_after,
       "files": {str(path.relative_to(destination)): identity(path.read_bytes()) for path in sorted(destination.rglob("*")) if path.is_file()}}
write_new(destination / "END.json", end)
print(json.dumps({"source_commit": COMMIT, "destination": str(destination), "complete": complete, "fatal": fatal,
                  "phases": phases, "wall_seconds": end["wall_seconds"]}), flush=True)
raise SystemExit(0 if complete else 4)
