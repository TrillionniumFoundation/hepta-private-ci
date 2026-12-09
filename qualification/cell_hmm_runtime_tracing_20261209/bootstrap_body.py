"""Run the frozen stdlib fixture exactly once and write its two small public artifacts."""
import base64
import hashlib
import importlib.util
import json
import platform
import sys
import tempfile
import time
import traceback
from pathlib import Path

PLAN = json.loads(base64.b64decode(PLAN_PAYLOAD))
OBS_SOURCE = base64.b64decode(MONITOR_PAYLOAD)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compact(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()


def exclusive(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def main():
    root = Path.cwd()
    start = time.perf_counter()
    cpu = time.process_time()
    profile = {"implementation": platform.python_implementation(), "executable": sys.executable,
               "sys_version": sys.version, "version_info": list(sys.version_info)}
    status = {"schema": "hepta.runtime-trace.control.v1", "actual_profile": profile,
              "profile_matches_preregistration": profile in PLAN["allowed_profiles"],
              "plan_sha256": digest(base64.b64decode(PLAN_PAYLOAD)), "monitor_sha256": digest(OBS_SOURCE),
              "source_py_sha256": digest(Path(__file__).read_bytes()), "attempted_fixture_suite": 0,
              "model_calls": 0, "optimizer_calls": 0, "rng_calls": 0, "passed": False,
              "error": None, "classification": None}
    payload = {"schema": "hepta.runtime-trace.unavailable.v1", "raw_events": [],
               "reason": "EXPERIMENT_DID_NOT_START", "actual_profile": profile}
    try:
        if not status["profile_matches_preregistration"]:
            payload["reason"] = "UNKNOWN_RUNTIME_PROFILE"
            raise ValueError("UNKNOWN_RUNTIME_PROFILE")
        with tempfile.TemporaryDirectory(prefix="trace-fixture-", dir=root) as name:
            work = Path(name)
            module_path = work / "monitor_protocol.py"
            exclusive(module_path, OBS_SOURCE)
            spec = importlib.util.spec_from_file_location("formal_fixture", module_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            artifact = work / "raw.json"
            status["attempted_fixture_suite"] = 1
            try:
                module.main(artifact, PLAN["allowed_profiles"][0]["sys_version"], PLAN["predeclared_sequences"])
            finally:
                if artifact.is_file():
                    payload = json.loads(artifact.read_bytes())
                    status["classification"] = payload.get("classified")
                    status["classification"] = {key: status["classification"].get(key)
                                                for key in ("verdict", "reason") if key in status["classification"]}
                    status["raw_event_count"] = len(payload["raw_events"])
                    status["unmatched_sequences"] = payload["unmatched_sequences"]
            if not payload.get("passed") or len(payload["raw_events"]) > PLAN["budget"]["max_raw_events"]:
                raise ValueError("FIXTURE_GATE_OR_RAW_BUDGET")
            status["passed"] = True
    except Exception as error:
        status["error"] = {"type": type(error).__name__, "traceback": traceback.format_exc()}
    events = compact(payload)
    status["events_sha256"] = digest(events)
    status["events_bytes"] = len(events)
    status["wall_s"] = time.perf_counter() - start
    status["process_cpu_s"] = time.process_time() - cpu
    cap = PLAN["budget"]["max_single_artifact_bytes"]
    status["within_size_cap"] = len(events) <= cap
    if not status["within_size_cap"]:
        status["passed"] = False
    exclusive(root / "trace-events.json", events)
    control = compact(status)
    exclusive(root / "trace-control.json", control)
    print(json.dumps({"control_sha256": digest(control), "control_bytes": len(control),
                      "events_sha256": digest(events), "events_bytes": len(events),
                      "passed": status["passed"], "classification": status["classification"],
                      "traceback": status["error"]}, sort_keys=True), flush=True)
    return 0 if status["passed"] and len(control) <= cap else 1


if __name__ == "__main__":
    raise SystemExit(main())
