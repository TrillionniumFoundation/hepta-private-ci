"""Four fixed KL candidates sealed before a new transfer-panel evaluation."""
import argparse
import datetime
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import re
import resource
import signal
import sys
import os
import time
import traceback


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def preflight(source, model):
    freeze_path = source/"SOURCE_FREEZE.json"
    freeze = json.loads(freeze_path.read_text())
    for section,base in (("files",source),("input_files",source),("model",model)):
        entries = freeze.get(section)
        if not isinstance(entries,dict) or not entries:
            raise ValueError("missing binding section "+section)
        for name,expected in entries.items():
            if digest(base/name) != expected:
                raise ValueError("bound bytes differ: "+section+"/"+name)
    protocol = json.loads((source/"PROTOCOL.json").read_text())
    if (protocol["kappa"] != [0,.1,1,10] or protocol["primary_arm_index"] != 3
            or protocol["primary_kappa"] != 10 or protocol["rho"] != .95):
        raise ValueError("fixed arm order, primary arm or probability floor differs")
    solver_freeze = source/"../path_probability_floor/functional_kl_solver_v1/SOURCE_FREEZE.json"
    if digest(solver_freeze) != protocol["solver_freeze_sha256"]:
        raise ValueError("reviewed solver freeze differs")
    return protocol,freeze,digest(freeze_path)


def load_bound(name, source, relative, freeze):
    path = source/relative
    if digest(path) != freeze["files"][relative]:
        raise ValueError("bound module changed: "+relative)
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def check_array(value, specification, name, support):
    import numpy as np
    if (list(value.shape) != specification["shape"] or str(value.dtype) != specification["dtype"]
            or support.array_record(value)["sha256"] != specification["sha256"]):
        raise ValueError("registered array differs: "+name)
    if value.dtype.kind not in "iu" or np.any(value<0):
        raise ValueError("nonnegative integer token array required: "+name)


def read_old_inputs(source, protocol, support):
    import numpy as np
    selection = json.loads((source/protocol["input_selection"]).read_text())
    case = next(item for item in selection["cases"] if item["id"]==protocol["case"]["id"])
    if case != protocol["case"]:
        raise ValueError("old case identity differs")
    if digest(source/protocol["input_archive"]) != protocol["input_archive_sha256"]:
        raise ValueError("old input archive differs")
    with np.load(source/protocol["input_archive"],allow_pickle=False) as archive:
        inputs = {name:archive[name].copy() for name in selection["arrays"]}
    for name,specification in selection["arrays"].items():
        check_array(inputs[name],specification,name,support)
        if np.any(inputs[name]>=protocol["vocabulary"]):
            raise ValueError("old token outside vocabulary")
        inputs[name].flags.writeable = False
    target = inputs[case["target_key"]]
    if target.tolist()!=case["target_tokens"] or int(target[-1])!=protocol["eos_token"]:
        raise ValueError("fixed target sequence/EOS differs")
    writable = np.asarray(case["writable_tokens"],dtype=np.int64)
    if not np.array_equal(writable,np.unique(target)):
        raise ValueError("writable token identity differs")
    writable.flags.writeable = False
    return inputs,writable


def read_transfer_after_seal(source, protocol, output, records, seal_sha, results, support):
    """The only actual-experiment transfer-member read site."""
    import numpy as np
    support.require_seal(output,seal_sha,records)
    if results.get("transfer_members_read",0) != 0:
        raise ValueError("transfer members may be opened only once")
    path = source/protocol["transfer_archive"]
    if digest(path) != protocol["transfer_archive_sha256"]:
        raise ValueError("transfer archive changed after candidate sealing")
    results["transfer_open_after_candidate_seal"] = True
    results["transfer_open_seal_sha256"] = seal_sha
    with np.load(path,allow_pickle=False) as archive:
        if set(archive.files) != set(protocol["transfer_arrays"]):
            raise ValueError("transfer member identities differ")
        values = {}
        for name,specification in protocol["transfer_arrays"].items():
            value = archive[name].copy()
            results["transfer_members_read"] += 1
            check_array(value,specification,"transfer/"+name,support)
            if name != "token_starts" and np.any(value>=protocol["vocabulary"]):
                raise ValueError("transfer token outside vocabulary")
            value.flags.writeable = False
            values[name] = value
    return values


def validate_pair(pair, rows, protocol, name):
    import numpy as np
    hidden,logits = pair
    if (hidden.dtype != np.float32 or logits.dtype != np.float32
            or hidden.shape != (rows,protocol["hidden_width"])
            or logits.shape != (rows,protocol["vocabulary"])
            or not np.isfinite(hidden).all() or not np.isfinite(logits).all()):
        raise ValueError("finite F32 observation dimensions differ: "+name)


def save_parent_evidence(parent, contexts, labels, prompt, targets, writable,
                         output, protocol, support, relative):
    arrays = {"prompt":prompt,"targets":targets,"writable":writable}
    for name,pair in parent.items():
        arrays[name+"_hidden"],arrays[name+"_logits"] = pair
        arrays[name+"_labels"] = labels[name]
        if name in contexts:
            arrays[name+"_contexts"] = contexts[name]
    return support.save_npz(output,relative,arrays,protocol["resource_limit"]["output_bytes"])


def interrupted_solver_report(error, solver, support):
    """Preserve an already-created frozen solver trace without resuming its work."""
    expected = getattr(solver,"__file__",None)
    trace = error.__traceback__
    while trace is not None:
        frame = trace.tb_frame
        if (expected is not None and frame.f_code.co_name=="solve_functional_kl_floor"
                and frame.f_globals.get("__file__")==expected
                and isinstance(frame.f_locals.get("report"),dict)):
            return {"available":True,"report":support.safe(frame.f_locals["report"]),
                    "scope":"Partial in-memory report at interruption; no candidate accepted by caller."}
        trace = trace.tb_next
    return {"available":False,"reason":"no matching frozen solver frame retained a report"}


def conduct_study(runtime, snapshot, parent_state, parent_head, readonly_digest,
                  inputs, writable, modules, protocol, source, output, results,
                  evidence_state, progress):
    """Auditable orchestration; caller owns unconditional outer restoration."""
    import numpy as np
    support,helpers,inherited,metrics,solver,arm_module = (
        modules[name] for name in ("support","helpers","inherited","metrics","solver","arm"))
    phases = results["phases"]
    case = protocol["case"]
    prompt,targets = inputs[case["prompt_key"]],inputs[case["target_key"]]
    contexts = {"protection":inputs["protection_contexts"],"calibration":inputs["holdout_contexts"]}
    labels = {"teacher":targets,"protection":inputs["protection_labels"],"calibration":inputs["holdout_labels"]}
    design = evidence_state["design"]
    for name,call,rows in (
        ("teacher",lambda:runtime.teacher(prompt,targets),len(targets)),
        ("protection",lambda:runtime.panel(contexts["protection"]),protocol["protection"]["rows"]),
        ("calibration",lambda:runtime.panel(contexts["calibration"]),protocol["calibration_rows"])):
        progress("design_"+name+":start")
        with support.phase(phases,"design_"+name,runtime):
            design[name] = call()
            validate_pair(design[name],rows,protocol,"design/"+name)
        progress("design_"+name+":complete")
    with support.phase(phases,"design_binding_and_F64_baselines",runtime) as costs:
        if runtime.state_digest()!=parent_state:
            raise ValueError("parent complete state changed during design observations")
        helpers.verify_head_words(runtime,parent_head)
        hidden = design["teacher"][0].astype(np.float64)
        protection = design["protection"][0].astype(np.float64)
        calibration = design["calibration"][0].astype(np.float64)
        head64 = parent_head.astype(np.float64)
        logits = hidden@head64.T
        calibration_logits = calibration@head64.T
        del head64
        results["design"] = {"hidden":support.array_record(hidden),
            "protection":support.array_record(protection),"calibration":support.array_record(calibration),
            "target_proxy_logits":support.array_record(logits),
            "calibration_proxy_logits":support.array_record(calibration_logits),
            "parent_forward_logits":{name:support.array_record(pair[1]) for name,pair in design.items()},
            "baseline_rule":"F64 fresh features @ sealed F32 parent head promoted to F64",
            "calibration_labels_used_for_fitting":False}
        costs["full_head_F64_products"] = 2
        results["design_evidence"] = support.save_npz(output,"DESIGN_FEATURES.npz",
            {"hidden_f32":design["teacher"][0],"protection_hidden_f32":design["protection"][0],
             "calibration_hidden_f32":design["calibration"][0],"targets":targets,"writable":writable},
            protocol["resource_limit"]["output_bytes"])
    records = results["numerical_records"]
    for index,kappa in enumerate(protocol["kappa"]):
        if time.monotonic()>runtime.deadline:
            raise TimeoutError("registered deadline reached before numerical arm")
        directory = output/("arm_%02d" % index)
        directory.mkdir(exist_ok=False)
        progress("solve_%02d:start" % index)
        update = None
        with support.phase(phases,"numerical_solve_%02d" % index,runtime) as costs:
            try:
                update,report = solver.solve_functional_kl_floor(
                    hidden,logits,targets,writable,calibration_features=calibration,
                    calibration_logits=calibration_logits,protection=protection,
                    metric=None,kappa=kappa,rho=protocol["rho"],**protocol["solver_options"])
            except (KeyboardInterrupt,SystemExit,TimeoutError) as error:
                interrupted = {"accepted":False,"status":"solver_interrupted","error":repr(error),
                    "partial_solver_trace":interrupted_solver_report(error,solver,support)}
                interrupted_path = directory/"SOLVER_INTERRUPTED.json"
                support.write_new(interrupted_path,interrupted)
                records.append({"index":index,"kappa":kappa,"accepted":False,"solver_accepted":False,
                    "status":"solver_interrupted","candidate":None,
                    "solver_report":{"path":str(interrupted_path.relative_to(output)),
                                     "bytes":interrupted_path.stat().st_size,
                                     "sha256":support.digest(interrupted_path)}})
                raise
            except Exception as error:
                report = {"accepted":False,"status":"unexpected_solver_exception",
                          "error":repr(error),"traceback":traceback.format_exc(),"counts":None,
                          "partial_solver_trace":interrupted_solver_report(error,solver,support)}
            costs["solver_counts"] = report.get("counts")
        report_path = directory/"SOLVER.json"
        support.write_new(report_path,report)
        record = {"index":index,"kappa":kappa,"accepted":False,
            "solver_accepted":report.get("accepted") is True,"status":report.get("status"),
            "solver_report":{"path":str(report_path.relative_to(output)),
                             "bytes":report_path.stat().st_size,"sha256":support.digest(report_path)},
            "candidate":None}
        records.append(record)
        with support.phase(phases,"numerical_evidence_and_primal_%02d" % index,runtime):
            if update is None:
                record["rejection"] = ("solver_accepted_without_update" if record["solver_accepted"]
                                       else "numerical_solver_rejected")
            else:
                update = np.asarray(update)
                valid = (update.shape==(protocol["hidden_width"],len(writable))
                         and update.dtype==np.float64 and np.isfinite(update).all())
                if not valid:
                    record["rejection"] = "invalid_returned_update_shape_dtype_or_finiteness"
                    if update.dtype.kind in "fiu":
                        record["candidate"] = support.save_npz(
                            output,"arm_%02d/INVALID_RETURNED_UPDATE.npz" % index,
                            {"update":update,"writable":writable,"targets":targets},
                            protocol["resource_limit"]["output_bytes"])
                else:
                    record["candidate"] = support.save_npz(output,"arm_%02d/NUMERICAL_CANDIDATE.npz" % index,
                        {"update":update,"writable":writable,"targets":targets},protocol["resource_limit"]["output_bytes"])
                    check = helpers.assess_design_update(hidden,protection,logits,targets,writable,
                        update,protocol["rho"],inherited.full_log_probabilities)
                    record["independent_primal_check"] = check
                    record["accepted"] = bool(record["solver_accepted"]
                        and check["strict_probability_and_numerical_protection_feasible"])
                    if not record["accepted"]:
                        record["rejection"] = "solver_or_independent_original_primal_rejection"
            if runtime.state_digest()!=parent_state:
                raise ValueError("numerical fitting changed complete parent state")
            helpers.verify_head_words(runtime,parent_head)
        progress("solve_%02d:complete" % index)
    with support.phase(phases,"all_numerical_candidates_sealed",runtime):
        seal_sha = support.seal_candidates(output,records,protocol["kappa"])
        results["all_candidates_seal_sha256"] = seal_sha
        results["numerical_fitting_complete_before_transfer"] = True
    del hidden,protection,calibration,logits,calibration_logits
    if not any(record["accepted"] for record in records):
        results["shared_parent_evidence"] = save_parent_evidence(
            design,contexts,labels,prompt,targets,writable,output,protocol,support,"PARENT_DESIGN_ONLY.npz")
        evidence_state["shared_saved"] = True
        results["transfer_skipped_reason"] = "all_four_numerical_arms_rejected"
        for record in records:
            item = {"index":record["index"],"kappa":record["kappa"],"evaluated":False,
                    "scientific_success":False,"installation_started":False,"parent_restored":True,
                    "rejection":record.get("rejection"),"restoration_scope":"no installation; sealed parent verified"}
            support.write_new(output/("arm_%02d/RESULTS.json" % record["index"]),item)
            results["arms"].append(item)
        return
    parent = evidence_state["parent"]
    for name,call,rows in (
        ("teacher",lambda:runtime.teacher(prompt,targets),len(targets)),
        ("protection",lambda:runtime.panel(contexts["protection"]),protocol["protection"]["rows"]),
        ("calibration",lambda:runtime.panel(contexts["calibration"]),protocol["calibration_rows"])):
        with support.phase(phases,"independent_parent_"+name,runtime):
            parent[name] = call()
            validate_pair(parent[name],rows,protocol,"parent/"+name)
            if not support.exact_words(parent[name][0],design[name][0]):
                raise ValueError("fresh parent features differ from fitted design: "+name)
            if not support.exact_words(parent[name][1],design[name][1]):
                raise ValueError("fresh parent logits differ from sealed design observation: "+name)
    results["design_and_independent_parent_words_identical"] = True
    if runtime.state_digest()!=parent_state:
        raise ValueError("independent parent state changed before transfer exposure")
    helpers.verify_head_words(runtime,parent_head)
    if helpers.readonly_model_digest(runtime.model)!=readonly_digest:
        raise ValueError("non-head state changed before transfer exposure")
    with support.phase(phases,"first_transfer_member_read_after_seal",runtime):
        transfer = read_transfer_after_seal(source,protocol,output,records,seal_sha,results,support)
        contexts["transfer"],labels["transfer"] = transfer["contexts"],transfer["labels"]
    with support.phase(phases,"single_parent_transfer_baseline",runtime):
        parent["transfer"] = runtime.panel(contexts["transfer"])
        validate_pair(parent["transfer"],protocol["transfer_rows"],protocol,"parent/transfer")
        results["parent_transfer_baseline_evaluations"] = 1
    with support.phase(phases,"shared_parent_integrity_and_evidence",runtime):
        if runtime.state_digest()!=parent_state:
            raise ValueError("independent parent observations changed complete state")
        helpers.verify_head_words(runtime,parent_head)
        if helpers.readonly_model_digest(runtime.model)!=readonly_digest:
            raise ValueError("independent observations changed non-head state")
        results["shared_parent_evidence"] = save_parent_evidence(
            parent,contexts,labels,prompt,targets,writable,output,protocol,support,"SHARED_PARENT.npz")
        evidence_state["shared_saved"] = True
    for record in records:
        index = record["index"]
        support.require_seal(output,seal_sha,records)
        if not record["accepted"]:
            item = {"index":index,"kappa":record["kappa"],"evaluated":False,"scientific_success":False,
                    "installation_started":False,"parent_restored":runtime.state_digest()==parent_state,
                    "rejection":record.get("rejection"),"restoration_scope":"no installation"}
            support.write_new(output/("arm_%02d/RESULTS.json" % index),item)
            results["arms"].append(item)
            continue
        progress("actual_arm_%02d:start" % index)
        with np.load(output/record["candidate"]["path"],allow_pickle=False) as archive:
            update = archive["update"].copy()
            if not np.array_equal(archive["writable"],writable) or not np.array_equal(archive["targets"],targets):
                raise ValueError("sealed proposal token identities differ")
        slot = {"index":index,"kappa":record["kappa"],"started":True,"evaluated":False,"scientific_success":False}
        results["arms"].append(slot)
        try:
            arm_module.model_arm(runtime,snapshot,parent_state,parent_head,readonly_digest,update,
                parent,contexts,labels,prompt,targets,writable,(helpers,inherited,metrics),protocol,output,index)
        finally:
            path = output/("arm_%02d/RESULTS.json" % index)
            if path.exists():
                slot.update(json.loads(path.read_text()))
                slot["raw_result_sha256"] = support.digest(path)
        progress("actual_arm_%02d:complete" % index)
    support.require_seal(output,seal_sha,records)


def finalize_parent(runtime, snapshot, parent_state, parent_head, helpers, support, results):
    """Shared unconditional finalizer, also directly exercised by pure mocks."""
    results["model_counts"] = runtime.counter.copy()
    try:
        with support.phase(results["phases"],"outer_complete_parent_restoration",runtime):
            if snapshot is None or parent_state is None or parent_head is None:
                raise ValueError("complete parent snapshot/identity unavailable")
            helpers.restore_all(runtime,snapshot,parent_state)
            results["final_head_sha256"] = helpers.verify_head_words(runtime,parent_head)
            results["final_parent_restored"] = True
    except BaseException as error:
        results["final_parent_restored"] = False
        results["integrity_errors"].append("outer restoration: "+repr(error))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--expected-freeze-sha256",required=True)
    parser.add_argument("--check-only",action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit):
        parser.error("full published source commit required")
    if not re.fullmatch("[0-9a-f]{64}",args.expected_freeze_sha256):
        parser.error("full source freeze SHA256 required")
    if not args.check_only and args.output is None:
        parser.error("--output is required for an actual execution")
    source,model_path = Path(__file__).resolve().parent,args.model.resolve()
    started,cpu_started = time.monotonic(),time.process_time()
    protocol,freeze,freeze_sha = preflight(source,model_path)
    if freeze_sha != args.expected_freeze_sha256:
        raise ValueError("coordinator's published freeze identity differs")
    if args.check_only:
        print(json.dumps({"all_source_input_model_hashes_verified":True,
            "source_commit":args.source_commit,"source_freeze_sha256":freeze_sha,
            "transfer_members_read":0,"model_loads":0,"source_files":len(freeze["files"]),
            "input_files":len(freeze["input_files"]),"model_files":len(freeze["model"])}),flush=True)
        return 0
    output = args.output.resolve()
    output.mkdir(parents=True,exist_ok=False)
    for key,value in protocol["environment_overrides"].items():
        os.environ[key] = value
    support = load_bound("actual_support",source,"actual_support.py",freeze)
    results = {"schema":"pft.functional-kl-actual-results.v1","protocol":protocol["id"],
        "source_commit":args.source_commit,"source_freeze_sha256":freeze_sha,
        "started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "complete":False,"scientific_success":False,"primary_kappa":protocol["primary_kappa"],
        "phases":{},"integrity_errors":[],"numerical_records":[],"arms":[],
        "transfer_members_read":0,"parent_transfer_baseline_evaluations":0,
        "new_reverse_ad_calls":0,"physical_owner_jobs":0,"hia_native_executions":0,"cloud_jobs":0,
        "source_input_model_initial_hash_seconds":time.monotonic()-started,
        "scope":protocol["scope"],"low_level_BLAS_operations_not_instrumented":True}
    support.write_new(output/"STARTED.json",{"protocol":protocol["id"],
        "source_commit":args.source_commit,"source_freeze_sha256":freeze_sha,
        "started_utc":results["started_utc"],"fixed_kappa":protocol["kappa"]})
    runtime=snapshot=parent_state=parent_head=helpers=limits=np_errors=None
    evidence_state = {"design":{},"parent":{},"shared_saved":False}
    failure = None

    def progress(stage):
        item = {"stage":stage,"wall_seconds":time.monotonic()-started,
                "process_cpu_seconds":time.process_time()-cpu_started,
                "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "model_counts":None if runtime is None else runtime.counter.copy(),
                "numerical_arms_terminal":len(results["numerical_records"]),
                "transfer_members_read":results["transfer_members_read"]}
        with (output/"EVENTS.jsonl").open("a") as stream:
            stream.write(json.dumps(item,allow_nan=False)+"\n")
            stream.flush()
            os.fsync(stream.fileno())

    def soft_stop(_signal,_frame):
        signal.setitimer(signal.ITIMER_REAL,0)
        raise TimeoutError("registered soft deadline; remaining arms forbidden and restoration required")

    previous_alarm = signal.signal(signal.SIGALRM,soft_stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,protocol["resource_limit"]["soft_stop_seconds"]-
                                          (time.monotonic()-started)))
    try:
        with support.phase(results["phases"],"numerical_environment_and_bound_modules"):
            import numpy as np
            import scipy
            from threadpoolctl import threadpool_limits,threadpool_info
            versions = {"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,
                        "torch":importlib.metadata.version("torch"),
                        "transformers":importlib.metadata.version("transformers"),
                        "threadpoolctl":importlib.metadata.version("threadpoolctl")}
            for name,actual in versions.items():
                if actual != protocol["runtime"][name]:
                    raise ValueError("registered runtime differs: "+name+"="+actual)
            limits = threadpool_limits(limits=protocol["runtime"]["blas_threads"])
            np_errors = np.seterr(over="raise",invalid="raise",divide="raise")
            helpers = load_bound("kl_actual_helpers",source,
                                "../path_probability_actual_v3_fresh_features/runner_helpers.py",freeze)
            inherited = load_bound("kl_actual_runtime",source,"../probability_resume_v2/run_model_experiment.py",freeze)
            metrics = load_bound("kl_actual_metrics",source,"../probability_resume_v2/bounded_metrics.py",freeze)
            solver_path = "../path_probability_floor/functional_kl_solver_v1/"
            load_bound("functional_kl",source,solver_path+"functional_kl.py",freeze)
            load_bound("newton_cg",source,solver_path+"newton_cg.py",freeze)
            solver = load_bound("kl_joint_solver",source,solver_path+"joint_solver.py",freeze)
            arm_module = load_bound("actual_arm",source,"actual_arm.py",freeze)
            modules = dict(support=support,helpers=helpers,inherited=inherited,metrics=metrics,solver=solver,arm=arm_module)
            results["environment"] = {**versions,"environment_overrides":protocol["environment_overrides"],
                                      "threadpools_before_model":threadpool_info()}
        with support.phase(results["phases"],"registered_old_input_reads"):
            inputs,writable = read_old_inputs(source,protocol,support)
            results["old_input_archive_sha256"] = support.digest(source/protocol["input_archive"])
            results["transfer_archive_hash_before_fitting"] = support.digest(source/protocol["transfer_archive"])
        with support.phase(results["phases"],"model_loading_and_complete_snapshot"):
            import torch
            import transformers
            from transformers import GPTNeoXForCausalLM
            if torch.__version__!=protocol["runtime"]["torch"] or transformers.__version__!=protocol["runtime"]["transformers"]:
                raise ValueError("imported model-library version differs")
            torch.set_num_threads(protocol["runtime"]["torch_threads"])
            torch.set_num_interop_threads(protocol["runtime"]["interop_threads"])
            torch.use_deterministic_algorithms(True)
            model = GPTNeoXForCausalLM.from_pretrained(str(model_path),local_files_only=True,
                use_safetensors=True,torch_dtype=torch.float32,attn_implementation="eager").eval()
            model.requires_grad_(False)
            runtime = inherited.ActualModel(model,np,torch,started+protocol["resource_limit"]["soft_stop_seconds"])
            parent_state = runtime.state_digest()
            snapshot = helpers.snapshot_all(model)
            parent_head = model.embed_out.weight.detach().cpu().numpy().copy()
            parent_head.flags.writeable = False
            if (parent_state!=protocol["parent_state_sha256"]
                    or helpers.array_digest(parent_head)!=protocol["parent_head_sha256"]
                    or parent_head.shape!=(protocol["vocabulary"],protocol["hidden_width"])
                    or parent_head.dtype!=np.float32):
                raise ValueError("sealed complete parent state/head identity differs")
            if (model.config.tie_word_embeddings
                    or model.embed_out.weight.data_ptr()==model.gpt_neox.embed_in.weight.data_ptr()
                    or model.embed_out.bias is not None or model.config.eos_token_id!=protocol["eos_token"]):
                raise ValueError("registered untied bias-free output head/EOS contract differs")
            parameters = sum(value.numel() for value in model.parameters())
            if parameters!=protocol["parameter_count"] or len(snapshot)!=protocol["snapshot_entries"]:
                raise ValueError("parameter or snapshot entry count differs")
            readonly_digest = helpers.readonly_model_digest(model)
            helpers.verify_head_words(runtime,parent_head)
            results.update(parent_state_sha256=parent_state,parent_head_sha256=helpers.array_digest(parent_head),
                           parameter_count=parameters,snapshot_entries=len(snapshot),readonly_digest=readonly_digest)
            results["environment"].update(torch_threads=torch.get_num_threads(),
                interop_threads=torch.get_num_interop_threads(),threadpools_after_model=threadpool_info(),
                device="cpu",attention="eager",use_cache=False,default_dtype=str(torch.get_default_dtype()),
                float32_matmul_precision=torch.get_float32_matmul_precision(),
                deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
                mkldnn_enabled=bool(torch.backends.mkldnn.enabled),precision_mode_changed=False)
        conduct_study(runtime,snapshot,parent_state,parent_head,readonly_digest,inputs,writable,
            modules,protocol,source,output,results,evidence_state,progress)
        results["complete"] = (len(results["numerical_records"])==len(protocol["kappa"])
                                and len(results["arms"])==len(protocol["kappa"]))
    except BaseException as error:
        failure = error
        results.update(error=repr(error),traceback=traceback.format_exc(),complete=False)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if runtime is not None:
            finalize_parent(runtime,snapshot,parent_state,parent_head,helpers,support,results)
        if not evidence_state["shared_saved"]:
            arrays = {}
            for stage in ("design","parent"):
                for name,pair in evidence_state[stage].items():
                    arrays[stage+"_"+name+"_hidden"],arrays[stage+"_"+name+"_logits"] = pair
            if arrays:
                try:
                    with support.phase(results["phases"],"partial_parent_evidence_after_restoration"):
                        results["partial_parent_evidence"] = support.save_npz(
                            output,"PARTIAL_PARENT_EVIDENCE.npz",arrays,protocol["resource_limit"]["output_bytes"])
                except BaseException as error:
                    results["integrity_errors"].append("partial evidence persistence: "+repr(error))
        with support.phase(results["phases"],"final_source_input_model_hashes"):
            for section,base in (("files",source),("input_files",source),("model",model_path)):
                try:
                    passed = all(digest(base/name)==sha for name,sha in freeze[section].items())
                    results[section+"_unchanged"] = bool(passed)
                    if not passed:
                        results["integrity_errors"].append(section+" binding changed")
                except BaseException as error:
                    results[section+"_unchanged"] = False
                    results["integrity_errors"].append(section+" recheck: "+repr(error))
            try:
                results["source_freeze_unchanged"] = digest(source/"SOURCE_FREEZE.json")==freeze_sha
            except BaseException as error:
                results["source_freeze_unchanged"] = False
                results["integrity_errors"].append("source freeze recheck: "+repr(error))
            if not results["source_freeze_unchanged"]:
                results["integrity_errors"].append("source freeze changed")
        results.update(wall_seconds=time.monotonic()-started,
            process_cpu_seconds=time.process_time()-cpu_started,
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        results["whole_process_budget_passed"] = results["wall_seconds"]<=protocol["resource_limit"]["whole_process_seconds"]
        if not results["whole_process_budget_passed"]:
            results["integrity_errors"].append("whole process budget exceeded")
        if failure is not None or results["integrity_errors"] or results.get("final_parent_restored") is not True:
            results["complete"] = False
        primary = next((arm for arm in results["arms"] if arm["index"]==protocol["primary_arm_index"]),None)
        results["scientific_success"] = bool(results["complete"] and primary is not None
            and primary["kappa"]==protocol["primary_kappa"] and primary.get("scientific_success") is True)
        results["all_arm_observations_complete"] = all(
            not record["accepted"] or any(arm["index"]==record["index"] and arm.get("evaluated")
                                         for arm in results["arms"]) for record in results["numerical_records"])
        encoded = support.safe(results)
        used = sum(path.stat().st_size for path in output.rglob("*") if path.is_file())
        results["output_size_within_budget"] = used+len(json.dumps(encoded,allow_nan=False).encode())+131072<=protocol["resource_limit"]["output_bytes"]
        if not results["output_size_within_budget"]:
            results["complete"]=results["scientific_success"]=False
            results["integrity_errors"].append("registered output budget exceeded")
        try:
            support.write_new(output/"RESULTS.json",results)
        finally:
            if limits is not None:
                limits.restore_original_limits()
            if np_errors is not None:
                np.seterr(**np_errors)
            signal.signal(signal.SIGALRM,previous_alarm)
    print(json.dumps({"complete":results["complete"],"scientific_success":results["scientific_success"],
        "primary_kappa":protocol["primary_kappa"],"numeric_accepted":[r["accepted"] for r in results["numerical_records"]],
        "transfer_members_read":results["transfer_members_read"],"output":str(output)}),flush=True)
    return 0 if results["complete"] else 1


if __name__=="__main__":
    raise SystemExit(main())
