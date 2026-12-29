"""Frozen actual-model comparison under the new residual-aware holding objective."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

sys.dont_write_bytecode = True
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"
os.environ["OPENBLAS_NUM_THREADS"] = "1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_freeze(repo, path, expected):
    raw = path.read_bytes()
    if len(raw) > 131072 or sha(raw) != expected:
        raise ValueError("run-freeze exact byte identity")
    run = json.loads(raw)
    if run["schema"] != "hepta.holding-completion-controller-run-freeze.v1":
        raise ValueError("run-freeze schema")
    manifest_path = repo/run["source_manifest"]["path"]
    manifest_raw = manifest_path.read_bytes()
    if (len(manifest_raw) != run["source_manifest"]["bytes"]
            or sha(manifest_raw) != run["source_manifest"]["sha256"]):
        raise ValueError("source-manifest identity")
    source = json.loads(manifest_raw)
    identities = {}
    for relative, record in source["files"].items():
        target = repo/relative
        if target.is_symlink() or repo not in target.resolve().parents:
            raise ValueError("scientific source escaped the frozen repository")
        data = target.read_bytes()
        actual = dict(bytes=len(data),sha256=sha(data))
        if actual != record:
            raise ValueError("scientific source changed: "+relative)
        identities[relative] = actual
    return run, source, identities


def execute(args, recovery):
    began = time.perf_counter()
    repo, freeze_path = Path(args.repo).resolve(), Path(args.run_freeze).resolve()
    freeze, source, identities = load_freeze(repo,freeze_path,args.expected_run_freeze_sha256)
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,allowed[:min(2,len(allowed))])
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    bound = min(2*1024**3,hard if hard != resource.RLIM_INFINITY else 2*1024**3,
                soft if soft != resource.RLIM_INFINITY else 2*1024**3)
    resource.setrlimit(resource.RLIMIT_AS,(bound,bound))
    own = Path(__file__).resolve().parent
    forward = repo/"research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1"
    sys.path[:0] = [str(own),str(forward),str(repo)]

    import torch
    from torch import nn
    from contract import (AXES, HOLDING_SOURCE_FREEZE_SHA256, HOLDING_ACTUAL_QUALIFICATION_SHA256,
                          INPUT_MANIFEST_SHA256, KINDS, MAC_BUDGETS, MODEL_GENERATION,
                          NEXT_COST, canonical, digest, objective)
    from dispatcher import ControllerRun
    from holding_validation import validate_holding_run
    from model_store import ModelStore
    from native_runner import NativeRunner, write
    from preservation import RunEvidence
    from qualification_helpers import GlobalMeter, direct_reference, private_torch_save
    from real_adapters import CAPABILITIES
    from runtime_checks import purity_mark, require_pure
    from state_codec import tree_digest
    from validation import reference_comparison, rejected_output_cases, validate_run
    from value_audit import POLICY_NAMES, build as build_audit, summarize

    if (freeze["input_manifest_sha256"] != INPUT_MANIFEST_SHA256
            or freeze["model_generation"] != MODEL_GENERATION
            or freeze["mac_budgets"] != list(MAC_BUDGETS)
            or freeze["policy_names"] != list(POLICY_NAMES)
            or freeze["holding_source_freeze_sha256"] != HOLDING_SOURCE_FREEZE_SHA256
            or freeze["holding_qualification_sha256"] != HOLDING_ACTUAL_QUALIFICATION_SHA256):
        raise ValueError("run-freeze changed data, model, budget or declared comparison policies")
    public, private = Path(args.public_output), Path(args.private_output)
    public.mkdir(mode=0o700,exist_ok=False)
    private.mkdir(mode=0o700,exist_ok=False)
    recovery.update(public=public,private=private,run_freeze_sha256=args.expected_run_freeze_sha256,
                    source_freeze_sha256=freeze["source_manifest"]["sha256"])
    evidence = RunEvidence(public)
    recovery["evidence"] = evidence
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    rng_before = torch.get_rng_state().clone()
    loading_began = time.perf_counter()
    store = ModelStore(repo,args.private_inputs,INPUT_MANIFEST_SHA256)
    inputs = store.raw_inputs()
    loading_seconds = time.perf_counter()-loading_began
    native_path = Path(args.native).resolve(strict=True)
    if native_path.stat().st_size != freeze["native_binary"]["bytes"]:
        raise ValueError("native binary size differs from run freeze")
    native = NativeRunner(native_path,freeze["native_binary"]["sha256"])
    meter = GlobalMeter(store.models)
    recovery["meter"] = meter
    parameters_before, raw_before = store.parameter_digests(),tree_digest(inputs)
    runs, comparisons, parser_negatives, failures = [], [], [], []
    grouped = {}
    for budget in MAC_BUDGETS:
        grouped[budget] = []
        for policy in POLICY_NAMES:
            run_id = f"b{budget}-{policy}"
            execution = ControllerRun(store,inputs,meter,budget,policy,run_id,
                private/run_id,public/run_id,freeze["source_manifest"]["sha256"],native)
            attempt = evidence.begin(execution)
            report = execution.execute()
            evidence.returned(attempt,report)
            validation = validate_run(report,execution)
            validation["holding"] = validate_holding_run(report,execution)
            validation["passed"] = validation["passed"] and validation["holding"]["passed"]
            evidence.validated(attempt,validation)
            grouped[budget].append((execution,report,validation))
            runs.append((execution,report,validation))
            if not report["passed"] or not validation["passed"]:
                failures.append(dict(run_id=run_id,error=report["error"],
                    holding_validation_passed=validation["holding"]["passed"]))
            if policy == "native_ndu" and report["passed"]:
                mark = purity_mark(store,inputs,execution.processes,meter)
                parser_negatives.extend(dict(run_id=run_id,**row) for row in
                    rejected_output_cases(execution,include_contradictory_state=budget==MAC_BUDGETS[0]))
                require_pure(mark,store,inputs,execution.processes,meter)

    # Planning has ended. The audit never becomes an input to an earlier or later
    # deployment decision; all 27 prespecified executions have closed or failed.
    for budget in MAC_BUDGETS:
        reports = [report for _,report,_ in grouped[budget]]
        if not all(report["passed"] for report in reports):
            comparisons.append(dict(mac_budget=budget,passed=False,reason="incomplete execution set"))
            continue
        graph = build_audit(budget,reports)
        audit_directory = public/f"audit_{budget}"
        try:
            result, receipt = native.solve(graph,audit_directory)
            write(audit_directory/"GRAPH.json",canonical(graph)+b"\n")
            summary = summarize(graph,result,reports)
            summary.update(passed=True,native_receipt=receipt)
            write(audit_directory/"COMPARISON.json",canonical(summary)+b"\n")
            comparisons.append(summary)
        except Exception as error:
            item = dict(mac_budget=budget,passed=False,phase="offline_value_audit",
                        error=dict(type=type(error).__name__,message=str(error)[:512]))
            failures.append(item)
            comparisons.append(item)

    before_reference = {kind:row.copy() for kind,row in meter.rows.items()}
    reference_began = time.perf_counter()
    references = direct_reference(store,inputs)
    reference_seconds = time.perf_counter()-reference_began
    private_torch_save(private/"SOURCE_DIRECT_REFERENCES.pt",references)
    reference_cost = {kind:{axis:value-before_reference[kind][axis] for axis,value in row.items()}
                      for kind,row in meter.rows.items()}
    reference_checks = {report["run_id"]:reference_comparison(execution,references)
                        for execution,report,_ in runs if report["passed"]}

    fault = ControllerRun(store,inputs,meter,1_300_000,"priority_image_text_speech","admitted_fault",
        private/"admitted_fault",public/"admitted_fault",freeze["source_manifest"]["sha256"],native)
    fault_attempt = evidence.begin(fault)
    first_linear = next(module for module in store.models["image"].stem.modules() if isinstance(module,nn.Linear))

    def injected_failure(module,args):
        raise RuntimeError("prespecified admitted first-linear failure")

    hook = first_linear.register_forward_pre_hook(injected_failure)
    try:
        fault_report = fault.execute()
    finally:
        hook.remove()
    evidence.returned(fault_attempt,fault_report)
    owner_before_retry = fault.owner.inspect("admitted_fault")
    if fault_report["passed"] or owner_before_retry["run"]["used_operations"] != 3:
        raise ValueError("actual fault did not occur after setup, decision and model admissions")
    quoted = dict(zip(AXES,NEXT_COST["image.initialize"]))
    actual_debit = {axis:owner_before_retry["run"]["initial"][axis]-owner_before_retry["run"]["remaining"][axis] for axis in AXES}
    statuses = {row["process_id"]:row["status"] for row in owner_before_retry["processes"]}
    if actual_debit != quoted or statuses["image"] != "failed" or statuses["controller"] != "failed":
        raise ValueError("failed physical attempt refunded a reservation or left a reusable frontier")
    calls = sum(row["neural_calls"] for row in fault_report["observed_model_counters"].values())
    if calls != 1:
        raise ValueError("fault fixture did not actually enter the neural model exactly once")
    retry_rejected = False
    retry_counters_before = {kind:row.copy() for kind,row in meter.rows.items()}
    try:
        fault.dispatch(0)
    except ValueError:
        retry_rejected = True
    retry_counters_after = {kind:row.copy() for kind,row in meter.rows.items()}
    if (not retry_rejected or fault.owner.inspect("admitted_fault") != owner_before_retry
            or retry_counters_before != retry_counters_after):
        raise ValueError("failed controller retried or changed the shared ledger")
    evidence.validated(fault_attempt,dict(passed=True,expected_admitted_failure=True,
                                        retry_caused_no_new_physical_calls=True))

    same_sources = all(dict(bytes=(repo/name).stat().st_size,sha256=sha((repo/name).read_bytes())) == row
                       for name,row in identities.items())
    private_files_unchanged = all(sha(store.read(name)) == record["sha256"]
                                  for name,record in store.manifest["files"].items())
    manifest_unchanged = sha((store.private_inputs/"INPUT_MANIFEST.json").read_bytes()) == INPUT_MANIFEST_SHA256
    native._verify()
    source_and_input_unchanged = (same_sources and private_files_unchanged and manifest_unchanged
        and sha(freeze_path.read_bytes()) == args.expected_run_freeze_sha256
        and parameters_before == store.parameter_digests() and raw_before == tree_digest(inputs))
    rng_preserved = torch.equal(rng_before,torch.get_rng_state())
    meter.close()
    recovery["meter_closed"] = True
    if not source_and_input_unchanged or not rng_preserved:
        raise ValueError("qualification changed a frozen source, model, input or global RNG")
    private_torch_save(private/"ACTUAL_STATES_AND_OUTPUTS.pt",dict(
        states={report["run_id"]:{kind:process.payload for kind,process in execution.processes.items()}
                for execution,report,_ in runs},
        emissions={report["run_id"]:execution.emissions for execution,report,_ in runs},
        offline_references=references))
    if not torch.equal(rng_before,torch.get_rng_state()):
        raise ValueError("private serialization changed the global Torch RNG")
    if not failures and len(parser_negatives) != 16:
        raise ValueError("not all sixteen frozen malformed-result probes were recorded")
    result = dict(schema="hepta.holding-completion-control-qualification.v1",passed=not failures,
        source_freeze_sha256=freeze["source_manifest"]["sha256"],run_freeze_sha256=args.expected_run_freeze_sha256,
        holding_source_freeze_sha256=HOLDING_SOURCE_FREEZE_SHA256,
        holding_qualification_sha256=HOLDING_ACTUAL_QUALIFICATION_SHA256,
        native_binary=freeze["native_binary"],source_and_input_unchanged=source_and_input_unchanged,
        all_policy_runs=[dict(run_id=report["run_id"],policy=report["policy"],mac_budget=report["mac_budget"],
            passed=report["passed"],validation=validation,completed=report["completed"],
            final_progress=report["final_progress"],setup_fee_ticks=report["setup_fee_ticks"],
            deployment_completed_operations=report["deployment_completed_operations"],
            native_gap_upper=report["native_gap_upper"],wall_seconds=report["wall_seconds"],
            action_sequence=[row["action"] for row in report["slots"]]) for _,report,validation in runs],
        failures=failures,comparisons=comparisons,native_invocations=native.calls,
        malformed_native_outputs_rejected=parser_negatives,reference_checks=reference_checks,
        declared_malformed_result_probes=16,actual_run_preservation=evidence.summary(),
        offline_reference_seconds=reference_seconds,offline_reference_neural_cost=reference_cost,
        fault=dict(actual_neural_calls=calls,quoted_reservation=quoted,actual_debit=actual_debit,
            statuses=statuses,retry_rejected=retry_rejected,operations_spent=3,
            retry_neural_counters_before=retry_counters_before,retry_neural_counters_after=retry_counters_after,
            failed_attempt_is_outside_successful_quotient=True),
        entire_experiment_neural_counters=meter.rows,global_torch_rng_preserved=rng_preserved,
        model_loading_seconds=loading_seconds,elapsed_seconds=time.perf_counter()-began,
        capabilities=CAPABILITIES,three_independent_requests=True,training_steps=0,
        unit="declared completion and holding CU, not semantic quality",variance_on_each_modeled_edge=0,
        all_three_budgets_are_development_observations=True,
        native_beating_any_baseline_is_not_a_pass_requirement=True,
        environment=dict(python=sys.version,torch=torch.__version__,affinity=sorted(os.sched_getaffinity(0)),
            torch_threads=torch.get_num_threads(),torch_interop_threads=torch.get_num_interop_threads(),
            per_process_inherited_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    write(public/"QUALIFICATION.json",canonical(result)+b"\n")
    print(json.dumps(dict(passed=result["passed"],policy_runs=len(runs),failures=len(failures),
                          native_invocations=native.calls,elapsed_seconds=result["elapsed_seconds"])))
    return 0 if result["passed"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",required=True)
    parser.add_argument("--run-freeze",required=True)
    parser.add_argument("--expected-run-freeze-sha256",required=True)
    parser.add_argument("--private-inputs",required=True)
    parser.add_argument("--native",required=True)
    parser.add_argument("--public-output",required=True)
    parser.add_argument("--private-output",required=True)
    args = parser.parse_args()
    recovery, code = {}, 1
    try:
        code = execute(args,recovery)
    except Exception as error:
        trace = traceback.format_exc()
        evidence = recovery.get("evidence")
        preservation_errors = [] if evidence is None else evidence.preserve_pending()
        report = dict(schema="hepta.holding-completion-control-qualification.v1",passed=False,
            incomplete_qualification=True,error=dict(type=type(error).__name__,message=str(error)[:1024]),
            run_freeze_sha256=recovery.get("run_freeze_sha256"),
            source_freeze_sha256=recovery.get("source_freeze_sha256"),
            actual_run_preservation=[] if evidence is None else evidence.summary(),
            preservation_errors=preservation_errors,
            whole_experiment_neural_counters=None if recovery.get("meter") is None else recovery["meter"].rows,
            partial_evidence_is_not_transactional_crash_recovery=True,
            private_tensors_or_raw_values_published=False)
        public = recovery.get("public")
        if public is not None:
            # Existing primary evidence is immutable even when a later step fails.
            target = public/"QUALIFICATION.json"
            if target.exists():
                target = public/"UNHANDLED_FAILURE.json"
            try:
                with target.open("x") as stream:
                    json.dump(report,stream,sort_keys=True,indent=2,allow_nan=False)
                    stream.write("\n")
                with (public/"UNHANDLED_TRACEBACK.log").open("x") as stream:
                    stream.write(trace)
            except OSError as save_error:
                report["failure_report_write_error"] = str(save_error)
        print(json.dumps(dict(passed=False,error=report["error"],
            preserved_attempts=len(report["actual_run_preservation"]),preservation_errors=preservation_errors)))
        sys.stderr.write(trace)
    finally:
        evidence = recovery.get("evidence")
        if evidence is not None:
            evidence.preserve_pending()
        if recovery.get("meter") is not None and not recovery.get("meter_closed",False):
            recovery["meter"].close()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
