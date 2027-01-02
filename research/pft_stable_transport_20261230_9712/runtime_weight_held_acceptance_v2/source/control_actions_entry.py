"""One Root-admitted Actions deployment and owned24+10 controls; SOURCE_ONLY."""
import argparse
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acceptance_common import (create_bytes, create_json, directory, encoded, error,
                               loads, need, pin, read_exact)
from exact_setup_python_deploy import EXE, EXE_PIN, deploy_exact_interpreter

REPO = "TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/research/pft-joint-transport-20261229-9712"
PREFIX = "research/pft_stable_transport_20261230_9712"
NAMESPACE = "pft971240-held34-actions-v2"
SETUP = {"action": "actions/setup-python@bb5e5575e12eb054fcabfc659449102a2e4d0c9d",
         "python": "3.13.18", "architecture": "x64",
         "mirror": "https://raw.githubusercontent.com/actions/python-versions/955bee08215d4a64ebeed41119915bb55c1af231"}
PREP_LIMITS = {"wall_seconds": 15, "finalization_grace_seconds": 5,
               "cpu_soft_seconds": 5, "process_cpu_hard_seconds": 15,
               "as_bytes": 512 << 20, "file_bytes": 4 << 20,
               "result_bytes": 262144, "affinity_count": 1, "nice_minimum": 15}
OWN_SOURCES = {"source/acceptance_common.py", "source/owned_children.py",
               "source/control_owner_once.py", "source/control_actions_entry.py",
               "source/exact_setup_python_deploy.py"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admission", required=True)
    parser.add_argument("--admission-sha256", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    deadline = started + PREP_LIMITS["wall_seconds"]
    report = {"schema": "pft.held34-actions-entry.v2", "status": "entered",
        "owner_exec_attempted": False, "owner_exec_observed": False,
        "control_child_started_by_entry": False, "model152_authorized": False,
        "helper_native_model_calls_by_entry": 0, "errors": [], "io": {},
        "interpreter_deployment": {}, "preparation_limits": PREP_LIMITS,
        "no_retry": True, "old_runs_retried": False}
    out = None
    alarms = 0

    def wall_alarm(signum, frame):
        nonlocal alarms
        alarms += 1
        if alarms > 1:
            os._exit(124)
        raise TimeoutError("ENTRY_PREPARATION_DEADLINE")

    signal.signal(signal.SIGALRM, wall_alarm)
    signal.signal(signal.SIGXCPU, wall_alarm)
    signal.setitimer(signal.ITIMER_REAL, 15, 5)
    try:
        need(sys.platform == "linux" and sys.implementation.name == "cpython" and
             platform.machine() == "x86_64" and platform.python_version() == "3.13.18",
             "EXACT_ACTIONS_RUNTIME")
        resource.setrlimit(resource.RLIMIT_CPU, (5, 15))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        cpus = os.sched_getaffinity(0)
        need(bool(cpus), "CPU_AFFINITY")
        os.sched_setaffinity(0, {min(cpus)})
        nice = os.getpriority(os.PRIO_PROCESS, 0)
        if nice < 15:
            os.nice(15 - nice)
        os.umask(0o077)
        need(os.environ["GITHUB_REPOSITORY"] == REPO and os.environ["GITHUB_REF"] == REF and
             os.environ["GITHUB_EVENT_NAME"] == "push" and os.environ["GITHUB_RUN_ATTEMPT"] == "1",
             "ONE_PUSH_SCOPE")
        run_id = os.environ["GITHUB_RUN_ID"]
        need(run_id.isascii() and run_id.isdecimal() and len(run_id) <= 20, "RUN_ID")
        temp = directory(Path(os.environ["RUNNER_TEMP"]).resolve(strict=True))
        out = temp / (NAMESPACE + "-" + run_id)
        out.mkdir(mode=0o700, exist_ok=False)
        report["output"] = str(out)
        report["run_id"] = run_id
        root = Path(__file__).resolve().parent.parent
        base = directory(Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True))
        need(root == base / PREFIX / "runtime_weight_held_acceptance_v2",
             "CHECKOUT_SOURCE_LOCATION")
        raw = read_exact(Path(args.admission).resolve(strict=True), cap=65536, io=report["io"])
        need(pin(raw)["sha256"] == args.admission_sha256, "ROOT_ADMISSION_SHA")
        admission = loads(raw)
        need(admission["root_admitted"] is True and
             admission["exact_interpreter_permission_change_authorized"] is True and
             admission["controls34_authorized"] is True and
             admission["model152_authorized"] is False and
             admission["namespace"] == NAMESPACE and admission["repository"] == REPO and
             admission["ref"] == REF and admission["setup_python"] == SETUP and
             admission["exact_executable"] == {"path": str(EXE), **EXE_PIN, "uid": 1001} and
             admission["allowed_mode_transition"] == ["0o777", "0o755"] and
             admission["already_0755_allowed"] is True and admission["no_retry"] is True,
             "ROOT_DEPLOYMENT_AND_34_ONLY_ADMISSION")
        event = loads(read_exact(Path(os.environ["GITHUB_EVENT_PATH"]).resolve(strict=True),
                                 cap=1 << 20, io=report["io"]))
        need(event["before"] == admission["expected_before"] and
             event["after"] == os.environ["GITHUB_SHA"] and event["deleted"] is False,
             "FRESH_ROOT_PUBLICATION")
        freeze_raw = read_exact(root / "CONTROLS_ACTIONS_FREEZE_V2.json",
                                cap=65536, io=report["io"])
        need(pin(freeze_raw)["sha256"] == args.freeze_sha256 ==
             admission["actions_freeze_sha256"], "ACTIONS_FREEZE")
        frozen = loads(freeze_raw)
        need(frozen["schema"] == "pft.held34-actions-source-freeze.v2" and
             frozen["controls_executed"] == 0 and frozen["source_only"] is True,
             "FROZEN_ACTIONS_SCHEMA")
        before = {}
        for rel, expected in sorted(frozen["files"].items()):
            need(not Path(rel).is_absolute() and ".." not in Path(rel).parts, "SOURCE_PATH")
            before[rel] = pin(read_exact(root / rel, expected, io=report["io"]))
        need(OWN_SOURCES <= set(before), "FROZEN_EXECUTABLE_SOURCE_ROSTER")
        report["source_before"] = before
        held = directory(base / PREFIX / "runtime_weight_held_generation_v2")
        held_freeze = read_exact(held / "SOURCE_FREEZE_V2.json",
            {"bytes": 8687, "sha256": "2fa1004195988d93f40a35f560fd9bccc0bb0823faa32d0c7b06550983fd406f"},
            io=report["io"])
        report["held_freeze"] = pin(held_freeze)
        create_bytes(out / "ROOT_ACTIONS_ADMISSION.json", raw, 65536, report["io"])
        create_json(out / "ROOT_ACTIONS_BINDING.json",
            {"root_admission": pin(raw), "event": {"before": event["before"], "after": event["after"]},
             "run_id": run_id, "run_attempt": 1, "setup_python": SETUP,
             "source_before": before, "held_freeze": pin(held_freeze),
             "model152_authorized": False, "raw_environment_or_tokens_retained": False},
            65536, report["io"])
        need(time.monotonic() < deadline, "PRE_DEPLOYMENT_DEADLINE")
        exe_pin = deploy_exact_interpreter(out, report["interpreter_deployment"])
        create_json(out / "INTERPRETER_DEPLOYMENT.json",
                    report["interpreter_deployment"], 262144, report["io"])
        # This unchanged reader is deliberately used again before the exec handoff.
        need(pin(read_exact(EXE, EXE_PIN, system=True, io=report["io"])) == exe_pin,
             "ORIGINAL_READER_HANDOFF")
        after = {rel: pin(read_exact(root / rel, expected, io=report["io"]))
                 for rel, expected in sorted(frozen["files"].items())}
        report["source_after"] = after
        need(after == before, "ACTIONS_SOURCE_CHANGED")
        template = loads(read_exact(root / "CONTROLS_ADMISSION_TEMPLATE_V2.json",
                                    cap=65536, io=report["io"]))
        need(template["authorized"] is False and template["mode"] == "controls34" and
             template["no_retry"] is True, "UNEXECUTED_OWNER_TEMPLATE")
        resolved = {**template, "authorized": True, "held_root": str(held),
                    "output_root": str(out / "actual"), "python": str(EXE), "python_pin": exe_pin}
        cp = out / "CONTROLS_ADMISSION.json"
        create_json(cp, resolved, 65536, report["io"])
        argv = [str(EXE), "-I", "-B", "-S", str(root / "source/control_owner_once.py"),
                "--admission", str(cp)]
        report["argv"] = argv
        report["status"] = "ready_for_single_owner_exec"
        report["owner_exec_intent_durable_after_record"] = True
        report["entry_prefix_wall_seconds"] = time.monotonic() - started
        report["entry_prefix_cpu_seconds"] = time.process_time() - cpu_started
        report["cost_scope"] = (
            "main preparation prefix, before this handoff record; owner is the same PID after exec, "
            "so process CPU limits include preparation. Owner wait4 separately measures one control child.")
        create_json(out / "ENTRY_HANDOFF.json", report, 262144, report["io"])
        need(time.monotonic() < deadline, "ENTRY_HANDOFF_DEADLINE")
        # The next image installs its original20+5s alarm and unchanged ownership gate.
        resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
        signal.setitimer(signal.ITIMER_REAL, 0)
        report["owner_exec_attempted"] = True
        os.execv(str(EXE), argv)
        raise RuntimeError("EXECV_RETURNED")
    except BaseException as exc:
        if signal.getitimer(signal.ITIMER_REAL)[0] == 0:
            alarms = max(alarms, 1)
            signal.setitimer(signal.ITIMER_REAL, 5)
        report["status"] = "entry_failed_before_observed_owner"
        report["errors"].append(error(exc, "actions_entry"))
        report["entry_prefix_wall_seconds"] = time.monotonic() - started
        report["entry_prefix_cpu_seconds"] = time.process_time() - cpu_started
        raw = encoded(report)
        need(len(raw) <= PREP_LIMITS["result_bytes"], "ENTRY_RESULT_CAP")
        try:
            if out is not None:
                create_bytes(out / "ENTRY_FAILURE.json", raw, PREP_LIMITS["result_bytes"])
        except BaseException as keep_exc:
            report["errors"].append(error(keep_exc, "entry_failure_retention"))
            raw = encoded(report)
            need(len(raw) <= PREP_LIMITS["result_bytes"], "ENTRY_FAILURE_RESULT_CAP")
        try:
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
