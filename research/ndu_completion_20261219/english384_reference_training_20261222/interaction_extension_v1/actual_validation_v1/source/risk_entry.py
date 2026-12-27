"""One pure-stdlib K256 single-cross parameter acceptance; original exporters."""
import importlib.util
from __main__ import (Path,sys,os,time,json,ROOT,ORIGINAL,SOURCE,OUTPUT,AUTH,PYTHON,
    WORK,FINAL,STARTED,RECORD,IO,CLEANUP,CREATED,SETUP_TOKEN,need,error,decode,pin,
    canonical,source_snapshot,read_file,check_authority,free_observe,fsync_directory,
    clock,persist,tick)
import risk_runtime

POLICY_OUTPUT = Path("/dev/shm/ndu-fit64-risk-oracle-run-282018167c22-v2/run_v1")
NATIVE_COUNT = 18
MODULES = ("english_pair_math", "english_pair_fit", "english_critic_conditioned",
           "english_critic_certificates", "english384_head_export",
           "single_cross_critic_scores", "exact_policy_inputs", "exact_policy_readout")
CORE_OUTPUTS = {"RUNTIME_BEFORE.json", "INVOCATION_INTENT.json", "ADAPTER_RESULT.json",
    "SUMMARY.json", "SCIENCE_STATE.json", "RUNTIME_OBSERVATIONS.json",
    "RESULT.json", "OUTPUT_MANIFEST.json"}
EXPORT_NAMES = {"CRITIC_"+a+"_"+s+"_"+part+".json"
    for a in ("emit","left","right","abstain") for s in ("left","right")
    for part in ("MASTER","HEAD","EXPORT")}
NORMAL_OUTPUTS = CORE_OUTPUTS | EXPORT_NAMES


def import_pinned(name, freeze):
    need(name in MODULES and name not in sys.modules, "one admitted original-source import")
    path = SOURCE/(name+".py")
    raw, row = read_file(path,WORK,128<<10,freeze["files"][name+".py"])
    spec = importlib.util.spec_from_file_location(name,str(path))
    need(spec is not None and spec.loader is not None,"pinned module specification")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(raw,str(path),"exec"),module.__dict__)
    RECORD.setdefault("module_imports",{})[name] = row
    return module


def accept_policy(status, read, manifest, result, spec, fixture):
    h = spec["policy_H"]
    need(status["job_id"] == read["job_id"] == h["job_id"]
         and h["host"] == "rog" and status["state"] == "succeeded"
         and status["exit_code"] == h["exit_code"] == 0
         and all(status[k] is True for k in
             ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and all(status[k] is False for k in ("timed_out", "cancelled", "automatic_retry")),
         "authoritative original single-law H0")
    streams = {}
    for name in ("stdout", "stderr"):
        item = read[name]
        raw = bytes.fromhex(item["bytes_hex"])
        need(item["offset"] == 0 and item["eof"] is True
             and item["next_offset"] == item["size"] == len(raw)
             and item["text"].encode("utf-8") == raw
             and status["log_bytes"][name]["seen"] == status["log_bytes"][name]["stored"] == len(raw)
             and status["log_errors"][name] is None and status["log_synced"][name] is True
             and status["log_truncated"][name] is False, "whole original stream:" + name)
        streams[name] = raw
    need(not streams["stderr"] and pin(streams["stdout"]) == spec["policy_stdout"],
         "exact original stdout and empty stderr")
    summary = decode(streams["stdout"])
    need(summary["schema"] == "hepta.fit64.risk-run-terminal-summary.v1"
         and summary["passed"] is True
         and summary["first_error"] is summary["late_output_error"] is None
         and summary["cleanup_errors"] == [] and summary["output"] == str(POLICY_OUTPUT)
         and summary["complete_outputs"] == 8
         and summary["adapter_attempts"] == summary["adapter_returns"] == 1
         and summary["adapter_complete"] is True and summary["oracle_complete"] is True
         and summary["oracle_status"] == "optimal_value_enclosed"
         and summary["kernel_work"]["complete"] is True
         and summary["kernel_work"]["first_error"] is None
         and summary["kernel_work"]["flow_calls"] == 2438
         and summary["kernel_work"]["exp_terms"] == 117024,
         "original completed single-law call, never replayed")
    need(manifest["schema"] == "hepta.fit64.risk-run-outputs.v1"
         and manifest["incomplete_names"] == manifest["unobserved_names"] == []
         and len(manifest["members"]) == 7
         and manifest["members"]["ADAPTER_RESULT.json"] ==
             spec["saved"]["ADAPTER_RESULT.json"]["pin"]
         and manifest["members"]["RESULT.json"] == spec["policy_evidence"]["RESULT.json"],
         "accepted whole manifest covers original policy and result")
    need(result["schema"] == "hepta.fit64.risk-run-result.v1"
         and result["passed"] is True
         and result["first_error"] is result["late_output_error"] is None
         and result["cleanup_errors"] == [] and result["runtime_changed"] is False
         and result["science"]["complete"] is True
         and result["science"]["first_error"] is None
         and result["science"]["attempts"] == result["science"]["returns"] == 1
         and result["source_before"] == result["source_after"]
         and result["authority_before"] == result["authority_after"]
         and result["saved_inputs_before"] == result["saved_inputs_after"]
         and set(result["saved_inputs_before"]) == set(spec["original_common_clock_inputs"]),
         "original full result and unchanged-input boundary")
    for name, expected in spec["original_common_clock_inputs"].items():
        need(result["saved_inputs_before"][name]["pin"] == expected,
             "same complete original common-clock input:" + name)
    receipt = dict(spec["saved"]["ADAPTER_RESULT.json"]["pin"], name="ADAPTER_RESULT.json")
    need(result["science"]["outputs"]["adapter"] == receipt
         and result["science"]["adapter_record"] == receipt,
         "original durable whole adapter writer receipt")
    prior = result["science"]["summary"]
    need(prior["schema"] == "hepta.fit64.risk-run-summary.v1"
         and prior["oracle_complete"] is True
         and prior["oracle_status"] == "optimal_value_enclosed"
         and prior["kernel_work"] == summary["kernel_work"]
         and prior["budget_error_mass"] == fixture["prior_risk_mass"] == [10, 11]
         and prior["constrained_EP11_enclosure"] == fixture["prior_value"]
         and prior["gain_vs_free_cheap_EP11"] == fixture["prior_gain"],
         "same original risk/value/clock evidence before any new reader")
    return summary


def saved_science_state(science):
    view = {k:v for k,v in science.items() if k != "adapter"}
    row = CREATED.get("ADAPTER_RESULT.json",{})
    if row.get("complete") is True:
        view["adapter_record"] = {"name":"ADAPTER_RESULT.json",**row["intended"]}
        view["partial_adapter"] = None
    else:
        view["adapter_record"] = None
        view["partial_adapter"] = science["adapter"]
    return view

def main(setup):
    made = success = False
    freeze = freeze_pin = auth = auth_pin = spec = runtime_before = None
    saved_paths, evidence_paths, sidecar_paths = {}, {}, {}
    try:
        need(type(setup) is dict and setup.get("token") is SETUP_TOKEN,"prehashed source entry")
        freeze,freeze_pin = setup["freeze"],setup["freeze_pin"]
        need(len(freeze["files"])+1 == NATIVE_COUNT,"exact18 native source files")
        raw,RECORD["authority_before"] = read_file(AUTH,WORK,65536)
        auth_pin = RECORD["authority_before"]["pin"]
        need(auth_pin["sha256"] == sys.argv[4],"current approved AUTH whole SHA")
        auth = decode(raw)
        raw,_ = read_file(SOURCE/"AUTH.template.json",WORK,65536)
        check_authority(auth,decode(raw),freeze_pin)
        RECORD["source_publication"] = auth["source_publication"]
        raw,row = read_file(SOURCE/"INPUTS.json",WORK,128<<10,freeze["files"]["INPUTS.json"])
        spec = decode(raw)
        need(row["pin"] == auth["inputs"] and spec["schema"] == "hepta.fit64.single-cross-parameter-inputs.v1"
             and spec["expected_primary_keys"] == 88
             and set(spec["saved"]) == {"COMMON_CLOCK_GRAPH.json","ADAPTER_RESULT.json"}
             and spec["saved"]["COMMON_CLOCK_GRAPH.json"]["path"] ==
                 str(ORIGINAL/"COMMON_CLOCK_GRAPH.json")
             and spec["saved"]["ADAPTER_RESULT.json"]["path"] == str(POLICY_OUTPUT/"ADAPTER_RESULT.json")
             and spec["policy_H"] == auth["accepted_policy"]["H"]
             and spec["policy_publication"] == auth["accepted_policy"]["publication"]
             and spec["policy_root_acceptance_required"] is True,
             "fixed exact two saved inputs and actual accepted policy identity")
        raw, fixture_row = read_file(SOURCE/"ROOT_OLD_POLICY_VALIDATION_INPUTS.json",
            WORK, 1 << 20, freeze["files"]["ROOT_OLD_POLICY_VALIDATION_INPUTS.json"])
        fixture = decode(raw)
        need(fixture_row["pin"] == spec["fixture"] == auth["fixture"]
             and fixture["schema"] == "hepta.fit64.old-policy-cross-validation-inputs.v1"
             and fixture["source_H"] == spec["policy_H"]
             and fixture["source_stdout"] == spec["policy_stdout"]
             and fixture["source_publication"] == spec["policy_publication"]
             and fixture["original_graph"] == spec["saved"]["COMMON_CLOCK_GRAPH.json"]
             and fixture["original_policy"]["path"] == spec["saved"]["ADAPTER_RESULT.json"]["path"]
             and fixture["original_policy"]["pin"] == spec["saved"]["ADAPTER_RESULT.json"]["pin"]
             and fixture["primary_keys"] == 88,
             "whole fixed old-policy provenance and public88 fixture")
        RECORD["fixture_source"] = fixture_row
        original = {}
        for name,item in spec["saved"].items():
            path = Path(item["path"])
            raw,row = read_file(path,WORK,8<<20,item["pin"])
            saved_paths[name] = path
            RECORD["saved_inputs_before"][name] = row
            original[name] = decode(raw)
        evidence = {}
        need(set(spec["policy_evidence"]) == {"RESULT.json","OUTPUT_MANIFEST.json"},
             "two whole original evidence files")
        for name,expected in spec["policy_evidence"].items():
            path = POLICY_OUTPUT/name
            raw,row = read_file(path,WORK,4<<20,expected)
            evidence_paths[name] = path
            RECORD["original_evidence_before"][name] = row
            evidence[name] = decode(raw)
        parents = {}
        need(set(auth["accepted_policy"]["files"]) ==
             {"PARENT_H_STATUS.json","PARENT_H_READ.json","PARENT_ROOT_REVIEW.json"},
             "three fixed accepted original evidence sidecars")
        for name,expected in auth["accepted_policy"]["files"].items():
            path = AUTH.parent/name
            raw,row = read_file(path,WORK,128<<10,expected)
            sidecar_paths[name] = path
            RECORD["parent_sidecars_before"][name] = row
            parents[name] = decode(raw)
        RECORD["parent_summary"] = accept_policy(parents["PARENT_H_STATUS.json"],
            parents["PARENT_H_READ.json"],evidence["OUTPUT_MANIFEST.json"],evidence["RESULT.json"],spec,fixture)
        # The accepted prior review proves the old table, not the new combiner.
        review = parents["PARENT_ROOT_REVIEW.json"]
        need(auth["accepted_policy"]["accepted_by_Root"] is True
             and review["schema"] == "hepta.root.fit64-risk-actual-review.v1"
             and review["accepted"] is True and review["failures"] == []
             and review["check_count"] == 3602 and review["output_count"] == 8
             and review["original_flow_calls"] == 2438
             and review["original_exp_terms"] == 117024
             and review["returned_parameterized_model"] is False
             and review["production_adopted"] is False
             and review["original_H"] == spec["policy_H"]
             and review["root_error_mass"] == fixture["prior_risk_mass"] == [10, 11]
             and review["constrained_EP11_enclosure"] == fixture["prior_value"]
             and review["gain_vs_free_cheap_EP11"] == fixture["prior_gain"]
             and review["selected_reachable_counts"]["choice"] == 88,
             "whole-pinned old single-law table/H and complete prior review")
        RECORD["accepted_policy"] = auth["accepted_policy"]
        raw,candidate_row = read_file(SOURCE/"PUBLIC_SCALED_CROSS_ACTOR_CANDIDATE.json",WORK,
            128<<10,freeze["files"]["PUBLIC_SCALED_CROSS_ACTOR_CANDIDATE.json"])
        candidate = decode(raw)
        need(candidate_row["pin"] == auth["candidate"] == spec["candidate"]
             and candidate["schema"] == "hepta.public-single-cross-scaled-actor-candidate.v1"
             and candidate["Q24"] == 1 << 24
             and candidate["interaction"]["scale"] == 256
             and candidate["interaction"]["shift_ticks"] == 8192
             and candidate["interaction"]["numerator"] == -7
             and candidate["interaction"]["denominator"] == 131072
             and candidate["scope"]["original_native_class"] is False
             and candidate["scope"]["actual_new_typed_export_run"] is False
             and candidate["scope"]["actual_new_reader_H"] is False,
             "one fixed published K256 successor, distinct from this actual Python call")
        raw,id_row = read_file(SOURCE/"HEAD_IDENTITIES.json",WORK,16384,
                              freeze["files"]["HEAD_IDENTITIES.json"])
        identities = decode(raw)
        raw,contract_row = read_file(SOURCE/"PARAMETER_CONTRACT.json",WORK,65536,
                                    freeze["files"]["PARAMETER_CONTRACT.json"])
        contract = decode(raw)
        need(contract["schema"] == "hepta.fit64.single-cross-parameter-contract.v1"
             and contract["candidate"] == auth["candidate"]
             and contract["expected_primary_keys"] == 88 and contract["fits"] == 0
             and contract["fixed_cross_scale"] == 256
             and contract["old_policy"]["pin"] == spec["saved"]["ADAPTER_RESULT.json"]["pin"]
             and contract["fixture"]["bytes"] == fixture_row["pin"]["bytes"]
             and contract["fixture"]["sha256"] == fixture_row["pin"]["sha256"],
             "source-bound pure parameter acceptance contract")
        free_observe(initial=True)
        OUTPUT.mkdir(mode=0o700)
        made = True
        fsync_directory(ROOT)
        modules = {name:import_pinned(name,freeze) for name in MODULES}
        runtime_before = {}
        RECORD["runtime_before"] = runtime_before
        risk_runtime.snapshot(WORK,runtime_before)
        runtime_pin = persist("RUNTIME_BEFORE.json",runtime_before,cap=2<<20)
        science = RECORD["science"]
        science["input_join"] = {}
        rows = modules["exact_policy_inputs"].derive_rows(
            original["COMMON_CLOCK_GRAPH.json"],original["ADAPTER_RESULT.json"],fixture,
            original_input_pins=spec["original_common_clock_inputs"],
            expected_keys=88,tick=tick,out=science["input_join"])
        provenance = {
            "dataset_manifest_sha256":spec["original_common_clock_manifest"]["sha256"],
            "training_source_sha256":freeze_pin["sha256"],
            "training_result_sha256":candidate_row["pin"]["sha256"],
            "objective_sha256":contract_row["pin"]["sha256"],
            "normalization_sha256":contract_row["pin"]["sha256"],
            "numeric_epoch_sha256":runtime_pin["sha256"]}
        binding = {"candidate":candidate_row["pin"],
            "graph":spec["saved"]["COMMON_CLOCK_GRAPH.json"]["pin"],
            "old_policy":spec["saved"]["ADAPTER_RESULT.json"]["pin"],
            "old_public_fixture":fixture_row["pin"],
            "single_cross_response_scale":256,
            "single_cross_source":freeze["files"]["single_cross_critic_scores.py"],
            "original_additive_reader_class":False,
            "same_fee_clock_requires_extended_service_admission":True,
            "source_freeze":freeze_pin,"current_stdlib_snapshot":runtime_pin,
            "published_parent_acceptance":auth["accepted_policy"],
            "provenance_training_fields_are_legacy_names":True,
            "parameter_construction_not_training":True,
            "actual_old_P_estimator_steps":0,"new_teacher_or_flow":False}
        persist("INVOCATION_INTENT.json",{
            "schema":"hepta.fit64.single-cross-parameter-intent.v1",
            "planned_core_calls":1,"planned_exports":8,"planned_readout_keys":88,
            "fit_calls":0,"source_binding":binding,
            "all_slot_matches_are_a_condition_not_a_pre_filled_result":True,
            "H_wall_seconds":120,"uncatchable_termination_saves_only_written_prefix":True},
            cap=256<<10)
        tick()
        def retain(name, raw):
            need(name in EXPORT_NAMES,"only the24 declared original export artifacts")
            cap = 256<<10 if name.endswith("_EXPORT.json") else 64<<10
            saved = persist(name,raw,cap=cap)
            science["outputs"][name] = saved
            return saved
        science["attempts"] = 1
        returned = modules["exact_policy_readout"].run_exact_parameters(
            candidate["weights_q24"],candidate["bias_q24"],rows,expected_keys=88,
            source_binding=binding,identities=identities,provenance=provenance,
            persist=retain,tick=tick,state=science["adapter"])
        science["returns"] = 1
        clock(WORK)
        need(returned is science["adapter"] and returned["complete"] is True
             and returned["first_error"] is None and returned["complete_export_groups"] == 8
             and returned["cross_attempts"] == returned["cross_returns"] == 88
             and returned["original_additive_reader_class"] is False
             and returned["readout"]["complete"] is True
             and len(returned["readout"]["rows"]) == 88
             and set(returned["artifacts"]) == EXPORT_NAMES,"one complete original export and scaled-cross readout")
        science["outputs"]["adapter"] = persist("ADAPTER_RESULT.json",returned,cap=4<<20)
        summary = {"schema":"hepta.fit64.single-cross-parameter-summary.v1",
            "core_complete":True,"all_old_slots_match":returned["extended_parameter_checks_passed"],
            "typed_heads":8,"readout_keys":88,"work":returned["readout"]["work"],
            "input_join":science["input_join"],"source_binding":binding,
            "fit_calls":0,"model_calls":0,"teacher_calls":0,"flow_calls":0,
            "oracle_calls":0,"new_policy_rollouts":0,"old_P_estimator_steps":0,
            "raw_query_score_identity_claimed":False,"critic_value_calibration_claimed":False,
            "Rust_or_Cell_execution":False,"production_adopted":False,
            "operational_transfer_requires_final_wrapper_H_and_Root_acceptance":True,
            "same_fee_clock_requires_extended_service_admission":True,
            "original_additive_reader_class":False,
            "single_cross_constants":returned["single_cross_constants"]}
        science["outputs"]["summary"] = persist("SUMMARY.json",summary,cap=256<<10)
        science["summary"],science["complete"] = summary,True
        need(returned["extended_parameter_checks_passed"] is True,
             "single-cross reader did not reproduce every accepted old reachable slot")
    except BaseException as exc:
        error(exc)
        RECORD["science"]["first_error"] = {"type":type(exc).__name__,"message":str(exc)[:3000]}
    finally:
        if runtime_before is not None and runtime_before.get("complete") is True:
            try:
                RECORD["runtime_after"] = {}
                risk_runtime.snapshot(FINAL,RECORD["runtime_after"])
                risk_runtime.same(runtime_before,RECORD["runtime_after"])
                RECORD["runtime_changed"] = False
            except BaseException as exc:
                RECORD["runtime_changed"] = True
                error(exc)
        for before_key,after_key,paths,cap in (
            ("saved_inputs_before","saved_inputs_after",saved_paths,8<<20),
            ("original_evidence_before","original_evidence_after",evidence_paths,4<<20),
            ("parent_sidecars_before","parent_sidecars_after",sidecar_paths,128<<10)):
            for name,first in RECORD[before_key].items():
                try:
                    _,last = read_file(paths[name],FINAL,cap,first["pin"],False)
                    RECORD[after_key][name] = last
                    need(first == last,"same whole original content and metadata:"+name)
                except BaseException as exc:
                    error(exc)
        if freeze is not None:
            try:
                RECORD["source_after"] = source_snapshot(freeze,freeze_pin,FINAL)
                need(RECORD["source_before"] == RECORD["source_after"],
                     "all source/parameter bytes and metadata unchanged")
            except BaseException as exc:
                error(exc)
        if auth_pin is not None:
            try:
                _,RECORD["authority_after"] = read_file(AUTH,FINAL,65536,auth_pin,False)
                need(RECORD["authority_before"] == RECORD["authority_after"],
                     "same approved authority bytes and metadata")
            except BaseException as exc:
                error(exc)
        try:
            need(not CLEANUP,"all explicit close paths")
            if made:
                free_observe()
        except BaseException as exc:
            error(exc)
        science = RECORD["science"]
        success = (RECORD["first_error"] is None and science["complete"] is True
            and science["attempts"] == science["returns"] == 1
            and science["adapter"].get("extended_parameter_checks_passed") is True
            and RECORD["runtime_changed"] is False
            and len(RECORD["saved_inputs_before"]) == len(RECORD["saved_inputs_after"]) == 2
            and RECORD["saved_inputs_before"] == RECORD["saved_inputs_after"]
            and len(RECORD["original_evidence_after"]) == 2
            and RECORD["original_evidence_before"] == RECORD["original_evidence_after"]
            and len(RECORD["parent_sidecars_after"]) == 3
            and RECORD["parent_sidecars_before"] == RECORD["parent_sidecars_after"] and not CLEANUP)
        RECORD["passed"] = RECORD["cross_parameter_acceptance"] = success
        if made:
            try:
                state = saved_science_state(science)
                state_pin = persist("SCIENCE_STATE.json",state,FINAL,8<<20)
                runtime_pin = persist("RUNTIME_OBSERVATIONS.json",{
                    "schema":"hepta.fit64.single-cross-parameter-runtime-pair.v1",
                    "before":RECORD["runtime_before"],"after":RECORD["runtime_after"],
                    "same":RECORD["runtime_changed"] is False,
                    "prior_MiniLM_catalog_admitted":False},FINAL,4<<20)
                for name,row in list(CREATED.items()):
                    try:
                        _,last = read_file(OUTPUT/name,FINAL,8<<20,
                                          row["intended"] if row["complete"] else None,False)
                        row["final_observation"] = last
                        need(row["complete"] and last == row["actual"],
                             "complete retained original export/output prefix")
                    except BaseException as exc:
                        error(exc,late=True)
                        success = False
                RECORD["passed"] = RECORD["cross_parameter_acceptance"] = success
                RECORD["output_prefix"] = {n:dict(r) for n,r in CREATED.items()}
                RECORD["cleanup_errors"] = list(CLEANUP)
                RECORD["io_before_terminal_outputs"] = dict(IO)
                result_view = {k:v for k,v in RECORD.items()
                               if k not in ("science","runtime_before","runtime_after")}
                result_view["science"] = {k:v for k,v in state.items() if k != "partial_adapter"}
                result_view["science_state"] = state_pin
                result_view["runtime_observations"] = runtime_pin
                result = persist("RESULT.json",result_view,FINAL,4<<20)
                members = {n:(r.get("final_observation") or r.get("actual"))["pin"]
                    for n,r in CREATED.items() if r.get("final_observation") or r.get("actual")}
                need(members.get("RESULT.json") == {k:result[k] for k in ("bytes","sha256")},
                     "whole terminal result pin")
                if success:
                    need(set(members) == NORMAL_OUTPUTS-{"OUTPUT_MANIFEST.json"}
                         and len(CREATED) == 31 and all(r["complete"] for r in CREATED.values()),
                         "31 complete output members before manifest")
                persist("OUTPUT_MANIFEST.json",{
                    "schema":"hepta.fit64.single-cross-parameter-outputs.v1","members":members,
                    "incomplete_names":[n for n,r in CREATED.items() if not r["complete"]],
                    "unobserved_names":[n for n in CREATED if n not in members],
                    "result_requires_terminal_H0_and_stdout":True,
                    "only_all88_actual_matches_permit_conditional_saved_graph_transfer":True},
                    FINAL,128<<10)
                need(not CLEANUP and IO["opens"] == IO["closes"],
                     "no late close error or descriptor leak")
                if success:
                    need(set(CREATED) == NORMAL_OUTPUTS,"exact32 final output files")
                clock(FINAL)
                free_observe()
            except BaseException as exc:
                error(exc,late=True)
                success = False
        else:
            success = False
        RECORD["passed"] = RECORD["cross_parameter_acceptance"] = success
        adapter = science["adapter"]
        print(json.dumps({"schema":"hepta.fit64.single-cross-parameter-terminal-summary.v1",
            "passed":success,"cross_parameter_acceptance":success,
            "first_error":RECORD["first_error"],"late_output_error":RECORD["late_output_error"],
            "output":str(OUTPUT),"complete_outputs":sum(r["complete"] for r in CREATED.values()),
            "core_attempts":science["attempts"],"core_returns":science["returns"],
            "core_complete":science["complete"],
            "single_cross_attempts":adapter.get("cross_attempts",0),
            "single_cross_returns":adapter.get("cross_returns",0),
            "original_additive_reader_class":False,
            "same_fee_clock_requires_extended_service_admission":True,
            "typed_export_attempts":adapter.get("export_attempts",0),
            "typed_export_returns":adapter.get("export_returns",0),
            "complete_export_groups":adapter.get("complete_export_groups",0),
            "readout_complete":adapter.get("readout",{}).get("complete",False)
                if adapter.get("readout") is not None else False,
            "matching_keys":adapter.get("readout",{}).get("matching_keys",0)
                if adapter.get("readout") is not None else 0,
            "new_fits":0,"new_teacher":0,"new_flow":0,"new_oracle":0,"new_model_calls":0,
            "new_rollouts":0,"old_P_estimator_steps":0,"CALTEST_read":0,
            "Rust_or_Cell_execution":False,"production_adopted":False,
            "raw_query_score_identity_claimed":False,"critic_value_calibration_claimed":False,
            "cleanup_errors":list(CLEANUP),"io_after_all_output_readbacks":dict(IO),
            "elapsed_seconds":time.monotonic()-STARTED},
            sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
    return 0 if success else 1
