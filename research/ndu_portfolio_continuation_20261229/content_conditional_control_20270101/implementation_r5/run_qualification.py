"""Two live nine-root requests and a crash after committed image/video output."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
NATURAL = REPO/"research/ndu_portfolio_continuation_20261229/natural_inputs"


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_pinned(path, expected):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != expected["bytes"]:
        raise ValueError("regular exact-size frozen file")
    raw = path.read_bytes()
    if pin(raw) != expected:
        raise ValueError("source/input identity changed")
    return raw


def sources(expected):
    raw = (REPO/"SOURCE_FREEZE.json").read_bytes()
    if pin(raw)["sha256"] != expected:
        raise ValueError("external source freeze")
    freeze = json.loads(raw)
    if freeze["schema"] != "hepta.content-dominance-source.v1":
        raise ValueError("new R5 live source freeze required")
    original = {k:v for k,v in freeze.items() if k != "source_generation"}
    if hashlib.sha256(json.dumps(original,sort_keys=True,separators=(",",":")).encode()).hexdigest() != freeze["source_generation"]:
        raise ValueError("source generation differs")
    for name, value in freeze["files"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("canonical source member")
        read_pinned(REPO/path, value)
    return freeze


def inputs(root, spec):
    expected = spec["files"]
    if {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()} != set(expected):
        raise ValueError("exact past/model/train-bank inputs only")
    return {name:pin(read_pinned(root/name, value)) for name,value in expected.items()}


def environment():
    import torch
    import numpy
    observed = (sys.version_info[:3],str(torch.__version__),str(numpy.__version__))
    allowed = {((3,12,3),"2.9.1+cpu","2.3.5"),((3,13,18),"2.14.1+cpu","2.4.6")}
    if observed not in allowed or torch.version.cuda is not None:
        raise ValueError("one of two preobserved exact CPU interpreter/Torch/NumPy tuples")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    row = dict(python=sys.version.split()[0], torch=str(torch.__version__), numpy=str(numpy.__version__),
        threads=torch.get_num_threads(), interop=torch.get_num_interop_threads(),
        affinity_count=len(os.sched_getaffinity(0)), as_bytes=list(resource.getrlimit(resource.RLIMIT_AS)),
        aggregate_memory_limit_observed=False, original_numeric_qualification_inherited=False,
        numerical_comparison_scope="normal and recovery within this exact environment only")
    if row["affinity_count"] != 1 or row["as_bytes"] != [16*1024**3]*2:
        raise ValueError("one CPU and fixed per-process AS cap")
    try:
        group = next(x.split("::",1)[1] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
        root = Path("/sys/fs/cgroup")/group.lstrip("/")
        memory = (root/"memory.max").read_text().strip()
        present = str(os.getpid()) in (root/"cgroup.procs").read_text().split()
        row.update(memory_max=memory,cpu_max=(root/"cpu.max").read_text().strip(),own_pid_present=present,
            aggregate_memory_limit_observed=present and memory.isdigit())
    except (OSError, StopIteration):
        row["cgroup_observation_unavailable"] = True
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("full","crash","resume"), required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--inputs")
    parser.add_argument("--restore-policy")
    a = parser.parse_args()
    os.umask(0o077)
    output = Path(a.output).resolve()
    if a.mode == "full":
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
    elif not output.is_dir():
        raise ValueError("parent-created child directory")
    start = time.monotonic()
    seconds = 240 if a.mode == "full" else 120
    deadline = start+seconds
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError("fixed science deadline")))
    signal.alarm(seconds)
    report = dict(schema="hepta.content-dominance-qualification.v1", mode=a.mode,
                  passed=False, execution_complete=False, native_calls=0, training_updates=0)
    try:
        frozen = sources(a.freeze_sha256)
        spec = json.loads((HERE/"INPUT_SPEC.json").read_text())
        backend = REPO/"research/ndu_portfolio_continuation_20261229/dominance_selector_20270101"
        for directory in (REPO,NATURAL,NATURAL/"forward_process_interface_v1",
                          NATURAL/"video_forward_owner_v1",backend,HERE):
            sys.path.insert(0,str(directory))
        from shared_capture_conditional_selector_qualification_v1.qualification_io import write, decoded, read, canonical
        from shared_capture_conditional_selector_qualification_v1.qualification_processes import launch
        from shared_capture_conditional_selector_qualification_v1.qualification_inputs import RestoreInputs
        from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
        from shared_capture_conditional_data_v1.capture_registry import ModelPool
        from live_session import Session
        from qualification_cases import guarded, run_normal, run_crash, run_resume
        from response_contract import semantic_value
        report["environment"] = environment()
        write(output/("SOURCE_BEFORE_"+a.mode+".json"), frozen["files"])
        policy_pin = spec["files"]["policy/POLICY_MANIFEST.json"]["sha256"]

        if a.mode == "resume":
            bank = RestoreInputs(Path(a.restore_policy), policy_pin)
            pool = ModelPool(REPO, bank)
            session = Session(pool, bank, spec["requests"][0], output, spec,
                              frozen["source_generation"], restore=True)
            guarded(run_resume, session, output, deadline, bank)
        else:
            input_root = Path(a.inputs).resolve(strict=True)
            write(output/("INPUT_BEFORE_"+a.mode+".json"), inputs(input_root, spec))
            bank = PolicyInputs(input_root/"policy", policy_pin, spec["data_source_sha256"])
            pool = ModelPool(REPO, bank)
            if a.mode == "crash":
                session = Session(pool, bank, spec["requests"][0], output, spec,
                                  frozen["source_generation"], bank_path=input_root/"train_bank.json")
                guarded(run_crash, session, output, deadline, bank)
            normal = []
            for index, request in enumerate(spec["requests"]):
                directory = output/("normal_"+str(index))
                session = Session(pool, bank, request, directory, spec, frozen["source_generation"],
                                  bank_path=input_root/"train_bank.json")
                normal.append(guarded(run_normal, session, directory, deadline))
            private = output/"private"
            private.mkdir(mode=0o700)
            recovery = output/"recovery"
            recovery.mkdir(mode=0o700)
            common = ["--freeze-sha256",a.freeze_sha256,"--output",str(recovery)]
            crashed = launch(Path(__file__),["--mode","crash",*common,"--inputs",str(input_root)],
                             "crash",private,deadline,120)
            if crashed["returncode"] != 77:
                raise ValueError("one actual after-commit exit77 required")
            boundary = decoded(read(recovery/"CRASH_BOUNDARY.json"))
            fresh = private/"restore_policy"
            fresh.mkdir(mode=0o700)
            for name, expected in spec["files"].items():
                if name == "policy/POLICY_MANIFEST.json" or name.startswith("policy/model_assets/"):
                    write(fresh/Path(name).relative_to("policy"),read_pinned(input_root/name,expected),raw=True)
            resumed = launch(Path(__file__),["--mode","resume",*common,"--restore-policy",str(fresh)],
                             "resume",private,deadline,120)
            if resumed["returncode"] != 0 or resumed["pid"] == crashed["pid"]:
                raise ValueError("independent process restore did not complete")
            restored = decoded(read(recovery/"RESULT.json"))
            comparable = ("output","actual_physical","stage_fee_ticks")
            checks = {k:normal[0][k] == restored[k] for k in comparable}
            checks["value_semantics"] = canonical(semantic_value(normal[0]["value"])) == canonical(semantic_value(restored["value"]))
            checks["model_member_state_digests"] = all(normal[0]["member_state_digests"][k] ==
                restored["member_state_digests"][k] for k in ("image","video"))
            checks["recovered_original_full_value"] = restored["value"] == boundary["value"]
            checks["paid_work_receipt_preserved"] = restored["committed_paid_work_receipt"] == boundary["paid_work_receipt"]
            checks["already_emitted_prefix"] = (boundary["db_slot"] == 2 and boundary["local_slot"] == 1
                and boundary["prefix_output"]["bytes"] == 15424
                and boundary["prefix_output"]["entries"] == normal[0]["output"]["entries"][:2])
            checks["operations"] = normal[0]["owner"]["run"]["used_operations"] == restored["owner"]["run"]["used_operations"]
            checks["remaining"] = normal[0]["owner"]["run"]["remaining"] == restored["owner"]["run"]["remaining"]
            checks["no_reprediction_on_resume"] = restored["predictor_attempts_this_process"] == 0
            if not all(checks.values()):
                raise ValueError("recovery changed the committed semantic trajectory")
            all_cases = [*normal, restored]
            axes = ("dense_macs","neural_calls","events","output_bytes")
            physical = {k:sum(c["actual_physical"][k] for c in all_cases) for k in axes}
            limits = dict(dense_macs=7518720,neural_calls=30,events=1428,output_bytes=156864)
            if any(physical[k] > limits[k] for k in axes):
                raise ValueError("declared three-trajectory physical cap")
            histories = [c["predictor_history"][0] for c in normal]
            histories += [boundary["predictor_history"][0]]
            roots = sum(h["completed_roots"] for h in histories)
            if roots != 27:
                raise ValueError("declared three-query root cap")
            report.update(
                recovery_checks=checks, fresh_process_restore=True,
                actual_physical=physical, physical_caps=limits,
                predictor_calls=len(histories), completed_roots=roots,
                residual_evaluations=sum(h["residual_evaluations"] for h in histories),
                case_directories=["normal_0","normal_1","recovery"],
                distinct_actual_content_queries=(normal[0]["value"]["query"] != normal[1]["value"]["query"]),
                selected_generation_values_differ=(normal[0]["value"]["selected_generation_value"] !=
                                                   normal[1]["value"]["selected_generation_value"]),
                setup_fee_ticks_per_query=1302547, uncomputed_plan_values_omitted=True,
                live_objective_schema="hepta.live-content-dominance-objective.v1",
                offline_evaluator_capability_promoted=False,
                crash_after_committed_output=True, crash_prefix_output_bytes=15424,
                cross_trajectory_time_exclusion="evaluation.host_seconds only; its response digest rebound to semantic evaluation",
                response_validation_work=[c["response_validation_work_this_process"] for c in all_cases]
                    + [boundary["validation_work"]],
                action_change_required=False, quality_or_positive_advantage_claim=False,
                future_target_access=False, terminal_scoring_calls=0,
                crash=dict(pid=crashed["pid"],returncode=crashed["returncode"]),
                resume=dict(pid=resumed["pid"],returncode=resumed["returncode"]),
            )
            write(output/"INPUT_AFTER_full.json", inputs(input_root, spec))
            bank.verify_unchanged()
        after = sources(a.freeze_sha256)
        write(output/("SOURCE_AFTER_"+a.mode+".json"), after["files"])
        report.update(passed=True, execution_complete=True)
        if a.mode == "full":
            write(output/"QUALIFICATION.json", report)
        return 0
    except BaseException as exc:
        report.update(error_type=type(exc).__name__,automatic_retry=False)
        private_error = output/("ERROR_"+a.mode+".private.json")
        private_error.write_text(json.dumps(dict(error=str(exc),traceback=traceback.format_exc()),
                                           sort_keys=True)+"\n")
        traceback.print_exc()
        return 1
    finally:
        signal.alarm(0)
        report["entry_seconds"] = time.monotonic()-start
        (output/("ENTRY_RECEIPT_"+a.mode+".json")).write_text(
            json.dumps(report,sort_keys=True,separators=(",",":"))+"\n")

if __name__ == "__main__":
    raise SystemExit(main())
