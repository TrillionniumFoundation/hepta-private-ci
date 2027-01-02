"""One metadata phase or one scientific phase; Root is the only dispatcher."""
import os, pathlib, resource, signal, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import owner_common as C

START = time.monotonic()
WORK_END = START + 100.0

class StopRun(BaseException):
    pass

def hard_stop(signum, frame):
    os._exit(124 if signum == signal.SIGALRM else 143)

def cpu_stop(signum, frame):
    raise StopRun("CPU_SOFT_LIMIT")

def resources():
    allowed = os.sched_getaffinity(0)
    C.need(bool(allowed), "CPU_AFFINITY")
    os.sched_setaffinity(0, {min(allowed)})
    priority = os.getpriority(os.PRIO_PROCESS, 0)
    if priority < 15:
        os.nice(15-priority)
    resource.setrlimit(resource.RLIMIT_AS, (448*C.MIB, 448*C.MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (38, 40))
    resource.setrlimit(resource.RLIMIT_FSIZE, (C.FILE_CAP, C.FILE_CAP))
    signal.signal(signal.SIGALRM, hard_stop)
    signal.signal(signal.SIGTERM, hard_stop)
    signal.signal(signal.SIGXCPU, cpu_stop)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, START+106-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK, C.HANDLED)
    sys.set_int_max_str_digits(350000)

def due():
    if time.monotonic() >= WORK_END:
        raise TimeoutError("GLOBAL_WORK_DEADLINE")

def config(path):
    raw = C.regular(path)
    d = C.json_load(raw)
    C.need(type(d) is dict and set(d) == {"schema", "execution_id", "inputs"}
           and d["schema"] == "hepta.train30.signed12.run-config.v1"
           and d["execution_id"] == C.KEY, "FIXED_RUN_CONFIG")
    descriptors = d["inputs"]
    C.need(type(descriptors) is dict and set(descriptors) == set(C.INPUTS), "EXACT_FOUR_INPUTS")
    paths = {}
    for key in sorted(C.INPUTS):
        item = descriptors[key]
        C.need(type(item) is dict and set(item) == {"path", "bytes", "sha256"}
               and {"bytes": item["bytes"], "sha256": item["sha256"]} == C.INPUTS[key],
               "EXACT_SAVED_INPUT_DESCRIPTOR")
        p = pathlib.Path(item["path"])
        C.need(p.is_absolute() and str(p.resolve(strict=True)) == str(p), "EXACT_INPUT_PATH")
        paths[key] = p
    C.need(len(set(paths.values())) == 4, "FOUR_DISTINCT_INPUT_PATHS")
    return raw, d, paths

def admission(path, freeze_sha, cfg_raw, source_before, runtime_before):
    raw = C.regular(path)
    a = C.json_load(raw)
    C.need(a["schema"] == "hepta.train30.signed12.root-science-admission.v1"
           and a["execution_id"] == C.KEY and a["scientific_execution_admitted"] is True
           and a["review_pass"] is True and a["metadata_authoritative_external_success"] is True\
           and a["source_freeze_sha256"] == freeze_sha
           and a["config_sha256"] == C.identity(cfg_raw)["sha256"], "ROOT_BOUND_ADMISSION")
    C.need(type(a["source_review_sha256"]) is str
           and C.re.fullmatch("[0-9a-f]{64}", a["source_review_sha256"]), "SOURCE_REVIEW_IDENTITY")
    bound = {}
    for key, rel in (("metadata_result", "metadata_once/RESULT.json"),
                     ("metadata_runtime", "metadata_once/RUNTIME_BEFORE.json"),
                     ("metadata_outer", "metadata_outer_once/OBSERVATION.json")):
        item = a[key]
        C.need(set(item) == {"bytes", "sha256"}, "METADATA_DESCRIPTOR")
        bound[key] = C.json_load(C.regular(C.ROOT/rel, item))
    m, outer = bound["metadata_result"], bound["metadata_outer"]
    C.need(m["schema"] == "hepta.train30.signed12.metadata-result.v1" and m["execution_id"] == C.KEY
           and m["source_identity"] == source_before and m["config_identity"] == C.identity(cfg_raw)
           and m["input_identities"] == C.INPUTS and m["target_imports"] == 0,
           "FRESH_METADATA_BINDING")
    C.need(bound["metadata_runtime"] == runtime_before, "ACTUAL_RUNTIME_SAME_AS_METADATA")
    C.need(outer["execution_id"] == C.KEY and outer["phase"] == "metadata"
           and outer["child_exit_code"] == 0 and outer["child_reaped"] is True
           and outer["timed_out"] is False and outer["success"] is True,
           "ACTUAL_METADATA_OUTER_SUCCESS")
    C.need(a.get("cheap_result_authoritative_external_success") is True
           and a.get("cheap_result_sha256") == C.INPUTS["cheap"]["sha256"]
           and a.get("one_new_LP_only") is True, "ROOT_COMPLETED_CHEAP_AND_ONE_LP_GATE")
    approval = {"root_actual_cheap_outer_success_verified":True,
                "root_source_runtime_input_binding_verified":True,
                "cheap_result_sha256":C.INPUTS["cheap"]["sha256"],
                "scientific_execution_admitted":True,"one_new_LP_only":True}
    return C.identity(raw), approval

def main():
    resources()
    C.need(len(sys.argv) in (4, 5), "EXACT_WORKER_ARGUMENTS")
    phase, cfg_path, freeze_sha = sys.argv[1:4]
    C.need(phase in ("metadata", "science") and len(sys.argv) == (4 if phase == "metadata" else 5),
           "ONE_FIXED_PHASE")
    out = C.ROOT/("metadata_once" if phase == "metadata" else "actual_once")
    out.mkdir(mode=0o700)
    C.dirsync(C.ROOT)
    evidence = C.Evidence(out)
    stage, success = "intent", False
    before_source = before_runtime = cfg_raw = input_raw = input_paths = None
    final_errors, target_loaded, result = [], False, None
    scientific_returned = False
    evidence.save("INTENT.json", {"schema": "hepta.train30.signed12.intent.v1", "execution_id": C.KEY,
        "phase": phase, "source_freeze_sha256": freeze_sha, "automatic_retry": False,
        "target_imports_before_source_runtime_admission": 0,
        "budgets": {"CPU_soft_hard_child": [38,40], "AS_child_bytes": 448*C.MIB,
                    "work_seconds": 100, "alarm_exit_trigger_seconds": 106,
                    "outer_success_child_exit_seconds": 114}})
    try:
        stage = "source_and_input_before"
        before_source = C.source_identity(freeze_sha)
        evidence.save("SOURCE_BEFORE.json", before_source)
        cfg_raw, cfg, input_paths = config(pathlib.Path(cfg_path).resolve(strict=True))
        input_raw = {key: C.regular(input_paths[key], C.INPUTS[key]) for key in sorted(C.INPUTS)}
        evidence.save("INPUT_BEFORE.json", {"config": C.identity(cfg_raw), "inputs": {key: C.identity(value) for key, value in input_raw.items()}})
        stage = "runtime_before"
        before_runtime = C.runtime_identity()
        evidence.save("RUNTIME_BEFORE.json", before_runtime)
        due()
        if phase == "metadata":
            result = {"schema": "hepta.train30.signed12.metadata-result.v1", "execution_id": C.KEY,
                      "source_identity": before_source, "config_identity": C.identity(cfg_raw),
                      "input_identities": C.INPUTS, "runtime_identity": C.identity(C.wire(before_runtime)),
                      "target_imports": 0, "target_function_calls": 0, "scientific_execution_admitted": False}
        else:
            stage = "admission_before_target_import"
            adm, science_approval = admission(pathlib.Path(sys.argv[4]).resolve(strict=True), freeze_sha, cfg_raw,
                            before_source, before_runtime)
            evidence.save("ADMISSION_BOUND.json", {"descriptor": adm, "source_review_bound": True,
                          "scope": "Root approval is separately required; this file does not grant authority."})
            due()
            stage = "target_import"
            from source import run_fixed as S
            target_loaded = True
            modules = C.loaded_target_closure(before_source)
            evidence.save("CONSUMED_TARGET_MODULES.json", {"modules": modules,
                          "module_count": len(modules), "model_or_score_modules": 0})
            stage = "one_signed25_IDEAL_truth_LP"
            full_records = {"SIGNED25_PROBLEM":"PROBLEM.private.json",
                            "SIGNED25_PROPOSAL":"PROPOSAL.private.json",
                            "SIGNED25_INDEPENDENT_RESULT":"CHECK.private.json"}
            def capture(event, value):
                if event in full_records:
                    filename = full_records[event]
                    desc = evidence.save(filename, value)
                    evidence.emit(event+"_SAVED", {"path":filename, **desc})
                else:
                    evidence.emit(event, value)
            result = S.run_fixed({k:input_raw[k] for k in ("domain","truth","joint")},
                input_raw["cheap"], C.INPUTS["cheap"], science_approval,
                deadline=float(WORK_END), guard=due, emit=capture)
            scientific_returned = True
            result["execution_id"] = C.KEY
            result["semantic_layers"] = {"rational_continuous": "only independently verified supplied LPs",
                "F32_realizability": "not evaluated", "actual_binary64_classification": "not qualified",
                "full_trajectory_NDU": "not evaluated"}
        stage = "save_result_before_postcheck"
        evidence.save("RESULT.json", result)
        success = True
    except BaseException as exc:
        final_errors.append({"phase": stage, "error_class": type(exc).__name__,
                             "message": str(exc)[:1024]})
        try:
            evidence.save("FAILURE.json", {"execution_id": C.KEY, "phase": stage,
                "errors": final_errors, "target_loaded": target_loaded,
                "scientific_body_returned": scientific_returned, "evidence_counts": evidence.counts(),
                "no_retry": True, "infeasibility_inferred_from_failure": False})
        except BaseException as saving:
            final_errors.append({"phase": "failure_write", "error_class": type(saving).__name__})
        success = False

    stage = "postcheck"
    try:
        evidence.close()
    except BaseException as exc:
        success = False; final_errors.append({"phase": "journal_close", "error_class": type(exc).__name__})
    post = {}
    for name, function in (
        ("source", (lambda: C.source_after(before_source)) if before_source is not None else None),
        ("runtime", C.runtime_identity if before_runtime is not None else None),
        ("input", (lambda: {"config": C.regular(pathlib.Path(cfg_path).resolve(strict=True), keep=False),
                            "inputs": {key: C.regular(p, keep=False) for key, p in input_paths.items()}}) if input_paths is not None else None)):
        if function is None:
            post[name] = {"observed": False, "equal": None}
            success = False
            continue
        try:
            value = function()
            C.put(out/(name.upper()+"_AFTER.json"), C.wire(value))
            prior = before_source if name == "source" else before_runtime if name == "runtime" else {
                "config": C.identity(cfg_raw), "inputs": {key: C.identity(value) for key, value in input_raw.items()}}
            equal = value == prior
            diff = {"observed": True, "equal": equal,
                    "before_sha256": C.identity(C.wire(prior))["sha256"],
                    "after_sha256": C.identity(C.wire(value))["sha256"]}
            C.put(out/(name.upper()+"_DIFF.json"), C.wire(diff))
            post[name] = diff
            if not equal:
                success = False
                final_errors.append({"phase": "postcheck_"+name, "error_class": "IdentityMismatch"})
        except BaseException as exc:
            success = False
            post[name] = {"observed": False, "equal": None, "error_class": type(exc).__name__}
            final_errors.append({"phase": "postcheck_"+name, "error_class": type(exc).__name__})
    if final_errors:
        try:
            C.put(out/"POSTCHECK_OR_FAILURE_ERRORS.json", C.wire({"errors": final_errors}))
        except BaseException:
            success = False
    intended_exit = 0 if success else 1
    terminal = {"schema": "hepta.train30.signed12.worker-terminal.v1", "execution_id": C.KEY,
        "phase": phase, "scientific_body_returned": scientific_returned,
        "metadata_only": phase == "metadata", "target_loaded": target_loaded,
        "target_module_names_at_terminal": sorted(n for n in sys.modules if n == "source" or n.startswith("source.")),
        "stage_a_adapter_calls": 0,
        "scientific_counts_if_returned": None if result is None else result.get("counts", {}),
        "source_runtime_input_postchecks": post, "errors": final_errors,
        "evidence_counts": evidence.counts(), "intended_exit_before_final_manifest": intended_exit,
        "elapsed_before_terminal_seconds": time.monotonic()-START,
        "actual_exit_requires_outer_observation": True,
        "all_exact_LPs_verified": bool(result and result.get("status") == "COMPLETE_EXACT_LP"),
        "incomplete_is_infeasible": False, "automatic_retry": False}
    try:
        C.put(out/"TERMINAL.json", C.wire(terminal))
        members = C.inventory(out)
        C.put(out/"EVIDENCE_MANIFEST.json", C.wire({"schema": "hepta.train30.signed12.evidence-manifest.v1",
              "execution_id": C.KEY, "phase": phase, "self_excluded": True, **members}))
        C.inventory(out)
        C.full_task_output_inventory()
        C.dirsync(out); C.dirsync(C.ROOT)
        if time.monotonic()-START >= 106:
            intended_exit = 1
    except BaseException as exc:
        intended_exit = 1
        try:
            raw = C.wire({"execution_id": C.KEY, "finalization_error_class": type(exc).__name__,
                          "original_prefix_preserved": True})
            os.write(2, raw)
        except BaseException:
            pass
    raw = C.wire({"execution_id": C.KEY, "phase": phase, "intended_exit_code": intended_exit,
                  "elapsed_after_fsync_seconds": time.monotonic()-START,
                  "scientific_body_returned": scientific_returned,
                  "evidence_counts": evidence.counts()})
    view = memoryview(raw)
    while view:
        n = os.write(1, view)
        if n <= 0:
            return 1
        view = view[n:]
    return intended_exit

if __name__ == "__main__":
    raise SystemExit(main())
