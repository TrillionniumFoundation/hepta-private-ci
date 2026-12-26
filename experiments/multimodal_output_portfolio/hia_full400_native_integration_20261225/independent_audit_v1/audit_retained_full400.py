#!/usr/bin/env python3
"""Read retained bytes/JSON/NPY only; never import model code or load the ELF."""
import argparse
import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import struct
import time
import zipfile

RAW_SHA = "e46696a223d6c1717896656e4bca4a7c2021771a812f813af124e65407b6b631"
PUBLIC_SHA = "1f278e582d310a4a169f90a1e95b25c7cf819e6a9f8ab70af060925bf7c49fa4"
CLOSURE_SHA = "dabd78d6b1fe55c0f56210396271f54b8b3b01a09074e126e075e7b4c111b269"
ELF_SHA = "d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68"
PREFIX = "hia_full400_native_integration_20261225/"
V1 = "full400_integration_v1/"
V2 = "full400_integration_v2/"
RESULT = "runs/first_qualification/result/"
REFERENCE = "weighted_floor_constrained_recovery_v2_20261225/"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def read_zip(raw, prefix=""):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        assert archive.testzip() is None
        assert all(n.startswith(prefix) and not n.endswith("/") for n in names)
        return {n[len(prefix):]: archive.read(n) for n in names}

def manifest_check(files, name, key="files"):
    obj = json.loads(files[name])
    rows = obj[key] if key else obj
    assert set(rows) == set(files) - {name}, (name, len(rows), len(files))
    for p, expected in rows.items():
        assert identity(files[p]) == expected, p
    return {"payload_files": len(rows), "manifest_inclusive_members": len(files),
            "manifest_sha256": sha(files[name]), "all_sha256_and_bytes_passed": True}

def npy_words(raw):
    assert raw[:6] == b"\x93NUMPY"
    major = raw[6]
    if major == 1:
        size = struct.unpack_from("<H", raw, 8)[0]
        begin = 10
    else:
        assert major in (2, 3)
        size = struct.unpack_from("<I", raw, 8)[0]
        begin = 12
    header = ast.literal_eval(raw[begin:begin+size].decode("utf-8"))
    assert header["descr"] == "<f8" and header["fortran_order"] is False
    data = raw[begin+size:]
    assert len(data) == 8 * math.prod(header["shape"])
    assert all(math.isfinite(v[0]) for v in struct.iter_unpack("<d", data))
    return header, data

def path_tuple(value):
    return tuple(tuple(x) for x in value)

def independent_return(code):
    bucket, horizon, cls = code % 16, (code // 16) % 4, code // 64
    assert cls in (1, 2, 3) and horizon in (0, 1, 2)
    budget = {1: 3, 2: 21, 3: 39}[cls]
    assert budget >= 3 + 18*horizon
    action = 0 if horizon == 0 or bucket < 14 else bucket-13
    remaining = budget - (3 if action == 0 else 18)
    return (action + 4*(0 if action == 0 else horizon-1) + 16*remaining
            + 1024*(action == 0))

def audit(options):
    started = time.monotonic()
    raw_bytes = options.raw_archive.read_bytes()
    public_bytes = options.public_archive.read_bytes()
    assert sha(raw_bytes) == RAW_SHA
    assert sha(public_bytes) == PUBLIC_SHA
    raw = read_zip(raw_bytes, PREFIX)
    public = read_zip(public_bytes)
    checks = {"complete_archive": manifest_check(raw, "MANIFEST.json"),
              "public_archive": manifest_check(public, "MANIFEST.json")}
    for p in (set(raw) & set(public)) - {"MANIFEST.json"}:
        assert raw[p] == public[p], p
    common = sorted((set(raw) & set(public)) - {"MANIFEST.json"})
    closure_bytes = raw["frozen_inputs/weighted_floor_complete_recovery_v2.zip"]
    assert sha(closure_bytes) == CLOSURE_SHA
    closure = read_zip(closure_bytes)
    checks["upstream_closure"] = manifest_check(closure, "ARCHIVE_CONTENTS.json", key=None)
    inputs = json.loads(raw[V2+"INPUT_MANIFEST.json"])["files"]
    for p, item in inputs.items():
        if p.startswith("inputs/reference/"):
            data = closure[p[len("inputs/reference/"):]]
        else:
            data = raw["frozen_inputs/native/"+p[len("inputs/"):]]
        assert identity(data) == item, p
    checks["admitted_inputs"] = {"files": len(inputs), "verified": True}
    for version in (V1, V2):
        manifest = json.loads(raw[version+"SOURCE_MANIFEST.json"])
        for p, expected in manifest["execution_files"].items():
            assert identity(raw[version+p]) == expected, version+p
        checks[version.rstrip("/")+"_source"] = {
            "sha256": sha(raw[version+"SOURCE_MANIFEST.json"]),
            "execution_files": len(manifest["execution_files"]), "verified": True}
    revision = json.loads(raw[V2+"REVISION.json"])
    for p in revision["unchanged_files"]:
        assert raw[V1+p] == raw[V2+p], p
    for p in revision["version_identifier_only_edits"]:
        assert raw[V1+p].replace(b"full400_v1", b"full400_v2").replace(
            b"full400.v1", b"full400.v2") == raw[V2+p], p
    elf = raw["frozen_inputs/native/native.so"]
    assert len(elf) == 13720 and sha(elf) == ELF_SHA
    assert elf[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", elf, 18)[0] == 62

    git = json.loads(options.git_observation.read_bytes())
    git_extra = options.git_observation.parent / "git_extra"
    for row in git["files"]:
        p = row["path"]
        if p == options.public_archive.name:
            data = public_bytes
        elif p in public:
            data = public[p]
        else:
            data = (git_extra/p).read_bytes()
        git_blob = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        assert git_blob == row["git_blob"], p
    checks["git_files"] = {"pin": git["pin"], "files": len(git["files"]),
                          "all_blobs_exact": True}

    q = json.loads(raw[V2+RESULT+"QUALIFICATION.json"])
    workload = json.loads(raw[V2+"WORKLOAD.json"])["cases"]
    prior = json.loads(closure[REFERENCE+"results/recovery_v2/RUNTIME_QUALIFICATION.json"])
    export = json.loads(closure[REFERENCE+"exports/recovery_v2/MODEL_EXPORT.json"])
    model = next(x for x in export["models"] if x["name"] == "selected")
    prior_paths = prior["actual_model_executions"]["selected"]["actual_paths"]
    assert q["passed"] and len(q["actual_paths"]) == len(workload) == 172
    assert q["source_before"] == q["source_after"]
    assert q["source_before"]["source_manifest_sha256"] == sha(raw[V2+"SOURCE_MANIFEST.json"])
    assert q["source_before"]["input_manifest_sha256"] == sha(raw[V2+"INPUT_MANIFEST.json"])
    actual_npz_bytes = raw[V2+RESULT+"ACTUAL_ARRAYS.npz"]
    assert sha(actual_npz_bytes) == q["actual_arrays_sha256"]
    actual_npz = read_zip(actual_npz_bytes)
    prior_npz_bytes = closure[REFERENCE+"results/recovery_v2/REPLAY_ARRAYS.npz"]
    prior_npz = read_zip(prior_npz_bytes)
    assert len(actual_npz) == q["retained_array_count"] == 520
    path_numbers = {}
    for context in model["contexts"]:
        order = []
        def visit(key, path):
            order.append((path, key))
            node = context["nodes"][key]
            if len(path) < 2:
                for action in (1, 2):
                    for sign, side in ((-1, "minus"), (1, "plus")):
                        visit(node["refinements"][str(action)][side], path+((action, sign),))
        visit(context["root_key"], ())
        assert len(order) == 21
        path_numbers[context["index"]] = {path:(n,key) for n,(path,key) in enumerate(order)}
    expected_support = set()
    for context in (0, 1):
        for bucket in range(14):
            expected_support.add((context, (), (bucket,)))
        for b0, s0, terminal in itertools.product((14,15), (-1,1), range(14)):
            expected_support.add((context, ((b0-13,s0),), (b0,terminal)))
        for b0, s0, b1, s1 in itertools.product((14,15), (-1,1), (14,15), (-1,1)):
            expected_support.add((context, ((b0-13,s0),(b1-13,s1)), (b0,b1)))
    support, seen_arrays, all_calls = set(), set(), []
    collapsed = defaultdict(list)
    counts = Counter()
    array_checks = []
    mass_errors, terminal_errors = [], []
    for expected, row in zip(workload, q["actual_paths"], strict=True):
        assert all(row[k] == v for k,v in expected.items())
        context, case = row["context"], row["case_index"]
        path = path_tuple(row["actual_path"])
        assert path == path_tuple(row["path"]) and row["validation_passed"]
        consumed = tuple(row["consumed_buckets"])
        support.add((context, path, consumed))
        depth = len(path)
        counts["depth_"+str(depth)] += 1
        assert row["actual_work_units"] == row["work_units"] == 4+18*depth
        assert row["remaining_units"] == 40-row["work_units"]
        assert all(e["status"] == "completed" for e in row["ledger"])
        assert sum(e["units"] for e in row["ledger"]) == row["work_units"]
        ledger_kinds = Counter(e["kind"] for e in row["ledger"])
        assert ledger_kinds == Counter({
            "encoder_and_initial_state": 1,
            "hia_actor_and_public_admission": depth+1,
            "two_terminal_heads": 1,
            **({"selected_innovation_kernel":depth,"qvi_tick":16*depth} if depth else {})})
        counts.update(ledger_kinds)
        node_key = model["contexts"][context]["root_key"]
        probability = 1.0
        visits = row["actual_visits"]
        assert len(visits) == depth+1
        number, terminal_key = path_numbers[context][path]
        assert row["terminal_key"] == terminal_key
        for generation, entry in enumerate(visits):
            node = model["contexts"][context]["nodes"][node_key]
            bucket = consumed[generation] if generation < 2 else 0
            action = path[generation][0] if generation < depth else 0
            assert entry["public_key"] == node_key
            assert entry["generation"] == generation
            assert entry["remaining_before_controller"] == 39-18*generation
            assert entry["bucket"] == bucket and entry["action"] == action
            assert entry["bucket_is_random_draw"] == (generation < 2)
            assert entry["probability"] == ([0.875,0.0625,0.0625] if generation<2 else [1.,0.,0.])
            code = bucket+16*(2-generation)+64*(3-generation)
            call = entry["native_call"]
            assert call["input_code"] == code
            assert call["returned_word"] == independent_return(code)
            assert call["actual_function_returned"] is True and call["ffi_wall_ns"] >= 0
            assert entry["quote_reconciled"] is True
            quote = entry["quote"]
            assert quote["action_code"] == action
            assert quote["charged_units"] == (3 if action == 0 else 18)
            assert quote["done"] == (action == 0)
            assert quote["remaining_budget"] == 39-18*generation-quote["charged_units"]
            all_calls.append(call)
            an = f"c{context}_r{case}_g{generation}_state.npy"
            pn = f"selected_{context}_{number}_{generation}_state.npy"
            av, pv = npy_words(actual_npz[an]), npy_words(prior_npz[pn])
            assert av == pv and av[0]["shape"] == (1,400)
            seen_arrays.add(an)
            array_checks.append({"actual":an,"reference":pn,"data_sha256":sha(av[1]),"words":400})
            if generation < 2:
                probability /= 16
            if action:
                branch = node["refinements"][str(action)]
                sign = path[generation][1]
                assert entry["actual_probability_plus"] == branch["p_plus"]
                assert entry["sampled_sign_for_audit_only"] == sign
                probability *= branch["p_plus"] if sign == 1 else 1-branch["p_plus"]
                node_key = branch["plus" if sign == 1 else "minus"]
        an = f"c{context}_r{case}_outputs.npy"
        pn = f"selected_{context}_{number}_outputs.npy"
        av,pv = npy_words(actual_npz[an]),npy_words(prior_npz[pn])
        assert av == pv and av[0]["shape"] == (1,42)
        seen_arrays.add(an)
        array_checks.append({"actual":an,"reference":pn,"data_sha256":sha(av[1]),"words":42})
        mass_errors.append(abs(probability-row["mass"]))
        assert mass_errors[-1] <= 2e-15
        terminal_errors.append(abs(row["original_terminal_ce"]-
            model["contexts"][context]["nodes"][node_key]["terminal_ce"]))
        assert terminal_errors[-1] <= 2e-13
        assert row["external_net_terminal_ce"] == row["original_terminal_ce"]-0.0005*row["work_units"]
        collapsed[(context,path)].append(row["mass"])
    assert support == expected_support and len(support) == 172
    assert seen_arrays == set(actual_npz) and all_calls == q["native_calls"]
    assert [c["call_index"] for c in all_calls] == list(range(348))
    errors=[]
    for old in prior_paths:
        key=old["context"],path_tuple(old["path"])
        errors.append(abs(math.fsum(collapsed[key])-old["mass"]))
    assert len(collapsed) == len(prior_paths) == 42 and max(errors) <= 2e-13
    records=q["actual_paths"]
    moment=math.fsum(r["mass"]*math.exp(-4*r["external_net_terminal_ce"]) for r in records)/2
    gross=math.fsum(r["mass"]*math.exp(-4*r["original_terminal_ce"]) for r in records)/2
    metrics={"moment":moment,"external_net_ce":-math.log(moment)/4,
             "gross_terminal_ce":-math.log(gross)/4,
             "mean_work":math.fsum(r["mass"]*r["work_units"] for r in records)/2,
             "maximum_work":max(r["work_units"] for r in records)}
    assert all(abs(metrics[k]-q["metrics"][k]) <= 2e-12 for k in metrics)
    assert all(abs(metrics[k]-prior["actual_selected_metrics"][k]) <= 2e-12 for k in metrics)
    assert metrics["mean_work"] == 209/32
    neg=q["rejections"]
    assert len(neg)==11 and all(r["physical_units"]==r["native_calls"]==0 for r in neg[:10])
    assert neg[-1]["physical_units"]==2 and neg[-1]["native_calls"]==0 and neg[-1]["remaining"]==38
    assert sum(r["work_units"] for r in records)==3856
    assert sum(x["units"] for x in neg[-1]["ledger"])==2

    failure=json.loads(raw[V1+RESULT+"QUALIFICATION.json"])
    assert failure["passed"] is False and failure["actual_paths"]==[]
    assert failure["all_runtime_function_counts"]=={} and failure["retained_array_count"]==0
    assert failure["exception"]=="AttributeError" and "F_SEAL_WRITE" in failure["reason"]
    terminals={}
    for version in (V1,V2):
        terminal=json.loads(raw[version+"runs/first_qualification/TERMINAL.json"])
        assert terminal["child_reaped"]
        for name,item in terminal["streams"].items():
            assert identity(raw[version+"runs/first_qualification/"+name])==item
        assert sha(raw[version+RESULT+"QUALIFICATION.json"])==terminal["qualification_sha256"]
        terminals[version.rstrip("/")]={k:terminal[k] for k in
            ("status","exit_code","child_reaped","wall_seconds","scientific_passed","qualification_sha256")}
    source_receipt1=json.loads(raw[V1+"GIT_FREEZE_RECEIPT.json"])
    source_receipt2=json.loads(raw[V2+"GIT_FREEZE_RECEIPT.json"])
    assert source_receipt1==source_receipt2
    assert source_receipt2["source_manifest_sha256"]!=sha(raw[V2+"SOURCE_MANIFEST.json"])
    aux_names=[
        "publication/v1/results/V1_STOP_STATE.json",
        "publication/v1/results/V1_EXECUTOR_SUMMARY.json",
        "publication/v1/results/original_responses/evaluate_terminal_status_raw.json",
        "v2/results/COST_SUMMARY.json",
        "v2/results/retained/native_proof.json",
        "v2/results/retained/lowering_refinement_evidence.json",
        "v2/results/retained/lowering_refinement_assumptions.json",
        "v2/results/retained/evaluation.json"]
    aux={name:(options.aux_root/name).read_bytes() for name in aux_names}
    stop=json.loads(aux[aux_names[0]])
    status_envelope=json.loads(aux[aux_names[2]])
    status=json.loads(status_envelope["content"][0]["text"])
    assert status["state"]=="timed_out" and status["exit_code"]==124 and status["terminal_publication_confirmed"]
    assert stop["evaluation"]["successful_bound_domain_report"] is False
    proof=json.loads(aux["v2/results/retained/lowering_refinement_evidence.json"])
    assert proof["outcome"]=="proved" and proof["deadline_met"]
    assert proof["artifact_binding"]["final_image_sha256"]==ELF_SHA
    assumptions=json.loads(aux["v2/results/retained/lowering_refinement_assumptions.json"])
    evaluation=json.loads(aux["v2/results/retained/evaluation.json"])
    assert evaluation["planned_workload_complete"] and evaluation["report_complete"]
    assert evaluation["termination_confirmed"] and evaluation["adopted"] is False
    assert evaluation["net_optimization_benefit_proved"] is False
    privacy=[]
    for name,data in public.items():
        if name.endswith((".json",".py",".md",".patch",".txt")) and b"/home/" in data:
            privacy.append(name)
    report={
        "schema":"hepta.hia.full400.independent-retained-audit.v1",
        "created_utc":datetime.now(timezone.utc).isoformat(),
        "audit_mode":"stdlib-only retained ZIP/JSON/NPY/Git-byte inspection",
        "scientific_reexecution":False,"model_imports":0,"model_forwards":0,"native_library_loads":0,
        "hia_tool_calls":0,"files_modified_in_originals":0,
        "audited_repository_pin":git["pin"],"checks":checks,
        "archives":{"complete":identity(raw_bytes),"public":identity(public_bytes),
                    "upstream_closure":identity(closure_bytes),
                    "actual_arrays":identity(actual_npz_bytes),"reference_arrays":identity(prior_npz_bytes)},
        "common_payload_exact_count":len(common),
        "source_revision":{"unchanged_files":revision["unchanged_files"],
            "identifier_only_files":revision["version_identifier_only_edits"],
            "functional_loader_files":revision["functional_edits"],
            "scientific_inputs_equal":True,"workload_equal":True,"elf_equal":True},
        "execution":{"positive_traces":len(records),"positive_native_calls":len(all_calls),
            "physical_paths":len(collapsed),"ledger_operation_counts":dict(counts),
            "positive_work":3856,"negative_work":2,"total_validation_work":3858,
            "negative_preflight_cases":10,"negative_paid_unknown_context":1,
            "positive_qvi_ticks":counts["qvi_tick"],
            "positive_initializations":counts["encoder_and_initial_state"],
            "total_initializations_including_negative":counts["encoder_and_initial_state"]+1,
            "metrics_reconstructed":metrics,"mass_reconstruction_max_error":max(mass_errors),
            "collapsed_mass_max_error":max(errors),"terminal_metadata_max_error":max(terminal_errors),
            "native_elf":identity(elf),"all_native_integer_returns_reconciled":True,
            "terminals":terminals},
        "array_comparison":{"arrays":len(array_checks),"state_arrays":348,"output_arrays":172,
            "float64_words":sum(x["words"] for x in array_checks),
            "dtype_shape_c_order_bytes_equal":True,"finite":True,"records":array_checks},
        "runtime_boundary":{"hia":"retained u8-to-u32 floor_actor scalar unsigned ELF",
            "physics":"NumPy F64 encoder/initial400/selected innovation/16-step segments/terminal heads",
            "rust_float_executor_called":False,"hia_full400_float":False,
            "state_dependent_hia_actor":False,"policy_nonterminal":[14/16,1/16,1/16],
            "admission":"exact known public observation, generation, budget, full400 state key",
            "model_coverage":"two already-known public synthetic contexts; no holdout"},
        "proof":{"outcome":proof["outcome"],"queries":len(proof["queries"]),
            "profile":proof["profile"],"scope":"one retained scalar ELF under explicit trusted assumptions",
            "assumption_ids":[x["id"] for x in assumptions["assumptions"]],
            "assumptions_proved_here":False,"whole_python_numpy_machine_proof":False,
            "evaluation_report_complete":evaluation["report_complete"],"adopted":False},
        "first_failures":{"upstream_trap_actor_v1":{"process_state":"timed_out","exit_code":124,
            "completed_native_calls":None,"successful_bound_domain_report":False,
            "timeout_cause_established":False,"cost_not_inferred_zero":True},
            "integration_loader_v1":{"exception":"AttributeError","before_cdll":True,
            "native_calls":0,"physics_calls":0,"retained_arrays":0,
            "qualification_sha256":sha(raw[V1+RESULT+"QUALIFICATION.json"])}},
        "provenance_gap":{"v2_git_receipt_copied_v1":True,
            "receipt_commit":source_receipt2["commit"],
            "receipt_source_manifest_sha256":source_receipt2["source_manifest_sha256"],
            "actual_v2_source_manifest_sha256":sha(raw[V2+"SOURCE_MANIFEST.json"]),
            "local_source_before_after_verified":True,
            "v2_prior_git_publication_proved":False,
            "observed_v2_path_commit_history":git["v2_history_by_path"],
            "do_not_rewrite_original_receipt":True},
        "derived_publication_privacy":{"files_with_absolute_home_prefix":privacy,
            "scientific_blocker":False,"originals_unchanged":True},
        "auxiliary_evidence":{name:identity(data) for name,data in aux.items()},
        "wall_seconds":time.monotonic()-started}
    return report

def main():
    parser=argparse.ArgumentParser()
    for name in ("raw-archive","public-archive","git-observation","aux-root","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    options=parser.parse_args()
    if options.output.exists():
        raise FileExistsError("Audit output must be create-only")
    result=audit(options)
    options.output.parent.mkdir(parents=True,exist_ok=True)
    options.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"verified":True,"audit_wall_seconds":result["wall_seconds"],
        "git_files":result["checks"]["git_files"]["files"],
        "arrays":result["array_comparison"]["arrays"],
        "float64_words":result["array_comparison"]["float64_words"],
        "positive_traces":result["execution"]["positive_traces"],
        "native_returns":result["execution"]["positive_native_calls"],
        "native_qvi_ticks":result["execution"]["positive_qvi_ticks"],
        "output_sha256":sha(options.output.read_bytes())}))
if __name__=="__main__":
    main()
