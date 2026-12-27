"""CPU600 application entry for the fixed shared-task export and graph rebuild."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
import warnings
from task_cpu600_frames import (need, pin, canonical, unique, IndexedArchive)
from task_cpu600_journal import Journal
import task_cpu600_runtime as runtime

MODULES = ("english_pair_math","english_pair_fit","english384_head_export",
           "english_pair_reference","common_clock_reference","common_clock_graph",
           "common_clock_inputs","task_rebuild_inputs","task_rebuild_structure",
           "task_rebuild_values","task_rebuild_run")
PIPELINE = {
    "TASK_MASTER.json","TASK_HEAD_left.json","TASK_HEAD_right.json",
    "TASK_EXPORT_left.json","TASK_EXPORT_right.json","TASK_EXPORT_RESULT.json",
    "TASK_SUPERVISION_ADMISSION.json","TASK_PACKET_RETURNS.json",
    "FIT_TASK_SCORES_NEW.json","COMMON_CLOCK_GRAPH.json","GRAPH_ISOMORPHISM.json",
    "ZERO_RISK_CONTINUATIONS.json","COMMON_CLOCK_TEACHER.json",
    "SHARED_PUBLIC_POLICY.json","COMMON_CLOCK_SELECTED_POLICY.json",
    "VALUE_COMPARISON.json","TASK_REBUILD_WORK.json"}
OUTER = {"RUNTIME_BEFORE.json","INVOCATION_INTENT.json","ADAPTER_RESULT.json",
         "SUMMARY.json","SCIENCE_STATE.json","RUNTIME_OBSERVATIONS.json",
         "RESULT.json","OUTPUT_MANIFEST.json"}
NORMAL = PIPELINE | OUTER


def decode(raw):
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def failure(exc):
    return {"type":type(exc).__name__,"message":str(exc)[:2000]}


def import_core(name, source, pins, budget):
    need(name in MODULES and name not in sys.modules, "one original-source module import")
    path = source/(name+".py")
    raw,_ = budget.read(path,512<<10,pins[name+".py"])
    spec = importlib.util.spec_from_file_location(name,str(path))
    need(spec is not None and spec.loader is not None, "pinned module specification")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module


def main(ctx):
    budget, source, workdir = ctx["budget"],ctx["source"],ctx["workdir"]
    source_bytes, source_pins = ctx["source_bytes"],ctx["source_pins"]
    record = {"schema":"hepta.FIT64.task-cpu600-application.v2","passed":False,
              "first_error":None,"late_errors":[],"core_attempts":0,"core_returns":0,
              "adapter":{},"logical_before":{},"logical_after":{},
              "runtime_before":{},"runtime_after":{},"runtime_same":False,
              "source_after":{},"physical_inputs_after":{},
              "journal_work":{},"logical_output_attempts":{}}
    journal = None
    after_archive = None
    before_archive = None
    freeze_pin = pin(source_bytes["SOURCE_FREEZE.json"])
    original_pins = None
    summary = None
    binding = None

    def remember(exc):
        item = failure(exc)
        if record["first_error"] is None:
            record["first_error"] = item
        else:
            record["late_errors"].append(item)

    def persist(name, value, cap=16<<20):
        raw = value if type(value) is bytes else canonical(value)
        need(name in NORMAL and name not in record["logical_output_attempts"],
             "declared single logical output attempt")
        record["logical_output_attempts"][name] = {"pin":pin(raw),"complete":False}
        receipt = journal.persist(name,raw,cap)
        record["logical_output_attempts"][name]["complete"] = True
        return receipt

    def fresh_after():
        nonlocal after_archive
        if after_archive is None:
            raw,row = budget.read(ctx["input_root"]/"data.frames",4<<20,ctx["physical"]["data.frames"])
            record["physical_inputs_after"]["data.frames"] = row
            need(row == ctx["physical_before"]["data.frames"],
                 "same physical data container before and after")
            after_archive = IndexedArchive(raw,ctx["data_pins"],8<<20,12<<20,
                                           budget.tick,ctx["codec_work"])
        return after_archive

    def read_original(name, after=False):
        need(name in original_pins, "only270 original names")
        if after:
            budget.finalizing = True
        archive = fresh_after() if after else before_archive
        raw = archive.read("raw_fit/"+name)
        target = record["logical_after"] if after else record["logical_before"]
        need(name not in target, "one whole logical original read in each direction")
        target[name] = pin(raw)
        need(target[name] == original_pins[name], "exact original logical member pin")
        if after:
            need(target[name] == record["logical_before"][name],
                 "same raw original bytes in independently re-read container")
        return raw

    try:
        need(type(ctx["binding"]) is dict
             and ctx["binding"]["schema"] == "hepta.FIT64.task-cpu600-execution-destination.v2"
             and ctx["binding"]["binding_mode"] == "normal-router-owned-at-execution"
             and ctx["binding"]["task_source_version"] == 2
             and ctx["binding"]["task_id"] == "ndu-colab-ndu272-cpu600-282018-v2"
             and ctx["execution_binding"]["task_id"] == ctx["binding"]["task_id"]
             and ctx["execution_binding"]["expected_provision_key"] == ctx["binding"]["provision_key"]
             and ctx["execution_binding"]["identity"] == ctx["provider"]["resources"]["identity"]
             and ctx["execution_binding"]["router_binding"] == ctx["provider"]["input"]["router_binding"],
             "same v2 declared task and observed original provider execution")
        spec = decode(source_bytes["INPUTS.json"])
        inventory = decode(source_bytes["SAVED_INPUTS.json"])
        migration = decode(source_bytes["DATA_MIGRATION_INVENTORY.json"])
        need(spec["schema"] == "hepta.FIT64.task-cpu600-inputs.v2"
             and spec["original_inventory"] == pin(source_bytes["SAVED_INPUTS.json"])
             and spec["migration"] == pin(source_bytes["DATA_MIGRATION_INVENTORY.json"]),
             "fixed original data inventories")
        original_pins = inventory["original_pins"]
        need(len(original_pins) == 270 and migration["payload_count"] == 272
             and migration["payload_bytes"] == 10825509
             and {row["logical_name"]:row["pin"] for row in migration["files"]} == ctx["data_pins"],
             "272 exact original logical members, no new data")
        for name, field in (
            ("SHARED_TASK_HEAD_SCALED_CANDIDATE.json","candidate"),
            ("SHARED_TASK_HEAD_SCALED_RESULT.json","construction_result"),
            ("PUBLIC_TASK_SUPERVISION.json","supervision"),
            ("TASK_REBUILD_OBJECTIVE.json","objective"),
            ("TASK_REBUILD_NORMALIZATION.json","normalization")):
            need(pin(source_bytes[name]) == spec[field], "fixed declared source data:"+name)
        construction = decode(source_bytes["SHARED_TASK_HEAD_SCALED_RESULT.json"])
        need(construction["complete"] is True and construction["Gram_solves"] == 0
             and construction["optimizer_updates"] == 0
             and construction["scale_selection_uses_labels"] is False
             and construction["candidate"] == decode(source_bytes["SHARED_TASK_HEAD_SCALED_CANDIDATE.json"]),
             "unchanged sealed geometry-only K1024 successor")
        before_archive = IndexedArchive(ctx["data_raw"],ctx["data_pins"],8<<20,12<<20,
                                        budget.tick,ctx["codec_work"])
        old = {name:before_archive.read("old_values/"+name)
               for name in ("COMMON_CLOCK_GRAPH.json","COMMON_CLOCK_TEACHER.json")}
        modules = {name:import_core(name,source,source_pins,budget) for name in MODULES}
        need(set(original_pins) == set(modules["common_clock_inputs"].NAMES),
             "exact original270 loader names")
        journal = Journal(workdir,NORMAL,budget.tick,record["journal_work"])
        budget.sync_directory(workdir)
        runtime.snapshot(budget,source,ctx["script"],record["runtime_before"])
        runtime_receipt = persist("RUNTIME_BEFORE.json",record["runtime_before"],2<<20)
        runtime_pin = {key:runtime_receipt[key] for key in ("bytes","sha256")}
        binding = {"source_freeze":freeze_pin,"runtime_epoch_before":runtime_pin,
            "candidate":spec["candidate"],"construction_result":spec["construction_result"],
            "supervision":spec["supervision"],"original_inventory":spec["original_inventory"],
            "migration":spec["migration"],"CPU600_binding":ctx["binding"],
            "observed_execution_binding":ctx["execution_binding"],
            "external_router_and_bound_receipt_join_performed":False,
            "provider_before":ctx["provider"],
            "input_transport":"2physical containers /272 exact logical originals",
            "same_original_nominal_law_clock_cost":True,
            "scope":"frozen FIT64 successful-service law; shared-table values only"}
        persist("INVOCATION_INTENT.json",{
            "schema":"hepta.FIT64.task-cpu600-intent.v2","binding":binding,
            "planned_core_calls":1,"planned_task_exports":2,"planned_head_returns":96,
            "planned_original_input_members":272,"planned_core_inputs_each_direction":270,
            "planned_scalar_DP":1,"planned_fixed_table_DP":1,
            "shared_flow_cap":4096,"planned_max_flows":3494,
            "new_fit_Gram_encoder_critic_oracle_calls":0,
            "application_wall_work_final":[500,580],"provider_wall_seconds":600,
            "uncatchable_termination_preserves_only_durable_prefix":True},256<<10)

        def retain(name, raw):
            need(name in PIPELINE and type(raw) is bytes, "17 original pipeline output names")
            cap = (8<<20 if name in ("COMMON_CLOCK_GRAPH.json","COMMON_CLOCK_SELECTED_POLICY.json")
                   else 4<<20 if name in ("COMMON_CLOCK_TEACHER.json","SHARED_PUBLIC_POLICY.json")
                   else 2<<20 if name == "GRAPH_ISOMORPHISM.json"
                   else 1<<20 if name in ("TASK_PACKET_RETURNS.json","ZERO_RISK_CONTINUATIONS.json")
                   else 256<<10)
            return persist(name,raw,cap)

        admission = {"source_freeze":freeze_pin,"runtime_epoch_before":runtime_pin,
                     "common_clock_objective":spec["objective"],
                     "common_clock_normalization":spec["normalization"]}
        record["core_attempts"] = 1
        returned = modules["task_rebuild_run"].run_task_rebuild(
            original_pins,read_original,retain,budget.tick,lambda:budget.tick(final=True),
            record["adapter"],admission,source_bytes["SHARED_TASK_HEAD_SCALED_CANDIDATE.json"],
            source_bytes["PUBLIC_TASK_SUPERVISION.json"],
            old["COMMON_CLOCK_GRAPH.json"],old["COMMON_CLOCK_TEACHER.json"])
        record["core_returns"] = 1
        need(returned is record["adapter"] and returned["complete"] is True
             and returned["first_error"] is None
             and returned["actual_work"]["task_typed_exports"] == 2
             and returned["actual_work"]["task_reader_calls"] == 96
             and returned["actual_work"]["task_projection_multiplies"] == 147456
             and returned["actual_work"]["independent_task_dot_multiplies"] == 36864
             and returned["actual_work"]["saved_packet_score_joins"] == 256
             and set(returned["outputs"]) == PIPELINE, "complete original scientific interface")
        persist("ADAPTER_RESULT.json",returned)
        comparison = returned["records"]["comparison"]
        summary = {"schema":"hepta.FIT64.task-cpu600-science-summary.v2",
            "core_complete":True,"binding":binding,"actual_work":returned["actual_work"],
            "clock_work":returned["clock_work"],
            "minimum_full_margin_ticks":returned["records"]["task_returns"][
                "minimum_full_signed_margin_ticks"],
            "error_mass_by_side_then_level":returned["records"]["task_returns"][
                "error_mass_by_side_then_level"],
            "old_error_mass_by_side_then_level":returned["records"]["task_returns"][
                "old_saved_error_mass_by_side_then_level"],
            "graph":returned["records"]["new_graph"]["graph_totals"],
            "graph_isomorphism_checks":returned["records"]["graph_structure"]["checks"],
            "zero_continuation_checks":returned["records"]["zero_continuations"]["checks"],
            "fixed_LR_old_and_new":comparison["fixed_programs"]["fixed_LR_emit"],
            "queried":comparison["queried"],
            "constrained_program_unions":comparison["constrained_program_unions"],
            "new_native_critic_supplied":False,"Rust_or_Cell_execution":False,
            "production_adopted":False,"requires_final_provider_and_Root_acceptance":True}
        persist("SUMMARY.json",summary,256<<10)
    except BaseException as exc:
        remember(exc)
    finally:
        budget.finalizing = True
        try:
            if before_archive is not None:
                archive = fresh_after()
                for name in ("COMMON_CLOCK_GRAPH.json","COMMON_CLOCK_TEACHER.json"):
                    logical = "old_values/"+name
                    if logical in before_archive.reads and logical not in archive.reads:
                        raw = archive.read(logical)
                        need(pin(raw) == before_archive.reads[logical], "same old value bytes after use")
                if record["adapter"].get("complete") is True:
                    record["before_inventory_complete"] = before_archive.complete()
                    record["after_inventory_complete"] = archive.complete()
                    need(record["logical_before"] == record["logical_after"]
                         and len(record["logical_before"]) == 270,
                         "270 actual original logical reads both directions")
        except BaseException as exc:
            remember(exc)
        try:
            raw,row = budget.read(ctx["input_root"]/"source.frames",4<<20,
                                  ctx["physical"]["source.frames"])
            record["physical_inputs_after"]["source.frames"] = row
            need(row == ctx["physical_before"]["source.frames"],
                 "same complete physical source container")
            archive = IndexedArchive(raw,source_pins,512<<10,2<<20,
                                     budget.tick,ctx["codec_work"])
            for name in sorted(source_pins):
                recovered = archive.read(name)
                need(recovered == source_bytes[name], "same original source member after use")
                _,observed = budget.read(source/name,512<<10,source_pins[name],keep=False)
                record["source_after"][name] = observed
                need(observed == ctx["source_before"][name],
                     "same materialized source/parameter bytes and metadata")
            record["source_inventory_after"] = archive.complete()
            need({p.name for p in source.iterdir()} == set(source_pins)
                 and {p.name for p in ctx["input_root"].iterdir()} == set(ctx["physical"]),
                 "exact source and physical input namespaces")
            for name in ("hepta-input-attestation.json","hepta-process-resources.json"):
                _,observed = budget.read(workdir/name,65536,ctx["provider_before"][name]["pin"],False)
                need(observed == ctx["provider_before"][name], "unchanged provider receipt during child")
            _,script_after = budget.read(ctx["script"],262144,ctx["script_before"]["pin"],False)
            need(script_after == ctx["script_before"], "same submitted application code after work")
            record["source_unchanged"] = True
        except BaseException as exc:
            record["source_unchanged"] = False
            remember(exc)
        try:
            if record["runtime_before"].get("complete") is True:
                runtime.snapshot(budget,source,ctx["script"],record["runtime_after"])
                record["runtime_same"] = runtime.same(record["runtime_before"],record["runtime_after"])
            record["resources_final"] = budget.observe_resources()
            need(record["resources_final"]["nice"] >= 15
                 and record["resources_final"]["affinity"] == ctx["provider"]["resources"]["affinity"],
                 "same CPU600 affinity/nice contract")
            need(record["resources_final"]["rlimits"] == ctx["observed_rlimits"],
                 "provider process limits unchanged by scientific code")
        except BaseException as exc:
            remember(exc)

    record["passed"] = (record["first_error"] is None and record["runtime_same"] is True
        and record.get("source_unchanged") is True
        and record["core_attempts"] == record["core_returns"] == 1
        and record["adapter"].get("complete") is True
        and len(record["logical_before"]) == len(record["logical_after"]) == 270)
    try:
        if journal is not None and not journal.poisoned:
            if summary is None:
                summary = {"schema":"hepta.FIT64.task-cpu600-science-summary.v2",
                           "core_complete":record["adapter"].get("complete",False),
                           "first_error":record["first_error"],"actual_work":
                           record["adapter"].get("actual_work",{}),"binding":binding}
                persist("SUMMARY.json",summary,256<<10)
            adapter_output = journal.expected.get("ADAPTER_RESULT.json")
            state_view = {"core_attempts":record["core_attempts"],"core_returns":record["core_returns"],
                "adapter_record":adapter_output,
                "partial_adapter":record["adapter"] if adapter_output is None else None,
                "first_error":record["first_error"],"late_errors":record["late_errors"]}
            persist("SCIENCE_STATE.json",state_view)
            persist("RUNTIME_OBSERVATIONS.json",{"before":record["runtime_before"],
                "after":record["runtime_after"],"same":record["runtime_same"],
                "desktop_runtime_admitted":False},4<<20)
            result_view = {key:value for key,value in record.items()
                           if key not in ("adapter","runtime_before","runtime_after")}
            result_view["science_state"] = journal.expected.get("SCIENCE_STATE.json")
            result_view["runtime_observations"] = journal.expected.get("RUNTIME_OBSERVATIONS.json")
            result_view["application_io_before_terminal_outputs"] = dict(budget.work)
            result_view["provider_final_receipt_pending_until_child_exit"] = True
            persist("RESULT.json",result_view,4<<20)
            members = dict(journal.expected)
            if record["passed"]:
                need(set(members) == NORMAL-{"OUTPUT_MANIFEST.json"},
                     "24 complete exact logical output members")
            persist("OUTPUT_MANIFEST.json",{
                "schema":"hepta.FIT64.task-cpu600-logical-outputs.v2","members":members,
                "application_passed_before_final_readback":record["passed"],
                "incomplete_names":[n for n,r in journal.rows.items() if not r["complete"]],
                "final_acceptance_requires_physical_index_provider_terminal_and_Root":True},128<<10)
    except BaseException as exc:
        record["passed"] = False
        remember(exc)

    verified = None
    try:
        if journal is not None:
            verified = journal.verify()
            need(not journal.poisoned and verified["complete"], "whole compressed durable prefix")
            if record["passed"]:
                need(set(journal.expected) == NORMAL, "25 exact durable logical outputs")
    except BaseException as exc:
        record["passed"] = False
        remember(exc)
    finally:
        if journal is not None:
            try:
                journal.close()
            except BaseException as exc:
                record["passed"] = False
                remember(exc)

    adapter = record["adapter"]
    stages = adapter.get("records",{})
    durable = {} if journal is None else dict(journal.expected)
    prefix = {"phases":adapter.get("phases",{}),"first_error":adapter.get("first_error"),
              "actual_work":adapter.get("actual_work",{}),
              "clock_work":adapter.get("clock_work"),
              "actual_task_exports":None,"actual_task_returns":None,
              "unpersisted_stage_record_pins":{}}
    if "TASK_EXPORT_RESULT.json" not in durable:
        prefix["actual_task_exports"] = stages.get("task_exports")
    if "TASK_PACKET_RETURNS.json" not in durable:
        prefix["actual_task_returns"] = stages.get("task_returns")
    if "ADAPTER_RESULT.json" not in durable and "SCIENCE_STATE.json" not in durable:
        for name,value in stages.items():
            try:
                prefix["unpersisted_stage_record_pins"][name] = pin(canonical(value))
            except BaseException as exc:
                prefix["unpersisted_stage_record_pins"][name] = {"serialization_failure":failure(exc)}
    index = {"schema":"hepta.FIT64.task-cpu600-container-index.v2",
        "complete":record["passed"],"identity":ctx["provider"]["resources"]["identity"],
        "code_sha256":ctx["provider"]["resources"]["code_sha256"],
        "binding":ctx["binding"],"observed_execution_binding":ctx["execution_binding"],
        "external_router_and_bound_receipt_join_performed":False,"source_freeze":freeze_pin,
        "provider_input_attestation_during_child":ctx["provider_before"]["hepta-input-attestation.json"],
        "provider_final_attestation_is_written_after_child":True,
        "journal":verified,"journal_rows":None if journal is None else journal.rows,
        "durable_logical_members":durable,
        "returned_logical_attempts":record["logical_output_attempts"],
        "failure_prefix":prefix,"first_error":record["first_error"],"late_errors":record["late_errors"],
        "before_logical_reads":record["logical_before"],"after_logical_reads":record["logical_after"],
        "physical_before":ctx["physical_before"],
        "physical_after":record["physical_inputs_after"],
        "source_before":ctx["source_before"],"source_after":record["source_after"],
        "codec_work":dict(ctx["codec_work"]),"journal_work":dict(record["journal_work"]),
        "application_io_before_index":dict(budget.work),"bootstrap":ctx["bootstrap"],
        "unpersisted_tail_is_not_complete":True,
        "uncatchable_termination_preserves_only_fsynced_files":True}
    index_receipt = None
    try:
        index_receipt = budget.write_new(workdir/"SCIENCE_INDEX.json",canonical(index),3<<20)
    except BaseException as exc:
        record["passed"] = False
        remember(exc)
    terminal = {"schema":"hepta.FIT64.task-cpu600-terminal-summary.v2",
        "passed":record["passed"],"complete":record["passed"],
        "first_error":record["first_error"],"late_errors":record["late_errors"],
        "core_attempts":record["core_attempts"],"core_returns":record["core_returns"],
        "task_id":ctx["binding"]["task_id"],"expected_provision_key":ctx["binding"]["provision_key"],
        "observed_execution_binding":ctx["execution_binding"],
        "external_router_and_bound_receipt_join_performed":False,
        "core_complete":adapter.get("complete",False),"actual_work":adapter.get("actual_work",{}),
        "clock_work":adapter.get("clock_work"),"complete_logical_outputs":len(durable),
        "journal_physical":None if verified is None else verified["physical"],
        "index_pin":None if index_receipt is None else index_receipt["intended"],
        "new_fit_Gram_encoder_critic_oracle_calls":0,
        "same_original_nominal_law_clock_cost":True,
        "new_native_critic_parameter_supplied":False,
        "production_adopted":False,"requires_provider_terminal_and_Root":True,
        "elapsed_seconds":time.monotonic()-budget.started}
    try:
        budget.write_new(workdir/"SCIENCE_SUMMARY.json",canonical(terminal),65536)
        budget.sync_directory(workdir)
        need(budget.work.get("opens",0) == budget.work.get("closes",0)
             and record["journal_work"].get("opens",0) == record["journal_work"].get("closes",0),
             "all application descriptors closed")
        need(sum((workdir/name).stat().st_size for name in
             ("science.frames","SCIENCE_INDEX.json","SCIENCE_SUMMARY.json",
              "hepta-input-attestation.json","hepta-process-resources.json")) <= 8<<20,
             "fixed aggregate output transport ceiling")
        budget.tick(final=True)
    except BaseException as exc:
        record["passed"] = False
        remember(exc)
    terminal["passed"] = terminal["complete"] = record["passed"]
    terminal["first_error"],terminal["late_errors"] = record["first_error"],record["late_errors"]
    terminal["application_io_final"] = dict(budget.work)
    terminal["journal_work_final"] = dict(record["journal_work"])
    print(canonical(terminal).decode("ascii"),flush=True)
    return 0 if record["passed"] else 1
