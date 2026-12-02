"""Explicit continuation of the unchanged public six-row subset family.

The original run remains timed_out. Three completed singleton word-check
receipts are inherited without reconstructing them as saved native arrays.
Only the missing singleton models and possibly the fixed selected model run.
"""
import ast
from collections import OrderedDict
import copy
import ctypes
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time

CPU0, WALL0 = time.process_time(), time.monotonic()

import numpy as np
import torch
from torch import nn, optim
from torch.nn import functional as F

from certificate_check import certify, choose, parameter_bytes, rational, sha, source_graph
from transporter_model import INITIAL, exact_values

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent
OUT = ROOT/"execution_v1"
PRIOR = OLD/"subset_ablation_v2"
INHERITED_MASKS = (1,2,4)
OLD_NATIVE_LOWER, OLD_NATIVE_UPPER = 49488, 50176
ROWS = (2,6,7,8,9,17)
DECODERS = ("official_first_available","masked_argmax_control")
COUNTS = {"native_attempts":0,"native_completed":0,"native_models_constructed":0,
          "subset_logit_rows":0,"subset_value_solves":0,"subset_certificates_checked":0,
          "original_certificates_checked":0,"algebraic_logit_evaluations":0,
          "algebraic_logit_rows_including_recomputed_checks":0,"shared_integer_hidden_rows":0}
OWNED = False


def budget():
    if time.monotonic()-WALL0 > 560:
        raise TimeoutError("frozen whole-study deadline")


def raw_json(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def write(path, raw):
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise ValueError("exclusive output readback")
    return {"bytes":len(raw),"sha256":sha(raw)}


def dump(path, value):
    return write(path,raw_json(value))


def progress(stage):
    body = raw_json({"stage":stage,"counters":COUNTS,"CPU_seconds":time.process_time()-CPU0,
                     "wall_seconds":time.monotonic()-WALL0})
    with (OUT/"PROGRESS.jsonl").open("ab") as handle:
        handle.write(body)
        handle.flush()
        os.fsync(handle.fileno())


def verify_sources(freeze):
    for name, item in freeze["inherited_inputs"].items():
        path = Path(name)
        if path.is_symlink() or path.stat().st_size != item["bytes"] or sha(path.read_bytes()) != item["sha256"]:
            raise ValueError("inherited failed-run source or receipt changed")
    for name, digest in freeze["files"].items():
        path = ROOT/name
        if path.is_symlink() or sha(path.read_bytes()) != digest:
            raise ValueError("new frozen source changed")
    old_raw = (OLD/"SOURCE_FREEZE.json").read_bytes()
    if sha(old_raw) != "b195899e7d0ce00b1de998021ce3fbeadd23fac8499bcfea96268deab9c446b5":
        raise ValueError("original source freeze identity")
    for name, digest in json.loads(old_raw)["files"].items():
        budget()
        path = OLD/name
        if path.is_symlink() or sha(path.read_bytes()) != digest:
            raise ValueError("original source/input changed")
    for name, item in freeze["original_outputs"].items():
        path = OLD/"execution_v1"/name
        if path.is_symlink() or path.stat().st_size != item["bytes"] or sha(path.read_bytes()) != item["sha256"]:
            raise ValueError("original output changed")


def verify_runtime():
    raw = (OLD/"NATIVE_FILES.json").read_bytes()
    if sha(raw) != "edac1ab6e71e8e3f9ddc287ab2759bce7b09aed9111c43a24cc621f84a1bb2df":
        raise ValueError("frozen native inventory")
    rows = json.loads(raw)["files"]
    if len(rows) != 135:
        raise ValueError("135 native runtime files")
    core = json.loads((OLD/"INITIAL_RUNTIME_INVENTORY.json").read_bytes())["pins"]
    rows = rows + [{"path":path,**item} for path,item in core.items()]
    total = 0
    for item in rows:
        budget()
        path = Path(item["path"])
        if "resolved_path" in item and str(path.resolve(strict=True)) != item["resolved_path"]:
            raise ValueError("runtime resolution")
        if path.stat().st_size != item["bytes"]:
            raise ValueError("runtime size")
        h = hashlib.sha256()
        with path.open("rb") as handle:
            while block := handle.read(1048576):
                h.update(block)
                total += len(block)
        if h.hexdigest() != item["sha256"]:
            raise ValueError("runtime content")
    names = ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
             "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS")
    if any(os.environ.get(name) != "1" for name in names):
        raise ValueError("fixed native thread environment")
    libc = ctypes.CDLL(None)
    libc.fegetround.restype = ctypes.c_int
    if libc.fegetround() != 0:
        raise ValueError("round-to-nearest")
    return {"native_files":135,"additional_core_checks":len(core),
            "bytes_hashed_including_duplicates":total,"fegetround":0}


def model_class():
    body = ast.parse((OLD/"upstream/bc_nn_agent.py").read_text())
    definitions = [node for node in body.body if isinstance(node,ast.ClassDef) and node.name=="BCNetwork"]
    if len(definitions) != 1:
        raise ValueError("actual upstream class")
    scope = {"torch":torch,"nn":nn,"optim":optim,"F":F,"OrderedDict":OrderedDict,
             "np":np,"List":list,"DEVICE":torch.device("cpu")}
    exec(compile(ast.Module(body=definitions,type_ignores=[]),"<pinned-BCNetwork>","exec"),scope)
    return scope["BCNetwork"]


def edited(best, mask):
    item = copy.deepcopy(best)
    for bit,row in enumerate(ROWS):
        if item["layers"][1]["W"][row][14] != -2:
            raise ValueError("frozen edit before-word")
        if mask & (1<<bit):
            item["layers"][1]["W"][row][14] = -1
    return item


def native_check(Network, best, mask, states, expected):
    item = edited(best,mask)
    model = Network(10,[32,32],6,lr=1e-3).eval()
    COUNTS["native_models_constructed"] += 1
    with torch.no_grad():
        for layer,saved in zip(model.layers,item["layers"]):
            layer.weight.copy_(torch.tensor(saved["W"],dtype=torch.float32))
            layer.bias.copy_(torch.tensor(saved["b"],dtype=torch.float32))
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    words = []
    progress("native_mask_%02d_started"%mask)
    with torch.inference_mode():
        for index,state in enumerate(states):
            budget()
            COUNTS["native_attempts"] += 1
            value = model.forward(np.asarray(state,dtype=np.float32)).detach().cpu().numpy()
            COUNTS["native_completed"] += 1
            target = np.asarray(expected[index],dtype=np.float32)
            if value.shape != (6,) or not np.isfinite(value).all():
                raise ValueError("actual native forward contract")
            if not np.array_equal(value.view(np.uint32),target.view(np.uint32)):
                raise ValueError("native single-row/selected word disagreement")
            words.append(value.copy())
            if COUNTS["native_completed"] % 1024 == 0:
                progress("native_checked_prefix")
    if COUNTS["native_attempts"] > 65984:
        raise ValueError("fixed continuation actual forward budget")
    actual = np.asarray(words,dtype=np.float32)
    buffer = io.BytesIO()
    np.save(buffer,actual,allow_pickle=False)
    pin = write(OUT/("native_mask_%02d.npy"%mask),buffer.getvalue())
    dump(OUT/("native_mask_%02d.receipt.json"%mask),{"mask":mask,"actual_native_output":pin,
        "completed_rows":len(states),"all_f32_words_equal":True,
        "new_segment_counters":COUNTS.copy()})
    progress("native_mask_%02d_complete"%mask)
    return actual



def recover_original_prefix(freeze):
    prior_source = (PRIOR/"SOURCE_FREEZE.json").read_bytes()
    if sha(prior_source) != "09d311fcbb074d20570f93668845790352db9c0e3b5e1ba456279f17b716a971":
        raise ValueError("original failed-study freeze")
    for name,digest in json.loads(prior_source)["files"].items():
        path = PRIOR/name
        if path.is_symlink() or sha(path.read_bytes()) != digest:
            raise ValueError("failed-study source changed")
    prior_native = freeze["prior_native"]
    old_dir = Path(prior_native["job_directory"])
    request = json.loads((old_dir/"request.json").read_bytes())
    start = json.loads((old_dir/"started.json").read_bytes())
    terminal = json.loads((old_dir/"exit.json").read_bytes())
    if (request["job_id"] != prior_native["job_id"]
        or request["request_digest"] != prior_native["request_digest"]
        or request["launch_nonce"] != prior_native["launch_nonce"]
        or start["launch_nonce"] != request["launch_nonce"]
        or terminal["launch_nonce"] != request["launch_nonce"]
        or terminal["job_id"] != request["job_id"]
        or terminal["exit_code"] != 124 or terminal["timed_out"] is not True
        or terminal["cancelled"] is not False or terminal["output_complete"] is not True
        or terminal["output_durable"] is not True):
        raise ValueError("original authoritative timed-out chain")
    for stream in ("stdout","stderr"):
        if terminal["log_bytes"][stream] != {"seen":0,"stored":0} or terminal["log_truncated"][stream]:
            raise ValueError("original no-log terminal evidence changed")
    raw = (PRIOR/"execution_v1/PROGRESS.jsonl").read_bytes()
    if not raw.endswith(b"\n"):
        raise ValueError("incomplete original progress record")
    events = [json.loads(line) for line in raw.splitlines()]
    complete = [row for row in events if row["stage"].startswith("native_mask_") and row["stage"].endswith("_complete")]
    if [row["stage"] for row in complete] != ["native_mask_01_complete","native_mask_02_complete","native_mask_04_complete"]:
        raise ValueError("exact inherited native singleton prefix")
    for index,row in enumerate(complete,1):
        if row["counters"]["native_attempts"] != index*16496 or row["counters"]["native_completed"] != index*16496:
            raise ValueError("complete-event actual counter")
    if events[-1] != complete[-1] or events[0]["stage"] != "original_certificates_complete":
        raise ValueError("unexpected original event suffix")
    for row in events:
        if any(row["counters"][key] != 0 for key in ("subset_certificates_checked","subset_value_solves","subset_logit_rows")):
            raise ValueError("prior subset performance outcome existed")
    audit = json.loads((PRIOR/"execution_v1/ORIGINAL_CERTIFICATE_AUDIT.json").read_bytes())
    if (audit["status"] != "COMPLETE" or len(audit["cases"]) != 32
        or audit["model_forwards"] != 0 or audit["new_value_solves"] != 0
        or not audit["complete_candidate_and_inverse_byte_check"]
        or any(row["exact_Bellman_residual"] != 0 or row["least_fixed_point_certified"] is not True for row in audit["cases"])):
        raise ValueError("inherited complete original32 certificate audit")
    if {p.name for p in (PRIOR/"execution_v1").iterdir()} != {"INTENT.json","PROGRESS.jsonl","ORIGINAL_CERTIFICATE_AUDIT.json"}:
        raise ValueError("original prefix output domain changed")
    return {"original_job_id":request["job_id"],"original_state":"timed_out",
        "original_exit_code":124,"original_launch_nonce":request["launch_nonce"],
        "original_request_digest":request["request_digest"],
        "original_source_freeze_sha256":sha(prior_source),
        "original_native_call_count_interval":[OLD_NATIVE_LOWER,OLD_NATIVE_UPPER],
        "original_completed_native_masks":list(INHERITED_MASKS),
        "original_native_arrays_saved":False,
        "original_original32_certificate_audit_sha256":sha((PRIOR/"execution_v1/ORIGINAL_CERTIFICATE_AUDIT.json").read_bytes()),
        "original_supervisor_elapsed_seconds":(terminal["at_unix_ms"]-start["at_unix_ms"])/1000,
        "original_CPU_seconds":None,
        "original_CPU_unknown_reason":"No science RESULT/FAILURE or retained CPU accounting receipt; never inferred from elapsed time",
        "possible_repeated_unrecorded_prefix_calls_upper":688,
        "original_study_completion_claimed":False,
        "native_reuse_evidence_scope":"Frozen original source complete events after all finite/F32 word checks; per-state native arrays not retained; original post-runtime check not reached",
        "continuation_post_runtime_check_scope":"A new full same-file hash check follows the original observed interval; it is a later observation, not an original-run tail receipt"}


def load_original_evidence_without_repeat_audit():
    certificate = json.loads((OLD/"execution_v1/VALUE_CERTIFICATES.json").read_bytes())
    with np.load(OLD/"execution_v1/NATIVE_LOGITS.npz",allow_pickle=False) as z:
        states,logits = z["states"].copy(),z["logits"].copy()
    if states.dtype != np.int64 or states.shape != (16496,10) or logits.dtype != np.float32 or logits.shape != (4,16496,6):
        raise ValueError("original native cache shape/dtype")
    if len({tuple(row) for row in states}) != len(states):
        raise ValueError("original native state bijection")
    graph = source_graph((OLD/"upstream/transporter.prism").read_text(),3,budget)
    order = [tuple(row) for row in certificate["3"]["states"]]
    if len(order) != len(set(order)) or set(order) != set(graph) or sorted(graph) != [tuple(row) for row in states]:
        raise ValueError("source-reenumerated three-job state domain")
    values = {}
    for decoder in DECODERS:
        for reserve in (0,4):
            key = "/".join(map(str,("best",decoder,3,reserve)))
            rows = certificate["3"]["values"][key]
            if len(rows) != len(order):
                raise ValueError("complete original best value vector")
            values[key] = dict(zip(order,map(rational,rows)))
    return {3:graph},values,states,logits


def main():
    global OWNED
    if len(sys.argv) != 2:
        raise ValueError("one externally pinned source freeze")
    freeze_raw = (ROOT/"SOURCE_FREEZE.json").read_bytes()
    if sha(freeze_raw) != sys.argv[1]:
        raise ValueError("source freeze identity")
    freeze = json.loads(freeze_raw)
    verify_sources(freeze)
    if (platform.python_version(),np.__version__,torch.__version__) != ("3.12.3","2.1.3","2.11.0+cpu"):
        raise ValueError("frozen CPU profile")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.backends.mkldnn.enabled = False
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(0)
    OUT.mkdir(mode=0o700,exist_ok=False)
    OWNED = True
    dump(OUT/"INTENT.json",{"source_freeze_sha256":sha(freeze_raw),
          "family_masks":list(range(64)),"selection":"minimum popcount, then smallest mask",
          "new_segment_actual_forward_cap":65984,"cumulative_native_forward_upper_cap":116160,
          "inherited_masks":[1,2,4],"missing_singleton_masks":[8,16,32],
          "selected_if_inherited":"use completed original word-check receipt; no reconstructed array called native",
          "new_gradient_steps":0,"new_external_LLM_requests":0,
          "new_private_worlds":0,"new_final_worlds":0,"automatic_retry":False})
    prefix = recover_original_prefix(freeze)
    dump(OUT/"INHERITED_PREFIX.json",prefix)
    runtime_before = verify_runtime()
    graphs,original_values,states,old_logits = load_original_evidence_without_repeat_audit()
    progress("original_evidence_loaded_without_repeat_audit")
    state_index = {tuple(row):index for index,row in enumerate(states)}
    best = json.loads((OLD/"upstream/best.json").read_bytes())
    arrays = []
    for layer in best["layers"]:
        w,b = np.asarray(layer["W"]),np.asarray(layer["b"])
        if not np.isfinite(w).all() or not np.isfinite(b).all() or not np.equal(w,np.floor(w)).all() or not np.equal(b,np.floor(b)).all():
            raise ValueError("all stored best parameters are integers")
        arrays.append((w.astype(np.int64),b.astype(np.int64)))
    (w0,b0),(w1,b1),(w2,b2) = arrays
    if [w.shape for w,b in arrays] != [(32,10),(32,32),(6,32)] or len(parameter_bytes(best["layers"])) != 6424:
        raise ValueError("frozen original architecture")
    # These small integer arrays are independently bounded before using int64.
    if max(int(np.max(np.abs(a))) for pair in arrays for a in pair) > 16 or int(np.max(np.abs(states))) > 16:
        raise ValueError("fixed int64 no-overflow input envelope")
    COUNTS["shared_integer_hidden_rows"] = len(states)
    h0 = np.maximum(states @ w0.T+b0,0)
    a1 = h0 @ w1.T+b1
    h1 = np.maximum(a1,0)
    base_logits = h1 @ w2.T+b2
    if not np.array_equal(base_logits.astype(np.float32).view(np.uint32),old_logits[2].view(np.uint32)):
        raise ValueError("analytic baseline versus old actual native words")
    deltas = np.stack([np.maximum(a1[:,row]+h0[:,14],0)-h1[:,row] for row in ROWS])
    if np.any(deltas < 0):
        raise ValueError("monotone independent hidden-row edit")
    full_hidden = h1.copy()
    for bit,row in enumerate(ROWS):
        full_hidden[:,row] += deltas[bit]
    bounds = [int(np.max(np.abs(states) @ np.abs(w0).T+np.abs(b0))),
              int(np.max(h0 @ np.abs(w1).T+np.abs(b1))),
              int(np.max(full_hidden @ np.abs(w2).T+np.abs(b2)))]
    if any(x >= 2**24 for x in bounds):
        raise ValueError("uniform integer F32 partial-sum proof")
    def logits_for(mask):
        COUNTS["algebraic_logit_evaluations"] += 1
        COUNTS["algebraic_logit_rows_including_recomputed_checks"] += len(states)
        value = base_logits.copy()
        for bit,row in enumerate(ROWS):
            if mask & (1<<bit):
                value += deltas[bit,:,None]*w2[:,row]
        return value
    non_goal = states[:,2] < 3
    if not np.array_equal(logits_for(63)[non_goal].astype(np.float32).view(np.uint32),
                          old_logits[3][non_goal].view(np.uint32)):
        raise ValueError("full six-word family member and old twelve-word non-goal identity")
    old_non_goal = states[:,2] < 2
    if np.any(h0[old_non_goal,14] != 0):
        raise ValueError("all-subset old-task non-goal retention")
    Network = model_class()
    native_masks, native_words = [], []
    for bit in range(3,6):
        mask = 1<<bit
        native_masks.append(mask)
        native_words.append(native_check(Network,best,mask,states,logits_for(mask)))
    graph = graphs[3]
    order = sorted(graph)
    metrics, acceptable, all_logits = [], [], []
    cert_path = OUT/"SUBSET_VALUE_CERTIFICATES.jsonl"
    with cert_path.open("xb") as certificates:
        for mask in range(64):
            budget()
            logits = logits_for(mask)
            all_logits.append(logits.astype(np.float32))
            COUNTS["subset_logit_rows"] += len(states)
            cases, accepted = [], True
            for decoder in DECODERS:
                selected = choose(graph,state_index,logits,decoder)
                for reserve in (0,4):
                    values, cycles = exact_values(graph,selected,3,reserve)
                    COUNTS["subset_value_solves"] += 1
                    certificate = certify(graph,selected,values,3,reserve,budget)
                    COUNTS["subset_certificates_checked"] += 1
                    old = original_values["/".join(map(str,("best",decoder,3,reserve)))]
                    differences = [values[s]-old[s] for s in order]
                    counts = {"positive":sum(d>0 for d in differences),"zero":sum(d==0 for d in differences),
                              "negative":sum(d<0 for d in differences)}
                    case_ok = values[INITIAL] == 1 and counts["negative"] == 0
                    accepted = accepted and case_ok
                    record = {"mask":mask,"decoder":decoder,"reserve":reserve,
                              "initial":[values[INITIAL].numerator,values[INITIAL].denominator],
                              "dominance":counts,"min_delta":[min(differences).numerator,min(differences).denominator],
                              "max_delta":[max(differences).numerator,max(differences).denominator],
                              "zero_cycle_components":cycles,"accepted":case_ok,"certificate":certificate}
                    cases.append(record)
                    certificates.write(raw_json({"mask":mask,"decoder":decoder,"reserve":reserve,
                         "states_order":"sorted three-job graph; included in SUBSET_LOGITS.npz states",
                         "values":[[values[s].numerator,values[s].denominator] for s in order]}))
            metric = {"mask":mask,"changed_words":mask.bit_count(),"rows":[row for bit,row in enumerate(ROWS) if mask&(1<<bit)],
                      "all_four_properties_and_pointwise_retention":accepted,"cases":cases}
            certificates.flush()
            os.fsync(certificates.fileno())
            metrics.append(metric)
            dump(OUT/("mask%02d.json"%mask),metric)
            progress("subset_%02d_complete"%mask)
            if accepted:
                acceptable.append(mask)
        certificates.flush()
        os.fsync(certificates.fileno())
    dump(OUT/"ALL_64_RESULTS.json",metrics)
    if not acceptable:
        raise ValueError("no passing member in the frozen family; all failures retained")
    selected_mask = min(acceptable,key=lambda mask:(mask.bit_count(),mask))
    if selected_mask not in native_masks and selected_mask not in INHERITED_MASKS:
        native_masks.append(selected_mask)
        native_words.append(native_check(Network,best,selected_mask,states,logits_for(selected_mask)))
    candidate = edited(best,selected_mask)
    baseline_bytes,candidate_bytes = parameter_bytes(best["layers"]),parameter_bytes(candidate["layers"])
    changed = sum(baseline_bytes[i:i+4] != candidate_bytes[i:i+4] for i in range(0,len(baseline_bytes),4))
    if changed != selected_mask.bit_count():
        raise ValueError("selected changed-word count")
    patch = []
    for bit,row in enumerate(ROWS):
        if selected_mask&(1<<bit):
            patch.append({"layer":1,"row":row,"column":14,"before_f32_hex":struct.pack("<f",-2).hex(),
                          "after_f32_hex":struct.pack("<f",-1).hex()})
            candidate["layers"][1]["W"][row][14] = -2
    inverse_bytes = parameter_bytes(candidate["layers"])
    if inverse_bytes != baseline_bytes:
        raise ValueError("full selected inverse")
    for name,body in (("baseline.f32",baseline_bytes),("selected.f32",candidate_bytes),("inverse.f32",inverse_bytes)):
        write(OUT/name,body)
    dump(OUT/"SELECTED_PATCH.json",patch)
    np.savez_compressed(OUT/"SUBSET_LOGITS.npz",states=states,masks=np.arange(64,dtype=np.int64),
                        logits=np.asarray(all_logits,dtype=np.float32),
                        native_masks=np.asarray(native_masks,dtype=np.int64),
                        native_logits=np.asarray(native_words,dtype=np.float32))
    # sorted three-job graph is exactly the sorted original state cache.
    if order != [tuple(row) for row in states]:
        raise ValueError("certificate/cache state order")
    runtime_after = verify_runtime()
    verify_sources(freeze)
    if (ROOT/"SOURCE_FREEZE.json").read_bytes() != freeze_raw:
        raise ValueError("source freeze changed at tail")
    budget()
    result = {"schema":"hepta.coolmc.six-row-subset.v1","status":"COMPLETE",
              "source_freeze_sha256":sha(freeze_raw),"new_segment_counters":COUNTS,
              "inherited_prefix":prefix,
              "cumulative_actual_native_calls_interval":[OLD_NATIVE_LOWER+COUNTS["native_attempts"],OLD_NATIVE_UPPER+COUNTS["native_attempts"]],
              "new_actual_native_output_masks":native_masks,
              "inherited_completed_masks_without_saved_native_arrays":list(INHERITED_MASKS),
              "original_study_remains_timed_out":True,
              "all64_reported":len(metrics)==64,"passing_masks":acceptable,
              "selected_mask":selected_mask,"minimum_changed_words_in_registered_family":changed,
              "selected_candidate_sha256":sha(candidate_bytes),"baseline_sha256":sha(baseline_bytes),
              "full_inverse_equal":True,"native_masks_with_completed_word_checks":sorted(set(native_masks)|set(INHERITED_MASKS)),
              "new_segment_native_word_mismatches":0,
              "all64_integer_F32_numeric_equivalence_proved":True,
              "unexecuted_masks_native_signed_zero_not_claimed":True,
              "uniform_all_subset_scaled_absolute_partial_sum_bounds":bounds,
              "old_two_job_values_unchanged":"all non-goal h14=0; goals absorbing; original exact certificates reused",
              "full6_vs12_scope":"all non-goal states only, j<3",
              "minimum_scope":"64 fixed subsets of six column-14 edits; no claim of globally minimal weight repair",
              "no_training_comparison_in_this_study":True,
              "new_gradient_steps":0,"new_optimizer_steps":0,"new_external_LLM_API_calls":0,
              "new_private_worlds":0,"new_final_worlds":0,"serving_pointer_changes":0,
              "runtime_before":runtime_before,"runtime_after":runtime_after,
              "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
              "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
              "cost_scope":"New segment includes imports, one source-graph reconstruction, original value loading, integer activations,64 algebraic logit tables,256 value solves+checks,missing native calls,and runtime pins. Original failed segment retained separately with actual-call interval and unknown CPU; no claim of total study CPU/speed advantage."}
    dump(OUT/"RESULT.json",result)
    print(json.dumps(result,sort_keys=True),flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        result = {"status":"FAILED_PREFIX_RETAINED","exception_type":type(exc).__name__,"message":str(exc)[:2000],
                  "counters":COUNTS,"automatic_retry":False,"CPU_seconds":time.process_time()-CPU0,
                  "wall_seconds":time.monotonic()-WALL0}
        if OWNED:
            dump(OUT/"FAILURE.json",result)
        print(json.dumps(result,sort_keys=True),flush=True)
        raise SystemExit(2)
