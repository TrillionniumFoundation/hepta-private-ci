"""Checker-only recovery using the same saved 19-head/two-old-graph observations.
No neural arithmetic, graph producer, optimizer, policy DP, or random operation.
"""
import sys
import time
ENTRY_WALL = time.monotonic()
import copy
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import struct
import traceback

WORLDS = (("IID_003", 334, 3), ("OOD_006", 239, 14))
OLD_COUNTS = (803,510,399,334,557,819,801,503,508,409,381,684,394,422,239,925)
NEGATIVES = (
 ("wrong_protocol","authority_and_complete_model_admission","request differs from independent frozen authorization"),
 ("missing_model","authority_and_complete_model_admission","exactly KEEP plus eighteen models required"),
 ("duplicate_id","authority_and_complete_model_admission","unique bounded ASCII model IDs required"),
 ("swapped_order","authority_and_complete_model_admission","frozen complete model manifest differs"),
 ("wrong_graph_sha","one_shared_hidden_and_keep_readout","complete SHA-256 binding mismatch"),
)

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON member")
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def regular(path):
    meta = path.lstat()
    need(path.is_file() and not path.is_symlink() and meta.st_nlink == 1,
         "regular non-hard-linked file required")
    raw = path.read_bytes()
    need(len(raw) == meta.st_size, "file extent changed")
    return raw

def rel(root, name):
    part = Path(name)
    need(bool(name) and not part.is_absolute() and all(x not in ("", ".", "..") for x in part.parts),
         "normal relative path")
    return root / part

def pinned(root, pin):
    raw = regular(rel(root, pin["path"]))
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete file pin mismatch")
    return raw

def frac(value):
    need(type(value) is dict and set(value) == {"numerator_hex","denominator_hex"}, "original exact Fraction schema")
    n, d = int(value["numerator_hex"],16), int(value["denominator_hex"],16)
    need(d > 0 and d & (d-1) == 0, "dyadic original denominator")
    return Fraction(n,d)

def scalar(value):
    need(type(value) is dict and set(value) == {"coefficient_hex","exponent"}, "native canonical scalar schema")
    c, e = int(value["coefficient_hex"],16), value["exponent"]
    need(type(e) is int and -7518 <= e <= 7179, "canonical exponent")
    need((c == 0 and e == 0 and value["coefficient_hex"] == "0") or
         (c != 0 and abs(c) & 1 and format(c,"x") == value["coefficient_hex"]), "canonical coefficient")
    return Fraction(c << e) if e >= 0 else Fraction(c,1 << -e)

def framed(domain, parts):
    raw = domain.encode("ascii")
    h = hashlib.sha256()
    h.update(struct.pack("<Q",len(raw))); h.update(raw); h.update(struct.pack("<Q",len(parts)))
    for part in parts:
        h.update(struct.pack("<Q",len(part))); h.update(part)
    return h.hexdigest()

def words(raw, width):
    need(len(raw) % (8*width) == 0, "complete binary64 word rows")
    rows = list(struct.iter_unpack("<"+"Q"*width,raw))
    need(all((x >> 52) & 2047 != 2047 for row in rows for x in row), "finite binary64 words")
    return rows

def f64(word):
    return struct.unpack("<d",struct.pack("<Q",word))[0]

def first_argmax(scores, mask):
    legal = [a for a in range(6) if mask & (1 << a)]
    need(bool(legal), "legal action")
    best = legal[0]
    for action in legal[1:]:
        if f64(scores[action]) > f64(scores[best]):
            best = action
    return best

def wire_metadata(raw, n):
    """Read original wire metadata only; never evaluate a policy."""
    need(raw[:8] == b"HNDAG001", "wire magic")
    count, initial, policies = struct.unpack_from("<IIB",raw,8)
    need(count == n and 0 <= initial < n and policies == 1 and raw[17:20] == b"\0"*3, "wire dimensions")
    at = 20 + 4*n
    need(at <= len(raw), "wire order extent")
    order = struct.unpack_from("<"+"I"*n,raw,20)
    need(sorted(order) == list(range(n)), "complete order permutation")
    masks, ticks, edge_counts = [], [], []
    for _ in range(n):
        need(at+52 <= len(raw), "node extent")
        tick, mask = struct.unpack_from("<BB",raw,at)
        need(raw[at+2:at+4] == b"\0"*2, "node reserved")
        at += 52
        row = []
        for _ in range(3):
            need(at+4 <= len(raw), "edge count extent")
            k = raw[at]
            need(k <= 3 and raw[at+1:at+4] == b"\0"*3, "edge metadata")
            at += 4
            need(at+20*k <= len(raw), "edge words extent")
            at += 20*k
            row.append(k)
        masks.append(mask); ticks.append(tick); edge_counts.append(row)
    need(at+n == len(raw), "complete one-policy wire")
    keep = list(raw[at:])
    need(all(a < 6 and mask & (1 << a) for a,mask in zip(keep,masks)), "KEEP policy legality")
    return initial, masks, ticks, edge_counts, keep

def typed_equal(a,b):
    if type(a) is not type(b):
        return False
    if type(a) is float:
        return math.isfinite(a) and math.isfinite(b) and struct.pack("<d",a) == struct.pack("<d",b)
    if type(a) is dict:
        return set(a) == set(b) and all(typed_equal(a[k],b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(typed_equal(x,y) for x,y in zip(a,b))
    return a == b

def q147(model):
    net = model["network"]
    need(len(net["w2"]) == len(net["b2"]) == 4 and all(len(x) == 48 for x in net["w2"]), "complete head")
    q = [x for row in range(3) for x in net["w2"][row] + [net["b2"][row]]]
    need(len(q) == 147 and all(type(x) is float and math.isfinite(x) for x in q), "finite original Q words")
    return [Fraction.from_float(x) for x in q]

def compare_models(input_root, model_specs):
    parsed = [parse(pinned(input_root,s["file"])) for s in model_specs]
    base = parsed[0]; q0 = q147(base); radius = sum(x*x for x in q0)/4
    rows = []
    for spec, model in zip(model_specs,parsed):
        q = q147(model)
        protected = copy.deepcopy(model)
        protected["network"]["w2"][:3] = copy.deepcopy(base["network"]["w2"][:3])
        protected["network"]["b2"][:3] = base["network"]["b2"][:3]
        need(typed_equal(protected,base), "independent non-Q typed protection")
        d2 = sum((x-y)**2 for x,y in zip(q,q0))
        need(d2 <= radius, "independent exact original-anchor ball")
        rows.append({"id":spec["id"],"model_sha256":spec["file"]["sha256"],
                     "distance_squared":{"numerator_hex":format(d2.numerator,"x"),"denominator_hex":format(d2.denominator,"x")},
                     "original_ball_pass":True,"nonQ_typed_equal":True})
    manifest = framed("hepta.weight.frozen-batch19.models.v1",[
        framed("hepta.weight.frozen-batch19.model.v1",
               [s["id"].encode(),s["file"]["sha256"].encode(),struct.pack("<Q",s["file"]["bytes"])]).encode()
        for s in model_specs])
    return rows, manifest

def packet_controls(codec):
    positive = [Fraction(0),Fraction(1),Fraction(-1),Fraction(1,1 << 1074)]
    raw = codec.encode_values(positive)
    need(codec.decode_values(raw,4) == positive, "fixed positive codec control")
    header = struct.pack("<8sII",b"HNDYAD01",1,0)
    bad = [
      ("negative_zero",header+struct.pack("<BiI",1,0,0),1),
      ("zero_nonzero_exponent",header+struct.pack("<BiI",0,1,0),1),
      ("even_coefficient",header+struct.pack("<BiI",0,0,1)+b"\2",1),
      ("leading_zero",header+struct.pack("<BiI",0,0,2)+b"\0\1",1),
      ("high_exponent",header+struct.pack("<BiI",0,7180,1)+b"\1",1),
      ("low_exponent",header+struct.pack("<BiI",0,-7519,1)+b"\1",1),
      ("oversize_coefficient",header+struct.pack("<BiI",0,0,1839)+b"\1"*1839,1),
      ("invalid_sign",header+struct.pack("<BiI",2,0,1)+b"\1",1),
      ("wrong_magic",b"X"+raw[1:],4),
      ("reserved_nonzero",struct.pack("<8sII",b"HNDYAD01",1,1)+struct.pack("<BiI",0,0,0),1),
      ("count_above_bound",struct.pack("<8sII",b"HNDYAD01",19*1317+1,0),None),
      ("count_truncated",struct.pack("<8sII",b"HNDYAD01",2,0)+struct.pack("<BiI",0,0,0),2),
      ("truncated_header",raw[:15],4),
      ("truncated_scalar",header+struct.pack("<BiI",0,0,1),1),
      ("trailing_byte",raw+b"\0",4),
      ("wrong_external_count",raw,3),
    ]
    results = []
    for name, value, count in bad:
        caught = None
        try:
            codec.decode_values(value,count)
        except ValueError as error:
            caught = str(error)
        need(caught is not None, "malformed codec packet accepted: "+name)
        results.append({"name":name,"rejected":True,"reason":caught})
    return {"positive_roundtrip":True,"negative_controls":results}

def trace_values(codec, values, ids):
    parts = []
    for i, ((c,e),state_id) in enumerate(zip(codec.canonical_trace_parts(values),ids)):
        parts.append(framed("hepta.weight.exact-policy-value-state.v1",
          [struct.pack("<Q",i),state_id.encode("ascii"),c.encode("ascii"),struct.pack("<q",e)]).encode("ascii"))
    return framed("hepta.weight.exact-policy-values.v1",parts)

def artifact_map(world_root, report):
    declared = report["artifacts"]
    need(len(declared) == 60 and len({x["name"] for x in declared}) == 60, "complete artifact list")
    result = {}
    for pin in declared:
        raw = regular(rel(world_root,pin["name"]))
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "returned artifact persistence binding")
        result[pin["name"]] = raw
    expected = {"shared/H49.f64le","shared/TERMINAL_ACTIONS.u8","shared/B_LOGIT_STOP_SCORE4_SCORE5.f64le"}
    expected |= {f"models/{i:02}/{name}" for i in range(19) for name in ("Q3.f64le","ACTIONS.u8","VALUES.hndyad01")}
    need(set(result) == expected, "all and only fixed binary artifacts")
    return result

def prior_reference_actions(stored, binary_raw, expected_q, old_scores, masks, n,
                            world, model_spec, files, result):
    """Audit an explicitly pinned historical serialization defect, never infer
    expected policy from the new native output. All old Q/JSON policies are
    checked against the original mask and original fixed terminal score words.
    """
    actions = stored["actions"]
    binary = [x[0] for x in struct.iter_unpack("<q", binary_raw)]
    qrows = words(expected_q, 3)
    need(type(actions) is list and len(actions) == len(binary) == len(qrows) == len(masks) == len(old_scores) == n,
         "complete old reference extents")
    need(all(type(a) is int and 0 <= a < 6 for a in actions), "original JSON actions are exact integer indices")
    need(stored["Q_words"]["sha256"] == files["Q3_WORDS.f64le"]["sha256"] and
         stored["Q_words"]["bytes"] == files["Q3_WORDS.f64le"]["bytes"], "original JSON Q-file identity")
    expected = [first_argmax([s[0], *q, s[4], s[5]], mask)
                for q, s, mask in zip(qrows, old_scores, masks)]
    need(actions == expected, "old JSON policy versus original old-Q legal first-index argmax")
    model_id = model_spec["id"]
    key = (world, model_id)
    whitelist = {(v["world"],v["model_id"]):v for v in result["legacy_projection_whitelist"]}
    mismatches = sum(a != b for a, b in zip(actions, binary))
    if key in whitelist:
        spec = whitelist[key]
        need(spec["model_sha256"] == model_spec["file"]["sha256"] and
             spec["original_files"] == files, "only exact frozen legacy reference artifacts may use the erratum")
        variant = model_id.rsplit("___", 1)[1]
        need(variant in ("COMMON_ONLY", "CONTRAST_ONLY") and stored["id"] == model_id and
             stored["variant"] == variant, "original projection identity")
        writer_words = []
        for action, mask in zip(actions, masks):
            legal = [a for a in (1, 2, 3) if mask & (1 << a)]
            writer_words.append(legal[-1] if legal else action)
        need(binary == writer_words, "retained corrupted binary must exactly match original loop-variable shadow rule")
        need(mismatches == spec["binary_vs_JSON_different_words"], "complete prediagnosed contamination count")
        result["legacy_projection_groups_checked"] += 1
        result["retained_corrupted_binary_action_words"] += mismatches
    else:
        need(model_id.endswith("___FULL") and binary == actions, "non-whitelisted references must have ordinary binary/JSON parity")
        result["ordinary_full_reference_groups_checked"] += 1
    result["old_Q_only_argmax_rows_checked"] += n
    result["reference_serialization_diagnostics"].append({
        "world":world,"model_id":model_id,"states":n,
        "legacy_defect_explicitly_verified":key in whitelist,
        "retained_original_binary":files["ACTIONS.i64le"],
        "original_JSON":files["VALUES_PRIVATE.json.gz"],
        "binary_vs_JSON_different_words":mismatches,
        "original_JSON_vs_old_Q_mask_argmax_equal":True,
        "new_native_output_used_as_reference":False,
    })
    return actions

def check_normal(protocol, inputs, input_root, driver_root, world_spec, world_index, codec, keep_record, result):
    name,n,old_index = WORLDS[world_index]
    need(world_spec["world"] == name and world_spec["states"] == n, "fixed qualification order")
    world_root = driver_root/"normal"/name
    report_raw = regular(world_root/"BATCH_REPORT.json"); report = parse(report_raw)
    need(len(report_raw) <= 1024*1024, "metadata size admission")
    need(report["complete"] is True and report["errors"] == [], "native complete observation")
    need(report["status"] == "COMPLETE_ALL19_OBSERVATIONS", "native complete status")
    need(report["numeric_profile_before"] == protocol["expected_numeric_profile"] == report["numeric_profile_after"], "fixed numerical profile binding")
    auth = dict(protocol["batch_authority"],protocol_sha256=result["protocol_sha256"])
    need(report["independent_authority_pins"] == auth, "independent authority identity")
    need(report["declared_request_pins_not_self_authorization"] == {k:auth[k] for k in ("protocol_sha256","estimand_sha256","model_manifest_sha256")}, "request pins")
    gate_raw = pinned(input_root,world_spec["gate"]); gate = parse(gate_raw)
    wire = bytes.fromhex(gate["graph_wire_hex"])
    need(sha(wire) == gate["graph_sha256"], "graph wire SHA")
    initial,masks,ticks,edges,wire_keep = wire_metadata(wire,n)
    ids = gate["state_ids"]
    need(len(ids) == n and len(set(ids)) == n and all(len(x) == 64 for x in ids), "ordered state IDs")
    need(framed("hepta.weight.state-sequence.v1",[x.encode() for x in ids]) == gate["state_order_sha256"], "state order identity")
    features = bytes.fromhex(gate["feature_f64_le_hex"])
    need(len(features) == n*85*8 and sha(features) == gate["feature_sha256"], "complete feature bytes")
    for field in ("graph_sha256","feature_sha256","state_order_sha256","feature_binding_sha256"):
        need(report["bindings"][field] == gate[field], "native evidence binding")
    need(report["bindings"]["original_checkpoint_sha256"] == inputs["models"][0]["file"]["sha256"], "native original model")
    need(report["bindings"]["all_non_q147_words_identical"] is True and report["bindings"]["all_original_anchor_radius_checks_passed"] is True, "native protected/budget gates")
    artifacts = artifact_map(world_root,report)
    old = world_spec["original_members"]
    need(artifacts["shared/H49.f64le"] == pinned(input_root,old["ORIGINAL_H.f64le"]), "all native H49 words differ from old reference")
    old_logits = words(pinned(input_root,old["ORIGINAL_KEEP_logits.f64le"]),4)
    old_scores = words(pinned(input_root,old["ORIGINAL_KEEP_scores.f64le"]),6)
    old_actions_raw = pinned(input_root,old["ORIGINAL_KEEP_actions.i64le"])
    old_keep_actions = [x[0] for x in struct.iter_unpack("<q",old_actions_raw)]
    need(len(old_logits) == len(old_scores) == len(old_keep_actions) == n, "original complete word extents")
    need(old_keep_actions == wire_keep, "wire uses original KEEP policy")
    expected_b = b"".join(struct.pack("<4Q",row[3],s[0],s[4],s[5]) for row,s in zip(old_logits,old_scores))
    need(artifacts["shared/B_LOGIT_STOP_SCORE4_SCORE5.f64le"] == expected_b, "all fixed B/terminal words differ")
    terminal = [first_argmax([s[0],0,0,0,s[4],s[5]],mask & 49) for s,mask in zip(old_scores,masks)]
    need(artifacts["shared/TERMINAL_ACTIONS.u8"] == bytes(terminal), "terminal first-tie actions")
    offset = sum(OLD_COUNTS[:old_index])
    need(keep_record["world_state_counts"] == list(OLD_COUNTS), "complete original KEEP world order")
    keep_values = [frac(x) for x in keep_record["keep_values"][offset:offset+n]]
    need(len(keep_values) == n, "KEEP exact vector extent")
    keep_gc_ref = next(x for x in world_spec["references"] if x["model_id"] == "FULL_RAW__DIRECT_KKT___FULL")
    gcr = parse(pinned(input_root,keep_gc_ref["files"]["WORLD_RESULT.json"]))
    keep_gross = frac(gcr["root_gross"])-frac(gcr["root_gross_change"])
    keep_fees = frac(gcr["root_fees"])-frac(gcr["root_fee_change"])
    need(keep_gross-keep_fees == keep_values[initial] == frac(gcr["KEEP_root_value"]), "pre-existing KEEP root G/C identity")
    refs = {x["model_id"]:x for x in world_spec["references"]}
    need(len(refs) == 18, "all eighteen model references")
    need(len(report["models"]) == len(report["budgets"]) == 19, "complete nineteen native results and budgets")
    verified = []
    selected_edges = 0
    for i,(model_spec, native) in enumerate(zip(inputs["models"],report["models"])):
        model_id = model_spec["id"]
        need(native["index"] == i and native["id"] == model_id and native["checkpoint_sha256"] == model_spec["file"]["sha256"] and native["checkpoint_bytes"] == model_spec["file"]["bytes"], "full original model identity")
        qraw = artifacts[f"models/{i:02}/Q3.f64le"]
        acts = list(artifacts[f"models/{i:02}/ACTIONS.u8"])
        packet = artifacts[f"models/{i:02}/VALUES.hndyad01"]
        if i == 0:
            expected_q = b"".join(struct.pack("<3Q",*row[:3]) for row in old_logits)
            expected_actions = old_keep_actions
            values = keep_values
            gross,fees = keep_gross,keep_fees
        else:
            ref = refs[model_id]; files = ref["files"]
            expected_q = pinned(input_root,files["Q3_WORDS.f64le"])
            original_action_binary = pinned(input_root,files["ACTIONS.i64le"])
            stored = parse(gzip.decompress(pinned(input_root,files["VALUES_PRIVATE.json.gz"])))
            previous = parse(pinned(input_root,files["WORLD_RESULT.json"]))
            need(stored["world"] == name and stored["model"]["sha256"] == model_spec["file"]["sha256"], "prior exact result model/world identity")
            expected_actions = prior_reference_actions(stored, original_action_binary, expected_q,
                                                       old_scores, masks, n, name, model_spec, files, result)
            values = [frac(x) for x in stored["values"]]
            gross = frac(stored["gross"][initial]);fees = frac(stored["fees"][initial])
            need(all(frac(g)-frac(c) == v for g,c,v in zip(stored["gross"],stored["fees"],values)), "prior all-state G-C identity")
            need(len(stored["gross"]) == len(stored["fees"]) == len(values) == n, "prior exact vector lengths")
            need(values[initial] == frac(previous["root_value"]) and gross == frac(previous["root_gross"]) and fees == frac(previous["root_fees"]), "prior root scalar identity")
            need(values[initial]-keep_values[initial] == frac(previous["root_gain"]), "prior root gain identity")
        need(qraw == expected_q and acts == expected_actions, "complete Q/action word parity")
        need(len(acts) == len(values) == n, "complete state extent")
        decoded = codec.decode_values(packet,n)
        need(decoded == values and codec.encode_values(values) == packet, "lossless exact vector parity and canonical byte roundtrip")
        qrows = words(qraw,3)
        need(len(qrows) == n, "complete native Q rows")
        trace_parts = []
        for q,oldq,score,mask,action in zip(qrows,old_logits,old_scores,masks,acts):
            scores = [score[0],*q,score[4],score[5]]
            need(first_argmax(scores,mask) == action, "all legal first-index ties")
            trace_parts.append(struct.pack("<10Q",*q,oldq[3],*scores))
        logit_trace = framed("hepta.weight.frozen-hidden.logits4-scores6.f64-le.v1", [b"".join(trace_parts)])
        need(native["source49_logits4_scores6_trace_sha256"] == logit_trace, "complete stored score trace")
        need(native["exact_policy_values_trace_sha256"] == trace_values(codec,values,ids), "complete exact state-value trace")
        need(scalar(native["root_value"]) == values[initial] == gross-fees and scalar(native["root_gross"]) == gross and scalar(native["root_fees"]) == fees, "native exact root G/C/V")
        signs = {"negative":sum(x<y for x,y in zip(values,keep_values)),
                 "equal":sum(x==y for x,y in zip(values,keep_values)),
                 "positive":sum(x>y for x,y in zip(values,keep_values))}
        need(native["all_state_comparison_vs_KEEP"] == signs, "all-state comparison")
        need(scalar(native["root_gain_vs_KEEP"]) == values[initial]-keep_values[initial], "exact root difference")
        flips = sum(a!=b for a,b in zip(acts,old_keep_actions))
        need(native["action_changes_vs_KEEP"] == flips, "complete action flips")
        need(native["gross_minus_fees_equals_root_value_exact"] is True and native["terminal_outputs_and_terminal_policy_byte_equal"] is True and native["model_selected_or_replaced_by_reference_gate"] is False, "observation scope")
        for a,counts in zip(acts,edges):
            if 1 <= a <= 3:selected_edges += counts[a-1]
        verified.append({"id":model_id,"Q_original_JSON_policy_all_exact_values_parity":True,
                         "root_G_C_exact_parity":True,"all_state_signs":signs,"action_changes":flips})
        result["complete_models_checked"] += 1
        result["exact_values_compared"] += n
        result["q_words_compared"] += 3*n
    w = report["work_confirmed_completed"]
    expected = {
      "checkpoint_admissions_started":19,"checkpoint_admissions_completed":19,"exact_budget_checks_completed":19,
      "numeric_profile_observations_started":2,"numeric_profile_observations_completed":2,
      "shared_prepare_calls_started":1,"shared_prepare_calls_completed":1,
      "hidden_rows_confirmed_complete":n,"hidden_neuron_calls_confirmed_complete":48*n,
      "hidden_affine_products_confirmed_complete":48*85*n,"hidden_affine_additions_confirmed_complete":48*86*n,
      "head_readout_calls_confirmed_complete":19,"head_readout_rows_confirmed_complete":19*n,
      "q49_rows_confirmed_complete":57*n,"b49_rows_confirmed_complete":19*n,
      "dot49_products_confirmed_complete":19*4*49*n,"dot49_additions_confirmed_complete":19*4*49*n,
      "additional_head_readout_calls_started":18,"policy_dp_calls_started":19,"policy_dp_calls_completed":19,
      "policy_dp_states_completed":19*n,"policy_dp_selected_edges_completed":selected_edges,
      "root_path_weight_passes_started":19,"root_path_weight_passes_completed":19,
      "root_path_weight_states_inspected":19*n,"complete_value_arrays_encoded":19,"complete_models_retained":19,
    }
    for key,value in expected.items():
        need(w[key] == value, "exact source count "+key)
    return {"world":name,"states":n,"initial":initial,"models":verified,"all_normal_work_counts_verified":expected,
            "root_occupancy_counts_not_independently_recomputed":True}

def check_negatives(driver_root, expected_profile):
    results = []
    for index,(name,phase,message) in enumerate(NEGATIVES):
        folder = driver_root/"negative"/name
        report = parse(regular(folder/"BATCH_REPORT.json"))
        need(report["complete"] is False and report["failed_phase"] == phase and report["errors"] == [message], "specified negative rejection")
        need(report["models"] == [] and report["artifacts"] == [], "negative has no native model output")
        w = report["work_confirmed_completed"]
        for key in ("hidden_rows_confirmed_complete","head_readout_calls_confirmed_complete","q49_rows_confirmed_complete","b49_rows_confirmed_complete","policy_dp_calls_started","policy_dp_calls_completed","root_path_weight_passes_started","complete_models_retained"):
            need(w[key] == 0, "negative counters")
        if index < 4:
            need(w["checkpoint_admissions_started"] == w["shared_prepare_calls_started"] == w["numeric_profile_observations_started"] == 0, "metadata early rejection")
            need(report["unreturned_subcall"] is None, "early call scope")
        else:
            need(w["checkpoint_admissions_completed"] == w["exact_budget_checks_completed"] == 19, "graph metadata preamble")
            need(w["shared_prepare_calls_started"] == 1 and w["shared_prepare_calls_completed"] == 0, "graph mismatch source location")
            need(report["unreturned_subcall_work_is_unknown_not_zero"] is True, "partial prepare scope retained")
            need(report["numeric_profile_before"] == expected_profile == report["numeric_profile_after"], "negative numeric profile")
        results.append({"name":name,"specified_rejection_pass":True,"no_new_forward_source_stage":"pre-H graph SHA bind" if index == 4 else "before numeric profile/model admission"})
    return results

def put(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    need(path.read_bytes() == raw, "checker receipt readback")
    return {"bytes":len(raw),"sha256":sha(raw)}

def main():
    need(len(sys.argv) == 9, "check ORIGINAL_PROTOCOL SHA INPUTS SAVED_DRIVER_OUT SAVED_ELF OUTPUT_NEW RECOVERY_PROTOCOL SHA")
    rp=Path(sys.argv[7]); rr=regular(rp); need(sha(rr) == sys.argv[8], "frozen checker-only recovery protocol")
    recovery=parse(rr)
    need(recovery["status"] == "FROZEN_AFTER_PARENT_REVIEW" and recovery["checker_only_execution_authorized"] is True,
         "explicit checker-only authorization")
    need(recovery["new_build_NN_Q_DP_optimizer_seed_calls"] == 0, "read-only checker recovery scope")
    pp=Path(sys.argv[1]); pr=regular(pp);need(sha(pr) == sys.argv[2],"frozen protocol hash")
    protocol=parse(pr);need(protocol["status"] == "FROZEN_AFTER_PARENT_REVIEW","frozen status")
    need(recovery["original_protocol"]["bytes"] == len(pr) and recovery["original_protocol"]["sha256"] == sha(pr),
         "unchanged original driver authority")
    ip=Path(sys.argv[3]); ir=regular(ip)
    need(len(ir) == protocol["prepared_inputs_manifest"]["bytes"] and sha(ir) == protocol["prepared_inputs_manifest"]["sha256"],"input manifest binding")
    inputs=parse(ir);input_root=ip.parent
    out=Path(sys.argv[6]);out.mkdir()
    result={"schema":1,"status":"FAILED_RETAINED","complete":False,"protocol_sha256":sha(pr),
            "inputs_sha256":sha(ir),"complete_models_checked":0,"exact_values_compared":0,
            "q_words_compared":0,"new_neural_arithmetic_DP_optimizer_seed_calls":0,
            "CPU_is_checker_only_whole_owner_cost_required":True,
            "recovery_protocol_sha256":sha(rr),
            "original_failed_owner_is_not_reclassified":True,
            "legacy_projection_whitelist":recovery["projection_action_errata"],
            "legacy_projection_groups_checked":0,"ordinary_full_reference_groups_checked":0,
            "retained_corrupted_binary_action_words":0,"old_Q_only_argmax_rows_checked":0,
            "reference_serialization_diagnostics":[]}
    failure=None
    try:
        self_raw=regular(Path(__file__).resolve())
        need(sha(self_raw) == recovery["checker_source"]["sha256"] and len(self_raw) == recovery["checker_source"]["bytes"],
             "exact newly authorized checker source")
        old_checker=pinned(pp.parent,recovery["old_checker_source"])
        need(sha(old_checker) == protocol["checker_source_sha256"], "original failed checker identity retained")
        writer=pinned(rp.parent,recovery["original_projection_writer"])
        writer_protocol=parse(pinned(rp.parent,recovery["original_projection_writer_protocol"]))
        need(writer_protocol["sources"]["program"]["sha256"] == sha(writer) and
             writer_protocol["sources"]["program"]["bytes"] == len(writer), "original defective producer provenance")
        need(len(result["legacy_projection_whitelist"]) == 24 and
             len({(v["world"],v["model_id"]) for v in result["legacy_projection_whitelist"]}) == 24,
             "exact twenty-four predeclared legacy artifacts")
        codec_path=rel(pp.parent,protocol["codec_source"]["path"])
        codec_raw=regular(codec_path)
        need(len(codec_raw) == protocol["codec_source"]["bytes"] and sha(codec_raw) == protocol["codec_source"]["sha256"],"original codec source pin")
        spec=importlib.util.spec_from_file_location("frozen_dyadic_codec",codec_path)
        codec=importlib.util.module_from_spec(spec);spec.loader.exec_module(codec)
        result["codec_controls"]=packet_controls(codec)
        result["model_gates"],manifest=compare_models(input_root,inputs["models"])
        need(manifest == protocol["batch_authority"]["model_manifest_sha256"] == inputs["model_manifest_sha256"],"frozen original manifest")
        driver_root=Path(sys.argv[4]);driver=parse(regular(driver_root/"DRIVER_RESULT.json"))
        need(driver["complete"] is True and driver["status"] == "COMPLETE_TWO_OLD_WORLDS_ALL19_AND_FIVE_METADATA_NEGATIVES","no partial driver promotion")
        need(driver["protocol"]["sha256"] == sha(pr) and driver["inputs"]["sha256"] == sha(ir),"driver file binding")
        elf=regular(Path(sys.argv[5]))
        need(driver["driver_elf"] == {"bytes":len(elf),"sha256":sha(elf)},"actual executed ELF binding")
        need(len(driver["normal_worlds"]) == 2 and len(driver["negative_controls"]) == 5,"complete driver schedule")
        keep_record=parse(pinned(input_root,inputs["KEEP_exact_values"]))
        result["worlds"]=[]
        for index,world in enumerate(inputs["worlds"]):
            result["worlds"].append(check_normal(protocol,inputs,input_root,driver_root,world,index,codec,keep_record,result))
        result["negative_controls"]=check_negatives(driver_root,protocol["expected_numeric_profile"])
        need(result["complete_models_checked"] == 38 and result["exact_values_compared"] == 10887 and result["q_words_compared"] == 32661,"complete fixed comparison counts")
        need(result["legacy_projection_groups_checked"] == 24 and result["ordinary_full_reference_groups_checked"] == 12 and
             result["retained_corrupted_binary_action_words"] == 2976 and result["old_Q_only_argmax_rows_checked"] == 10314,
             "complete old-reference erratum and argmax audit counts")
        need(regular(pp) == pr and regular(ip) == ir and regular(rp) == rr,"frozen identities unchanged")
        result["status"]="PASS_ALL38_ORIGINAL_Q_JSON_POLICY_EXACT_VALUES_AND_CONTROLS"
        result["complete"]=True
    except BaseException:
        failure=traceback.format_exc();result["failure"]=failure
    r=resource.getrusage(resource.RUSAGE_SELF)
    result["self_CPU_before_receipt_seconds"]=r.ru_utime+r.ru_stime
    result["wall_before_receipt_seconds"]=time.monotonic()-ENTRY_WALL
    receipt=put(out/"CHECK_RESULT.json",result)
    r=resource.getrusage(resource.RUSAGE_SELF)
    cost={"status":result["status"],"result":receipt,"self_CPU_seconds":r.ru_utime+r.ru_stime,
          "wall_seconds":time.monotonic()-ENTRY_WALL,"scope":"complete process CPU through this snapshot including imports, checks and result readback; final small cost serialization/exit excluded; waited owner measurement authoritative"}
    put(out/"CHECK_COMPLETE_COST.json",cost)
    print(json.dumps({"status":result["status"],"complete":result["complete"],"result":receipt}))
    return 0 if failure is None else 1

if __name__ == "__main__":
    sys.exit(main())

