"""One unchanged learned FINISH0: original native bytes, one live owner, two paid calls."""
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
    "run_policy_finish.py": "1b5aa9ebe7b91c9918dd0850c62801d49fbf607b",
    "audit_policy_finish.py": "1e1fe78432238fe49b4afb0fe093e21a5c1ad024",
    "DEVELOPMENT_EXPECTATION.json": "58a58eaf378fb6e4d9c25746a28ad05c7ec1da64",
    "DESIGN_ZH.md": "78f7483fcf9613a319cc4994a1bfdcb462bf6f4f",
    "legacy_hia_runner.py": "bad086d5c19253728537a1e96b3ebf53c7f4caab",
    "schema_admission.py": "64e8f1f0ab07e98bc2d5aa73eee2a6e2082357c8",
    "hia_choice.py": "dfa882ba8f593add92121edb9a032009bd38bc97",
    "plan_semantics.py": "8baa100ec1b3b1f75814a1ee18738c1da924b659",
    "owned_planner.py": "cef78184b14dddb2b5de2e79a4aaa42963a151ca",
    "owner.py": "d996e5914e52bc479d8919493af649fc98f085d6",
    "adapter.py": "ff0e8f60935725ca91ce0b90fe6e1684cdcfc599",
    "direct_oracle.py": "9d8ec612662a0475f25693309a1f6e9e1438a394",
    "policy_core/POLICY.json": "bec854909138f448796fbd55be4fbdf04bebfdf7",
    "policy_core/policy.py": "facf239fc59e6571bdc9bc1ed20e81870ec4cb17",
    "policy_core/policy_math.py": "1aa4894f362f4e540bc4c3910220f5666e516f56",
    "policy_core/observables.py": "7ef2deb93ad4e93a32ddc935e2d8c477a2d4ead6",
    "muni_gate.so": "44e30028f9dd1ddcf5b9aa829cd92d31379f74a6",
    "PROTOCOL.json": "2e59ff1a0259eacad11e0b85762f04e552c4dc0c"
}

PRIOR_FENCE = {"job_id":"1a2891228ac-774e-53cd","request_digest":"a258caabd295d9d1f04e74799a738e5960a7de43298be52b05ca486c18b7a734","fence_sha256":"4ca2c22d5f210b75e46eac1960c5e4f734dfcb78a6adaba2d764618bdb4de9bd","fence_receipt_git_blob":"bfef80951711c75171ea77e88fef712287f30588","fence_evidence_commit":"1d98edfb13a03b9225cd5ba71f835ac711f9787f","state":"retired_unobserved","historical_execution_outcome":"unknown","future_original_launch_fenced":True,"current_process_quiescence_verified":False,"business_effects_reverted":False,"original_request_must_not_be_replayed":True}
PRIOR_KNOWN_WORK = {
    "schema_failure": {"evidence_commit": "60fe12c5643b9b25c54468599022e7ddbcc72f7f", "entered_batch_nfe": 2},
    "continuation_success": {"evidence_commit": "8b915fe73b91277238b06a4cf1d19e2464c311f3", "entered_batch_nfe": 16},
    "fixed_hia_success": {"evidence_commit": "459ca27fe37fea1e4d81f36087ec92eab1b001c4", "entered_batch_nfe": 16},
    "known_continuation_family_batch_nfe": 34,
    "historical_unknown_excluded_from_known_sum": True,
    "other_training_and_collection_costs_separate": True
}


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
destination = ASSET.parent / ("ndu-learned-native-" + COMMIT[:8] + "-81f0-v1")
destination.mkdir(exist_ok=False)
directory, output = destination / "sources", destination / "results"
directory.mkdir()
science_argv = [sys.executable, "-B", str(directory / "run_policy_finish.py"), "--asset-root", str(ASSET),
                "--prefix-root", str(PREFIX), "--finish-root", str(FINISH), "--equal-sources", str(EQUAL),
                "--output", str(output)]
audit_argv = [sys.executable, "-B", str(directory / "audit_policy_finish.py"), "--output", str(output),
              "--prefix-root", str(PREFIX), "--finish-root", str(FINISH), "--protocol", str(directory / "PROTOCOL.json")]
source_binding = {name: identity(data) for name, data in sources.items()}
start = {"schema": "muni-learned-finish-outer-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
         "source_commit": COMMIT, "launcher_git_blob": LAUNCHER, "source_input_sha256": hashlib.sha256(raw).hexdigest(),
         "source_files": source_binding, "science_argv": science_argv, "audit_argv": audit_argv,
         "destination": str(destination), "resources": protocol["runtime"], "science_dispatched": False,
         "science_profile": "unchanged-learned-policy-native-finish0", "execution_version": 1,
         "prior_fence": PRIOR_FENCE, "prior_known_work": PRIOR_KNOWN_WORK,
         "policy_freeze_commit": protocol["policy_freeze_commit"],
         "planner_source_commit": protocol["planner_source_commit"],
         "native_artifact": protocol["native_artifact"], "binary_source_encoding": {"muni_gate.so": "base64"},
         "relationship_to_original": "One new two-call old-development FINISH path. Earlier work stays paid; no adaptive-quality or speedup claim."}
write_new(destination / "START.json", start)
started, current, fatal = time.monotonic(), None, None
phases, equal_before, equal_after, reference_before, reference_after, source_after = {}, {}, {}, {}, {}, {}
finish_before, finish_after = {}, {}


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
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        if target.read_bytes() != data:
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
            raise ValueError("Frozen original prefix reference differs: " + name)
    for name, expected in (("results/RESULT.json", protocol["finish_result_sha256"]),
                           ("results/OUTPUTS.npz", protocol["finish_outputs_sha256"])):
        finish_before[name] = identity((FINISH / name).read_bytes())
        if finish_before[name]["sha256"] != expected:
            raise ValueError("Frozen original FINISH reference differs: " + name)
    write_new(destination / "ADMISSION.json", {"python": sys.version, "platform": platform.platform(), "versions": versions,
              "equal_sources": equal_before, "old_prefix_references": reference_before,
              "old_finish_references": finish_before, "model_imported_by_launcher": False,
              "native_library_loaded_by_launcher": False})
    write_new(destination / "SOURCE_BINDING.json", {**start, "phase": "published_source_and_environment_verified",
              "equal_generation_source_commit": protocol["equal_generation_source_commit"],
              "policy_source_commit": protocol["policy_source_commit"]})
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
        finish_admission = json.loads((output / "FINISH_DATA_ADMISSION.json").read_text())
        if (finish_admission["header"] != {"descr": "<f4", "fortran_order": False, "shape": [8,768]}
                or not finish_admission["header_only"] or finish_admission["terminal_values_loaded"]
                or finish_admission["model_loaded"]):
            raise RuntimeError("The pre-model FINISH header-only admission did not close")
        audit_success = run_phase("AUDIT", audit_argv, protocol["runtime"]["audit_seconds"])
        if audit_success:
            audit = json.loads((output / "AUDIT.json").read_text())
            if (not audit["complete"] or audit["fatal"] is not None
                    or len(audit["checks"]) != protocol["independent_group_count"]
                    or not all(row["passed"] for row in audit["checks"])
                    or any(audit[key] != 0 for key in ("model_calls","native_calls","fit_calls","producer_policy_calls"))):
                raise RuntimeError("Independent learned/native/owner audit did not close")
    equal_after = {name: identity((EQUAL / name).read_bytes()) for name in equal_before}
    reference_after = {name: identity((PREFIX / name).read_bytes()) for name in reference_before}
    finish_after = {name: identity((FINISH / name).read_bytes()) for name in finish_before}
    source_after = {name: identity((directory / name).read_bytes()) for name in EXPECTED}
    if (equal_after != equal_before or reference_after != reference_before or finish_after != finish_before
            or source_after != source_binding):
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
       "old_prefix_references_before": reference_before, "old_prefix_references_after": reference_after,
       "old_finish_references_before": finish_before, "old_finish_references_after": finish_after,
       "files": {str(path.relative_to(destination)): identity(path.read_bytes()) for path in sorted(destination.rglob("*")) if path.is_file()}}
write_new(destination / "END.json", end)
print(json.dumps({"source_commit": COMMIT, "destination": str(destination), "complete": complete, "fatal": fatal,
                  "phases": phases, "wall_seconds": end["wall_seconds"]}), flush=True)
raise SystemExit(0 if complete else 4)
