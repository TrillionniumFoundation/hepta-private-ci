"""One pre-registered native process case; no old reference or Picard rerun."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

from . import state_router as router
from .native_renewal import durable_json, exception_record, require, require_unoptimized
from .process_checks import admission_probe, expected_failure, final_workers, overlap_gate
from .process_identity import IdentityMap
from .process_owner import PARALLEL_PROTOCOL_SHA, ProcessSession
from .process_pool import ProcessPool
from .process_reference import BoundReference
from .process_trajectory import execute
from .qualify_edit_admission import plain
from .qualify_state_router_native import metrics, observed_counts
from .semantic_storage import _read, encoded, read_trace
from .state_router_native_support import (PROTOCOL_COMMIT, SemanticTrace, TimedJournal,
    caches, finish_checked, source_package)

PARALLEL_PROTOCOL = "research/cell_federation/hcsn_state_router/PARALLEL_PROTOCOL.json"


@contextmanager
def measured(phases, name):
    began,cpu,completed = time.perf_counter_ns(),time.process_time_ns(),False
    try:
        yield
        completed = True
    finally:
        phases[name] = dict(wall_ns=time.perf_counter_ns()-began,
            parent_process_cpu_ns=time.process_time_ns()-cpu,completed=completed)


def pool_snapshot(pool):
    if pool is None:
        return None
    return dict(mode=pool.mode,fault=pool.fault,nonce=pool.nonce,owner=pool.owner,contract=pool.contract,
        closed=pool.closed,failed=pool.failed,fully_returned_batches=pool.tasks,
        last_failure=pool.last_failure,cleanup_errors=list(pool.cleanup_errors),
        observed_slots=[dict(slot=slot.number,pid=slot.process.pid,returncode=slot.process.poll(),
            sealed_tasks=slot.sealed,stdout_EOF=slot.eof,read_bytes=slot.read_bytes,
            frame_count=slot.reader.frames,decode_error=slot.decode_error,
            last_complete_response=slot.last_result) for slot in pool.slots],
        absent_or_partial_responses_do_not_imply_zero_native_work=True)


def pool_control(pool):
    value,raw,_ = _read(pool.output/"POOL_RESULT.json",1024*1024)
    require(encoded(value) == encoded(pool.final_report),"process pool control readback")
    return dict(path="workers/POOL_RESULT.json",bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        worker_group_cpu_complete=value["worker_group_cpu_complete"],
        reaped_worker_group_user_cpu_seconds=value["observed_reaped_worker_group_user_cpu_seconds"],
        reaped_worker_group_system_cpu_seconds=value["observed_reaped_worker_group_system_cpu_seconds"],
        pool_wall_ns_through_ipc_readback=value["pool_wall_ns_through_ipc_readback"],
        pool_parent_cpu_ns_through_ipc_readback=value["parent_cpu_ns_through_ipc_readback"],
        pool_clock_starts_after_ipc_object_initialization=True,
        complete_constructor_and_shutdown_cost_in_enclosing_case=True,
        ipc_events=value["ipc_events"],ipc_journal_costs=value["ipc_journal_costs"])


def require_process_sources(root, sources):
    files = sources["manifest"]["files"]
    names = ("process_wire.py","process_worker.py","process_pool.py","process_owner.py",
             "process_reference.py","process_identity.py","process_checks.py","process_trajectory.py",
             "qualify_state_router_process.py","run_state_router_process_suite.py")
    require(all("tools/hcsn/direct_stem_20261227/hia_renewal/"+name in files for name in names)
            and PARALLEL_PROTOCOL in files
            and "research/cell_federation/hcsn_state_router/PARALLEL_REFINEMENT.md" in files,
            "complete new process execution source inventory")
    require(hashlib.sha256((root/PARALLEL_PROTOCOL).read_bytes()).hexdigest() == PARALLEL_PROTOCOL_SHA,
            "unchanged prospective process protocol")


def qualify(output, source_commit, reference_archive, fault="none"):
    require_unoptimized()
    require(fault in ("none","missing","duplicate","timeout"),"registered process case")
    started,cpu = time.perf_counter_ns(),time.process_time_ns()
    output = Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    root = Path(__file__).resolve().parents[4]
    owner = pool = journal = reference = None
    phases,progress,cache_records = {},{},{"process_start":caches()}
    counts,trace = metrics(),SemanticTrace()
    try:
        with measured(phases,"source_and_owner_setup"):
            sources = source_package(root,source_commit)
            require_process_sources(root,sources)
            journal = TimedJournal(output)
            pool = ProcessPool(output/"workers","native",source_commit=source_commit,
                               max_tasks=128 if fault=="none" else 1,fault=fault)
            owner = ProcessSession(pool)
            progress["owner_contracts_created"] = 1
        with measured(phases,"recorded_reference_validation"):
            loading_cache_before = caches()
            reference = BoundReference(reference_archive,root,owner.contract)
            identities = IdentityMap(reference.trace,owner.contract)
            require(caches() == loading_cache_before,"recorded reference unexpectedly changed exp cache")
            durable_json(output/"REFERENCE_BINDING.json",plain(reference.summary()))
        with measured(phases,"worker_boot"):
            boots = owner.start_workers()
        plan = dict(schema="hepta.hcsn.state-router.process-case-plan.v1",source_commit=source_commit,
            mathematical_protocol_commit=PROTOCOL_COMMIT,process_protocol_sha256=PARALLEL_PROTOCOL_SHA,
            execution_contract=owner.contract.execution_record,contract_identity=owner.contract.identity,
            numerical_contract=owner.contract,owner_label=owner.snapshot().owner_label,
            fault=fault,python=sys.version,platform=platform.platform(),source_manifest_sha256=sources["manifest_sha256"],
            source_files=len(sources["manifest"]["files"]),actual_worker_boots=boots,
            reference=reference.summary(),expected_native_scalar_calls=512 if fault=="none" else 2,
            expected_independent_integer_checks=256 if fault=="none" else 0,
            new_reference_backend_evaluations=0,new_fixed_point_local_evaluations=0)
        durable_json(output/"PLAN.json",plain(plan))
        journal.append("plan",plan)
        if fault == "none":
            with measured(phases,"admission_probe"):
                progress["admission_probe_attempts"] = 1
                probe = admission_probe(journal,trace)
                progress["admission_probes_returned"] = 1
            cache_records["main_start"] = caches()
            with measured(phases,"main_trajectory"):
                result = execute(owner,pool,journal,trace,reference.points,counts)
            progress["main_numerical_checks_passed"] = True
            with measured(phases,"worker_close"):
                pool.close()
            result["reference_admission_probe"] = probe
        else:
            cache_records["main_start"] = caches()
            with measured(phases,"registered_failure_probe"):
                result = expected_failure(owner,pool,journal,trace,fault)
            progress["expected_failure_state_checks_passed"] = True
        cache_records["trajectory_end"] = caches()
        with measured(phases,"full_trace_publication_and_comparison"):
            semantics = trace.finish(output)
            actual,_ = read_trace(output/"SEMANTIC.json")
            comparison = identities.compare(actual,scope="actual_process_trajectory") if fault=="none" else None
            progress["full_semantic_comparison_passed"] = comparison is not None
        with measured(phases,"independent_native_prefix_readback"):
            native_returns = final_workers(pool,identities,fault=fault)
            control = pool_control(pool)
        progress["independent_native_prefix_readback_passed"] = True
        if fault == "none":
            with measured(phases,"natural_overlap_gate"):
                result["parallel_observation"] = overlap_gate(pool)
        with measured(phases,"source_recheck"):
            require(source_package(root,source_commit) == sources,"process source changed during execution")
        with measured(phases,"main_journal_finalization"):
            events = finish_checked(journal,"scientific_checks_completed")
        cache_work = {name:dict(actual_interval_recomputations=cache_records["trajectory_end"][name]["misses"]-
            cache_records["main_start"][name]["misses"],cache_hits=cache_records["trajectory_end"][name]["hits"]-
            cache_records["main_start"][name]["hits"]) for name in cache_records["main_start"]}
        actual_scalars = sum(item["actual_scalar_returns"] for item in native_returns)
        require(actual_scalars == (512 if fault=="none" else 2),"complete actual native case denominator")
        require(counts["integer_checks_returned"] == (256 if fault=="none" else 0),
                "complete actual independent host integer denominator")
        result.update(schema="hepta.hcsn.state-router.process-qualification.v1",passed=True,
            source_commit=source_commit,fault=fault,contract_identity=owner.contract.identity,
            process_protocol_sha256=PARALLEL_PROTOCOL_SHA,reference=reference.summary(),
            semantic_trace=semantics,comparison=comparison,native_returns=native_returns,
            actual_native_scalar_returns=actual_scalars,
            actual_independent_integer_checks=counts["integer_checks_returned"],
            actual_reference_backend_evaluations=0,new_fixed_point_local_evaluations=0,
            observed=observed_counts(counts),pool_control=control,events=events,journal_costs=journal.costs(),
            phase_costs=phases,cache_states=cache_records,main_cache_work=cache_work,progress=progress,
            measured_wall_ns_through_final_checks=time.perf_counter_ns()-started,
            parent_process_cpu_ns_through_final_checks=time.process_time_ns()-cpu,
            final_control_publication_and_exit_cost_in_suite=True,phase_intervals_overlap=False,
            layer_costs_and_worker_intervals_overlap=True,physical_process_path=True,
            native_instruction_overlap_claim=False,training_speedup_claim=False,
            manually_scheduled_function_edits=True,online_learned_weights=False,
            semantic_utility_measured=False,foundation_weights_trained=False,
            new_native_codegen=False,external_costs_complete=False)
        durable_json(output/"QUALIFICATION.json",plain(result))
        return plain(result)
    except BaseException as error:
        retention = []
        if pool is not None and not pool.closed:
            try:
                with measured(phases,"failure_worker_abort"):
                    pool.abort()
            except BaseException as cleanup:
                retention.append(exception_record(cleanup))
        failure = dict(schema="hepta.hcsn.state-router.process-failure.v1",passed=False,
            source_commit=source_commit,fault=fault,exception=exception_record(error),
            actual_owner=None if owner is None else owner.snapshot(),
            actual_histories=None if owner is None else owner.histories(),
            observed=observed_counts(counts),pool=pool_snapshot(pool),completed_or_partial_phases=phases,
            progress=progress,retention_errors=retention,cache_states=dict(cache_records,at_failure=caches()),
            reference=None if reference is None else reference.summary())
        if journal is not None:
            try:
                if not journal.closed and not journal.failed:
                    journal.append("failed",failure)
                    finish_checked(journal,"failed")
                else:
                    journal.close()
            except BaseException as cleanup:
                retention.append(exception_record(cleanup))
            failure.update(events=journal.snapshot(),journal_costs=journal.costs())
        failure.update(measured_wall_ns=time.perf_counter_ns()-started,
                       parent_process_cpu_ns=time.process_time_ns()-cpu)
        durable_json(output/"FAILURE.json",plain(failure))
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--reference-archive",required=True)
    parser.add_argument("--fault",choices=("none","missing","duplicate","timeout"),default="none")
    args=parser.parse_args()
    report=qualify(args.output,args.source_commit,args.reference_archive,args.fault)
    print(json.dumps(dict(passed=report["passed"],fault=report["fault"],
        actual_native_scalar_returns=report["actual_native_scalar_returns"],
        actual_independent_integer_checks=report["actual_independent_integer_checks"]),sort_keys=True))
