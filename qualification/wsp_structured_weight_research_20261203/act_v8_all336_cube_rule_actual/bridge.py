"""Fixed reuse of all336 retained ACT boxes for the frozen v8 ideal rule.

No NN, new cube, W1 dot, parameter proposal, rounding-kernel replay or fit.
All original expression/activation/finite-output assumptions remain conditional.
"""
import time
ENTRY_WALL = time.monotonic()
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import traceback
import zipfile

DV = 1 << 298
DH = ((1 << 24) - 1546) << 173
NATIVE_DH = ((1 << 24) - 1546) << 126
PROFILES = ((1, 0), (1, 1), (2, 0), (2, 1))
CENTERS = ("original", "current")
HEAD_SCHEMA = {
    "temperature": ("F32", [3]), "act_head.0.bias": ("F16", [256]),
    "act_head.0.weight": ("F16", [256, 772]), "act_head.2.bias": ("F16", [2]),
    "act_head.2.weight": ("F16", [2, 256]),
}
ADAPTER_SCHEMA = {
    "model.act_head.2.A": ("F32", [1, 64]), "model.act_head.2.B": ("F32", [2, 1]),
    "model.scorer.1.A": ("F32", [2, 768]), "model.scorer.1.B": ("F32", [4, 2]),
    "model.scorer.3.A": ("F32", [1, 768]), "model.scorer.3.B": ("F32", [1, 1]),
}
EXPECTED_WORK = {
    "unique_head_readout_words": 514, "unique_adapter_factor_words": 66,
    "exact_reference_C_products": 128, "reference_C_square_products": 128,
    "bound_parameter_rounding_trace_words": 256,
    "hidden_endpoint_words_lifted_without_rounding": 86016,
    "linear_box_endpoint_products": 172032,
    "absolute_base_products": 86016, "hidden_norm_square_products": 10752,
    "old_lower_and_remaining_equalities": 672,
    "readout_error_equalities": 672, "matrix_loss_equalities": 336,
    "complete_row_center_cases": 336, "fixed_ideal_rule_predicates": 1008,
    "new_W1_products": 0, "new_NN_calls": 0, "new_GELU_calls": 0,
    "new_softmax_or_exp_calls": 0, "new_gradient_calls": 0,
    "new_parameter_edits": 0, "new_cube_constructions": 0,
    "new_parameter_RNE32_calls": 0, "new_graph_DP": 0, "fresh_rows": 0,
}
WORK = {k: 0 for k in EXPECTED_WORK}

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def unique(pairs):
    d = {}
    for k, v in pairs:
        need(k not in d, "duplicate JSON key")
        d[k] = v
    return d

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}

def integer(text):
    need(type(text) is str and 1 <= len(text) <= 2049, "bounded hex integer")
    n = int(text, 16)
    need(format(n, "x") == text, "canonical source hex integer")
    return n

def trace(v):
    need(type(v) is list and len(v) == 2, "integer trace pair")
    n, e = integer(v[0]), v[1]
    need(type(e) is int and 0 <= e < 8192, "integer trace exponent")
    need((n == 0 and e == 0) or n % 2 != 0, "normalized trace")
    return n << e

def native_ratio(v):
    need(set(v) == {"coefficient_hex", "denominator_hex", "exponent"}, "native rational schema")
    n, d, e = integer(v["coefficient_hex"]), integer(v["denominator_hex"]), v["exponent"]
    need(d > 0 and d % 2 == 1 and (n == 0 or n % 2 != 0), "normalized native fraction")
    need(type(e) is int and -8192 <= e <= 8192, "rational exponent")
    return F(n << e, d) if e >= 0 else F(n, d << -e)

def reference_ratio(v):
    need(set(v) == {"numerator_hex", "denominator_hex"}, "reference rational schema")
    d = integer(v["denominator_hex"])
    need(d > 0, "positive reference denominator")
    return F(integer(v["numerator_hex"]), d)

def packed(v):
    v = F(v)
    return {"numerator_hex": format(v.numerator, "x"),
            "denominator_hex": format(v.denominator, "x"), "display": float(v)}

def word_units(word, width):
    need(width in (16, 32) and type(word) is int and 0 <= word < (1 << width), "typed finite-width word")
    m, e = (10, 5) if width == 16 else (23, 8)
    exponent, fraction = (word >> m) & ((1 << e)-1), word & ((1 << m)-1)
    need(exponent != (1 << e)-1, "finite stored parameter")
    n = fraction if exponent == 0 else ((1 << m) | fraction) << (exponent-1)
    return -n if word >> (width-1) else n

def widen16(word):
    exponent, mantissa, sign = (word >> 10) & 31, word & 1023, (word >> 15) << 31
    need(exponent != 31, "finite exact widening")
    if exponent:
        return sign | ((exponent+112) << 23) | (mantissa << 13)
    if not mantissa:
        return sign
    k = mantissa.bit_length()-1
    return sign | ((k+103) << 23) | ((mantissa << (23-k))-(1 << 23))

def tensor_blocks(raw, schema):
    need(8 < len(raw) < 2*1024**2, "bounded tensor artifact")
    n = int.from_bytes(raw[:8], "little")
    need(1 <= n <= 65536 and 8+n < len(raw), "tensor header length")
    h = parse(raw[8:8+n])
    need(set(h) == set(schema), "exact tensor inventory")
    blocks, spans = {}, []
    for name, (dtype, shape) in schema.items():
        v = h[name]
        need(set(v) == {"dtype", "shape", "data_offsets"} and
             v["dtype"] == dtype and v["shape"] == shape and
             all(type(k) is int for k in v["shape"]), "tensor type/shape")
        lo, hi = v["data_offsets"]
        width = 2 if dtype == "F16" else 4
        need(type(lo) is int and type(hi) is int and
             0 <= lo < hi <= len(raw)-8-n and hi-lo == math.prod(shape)*width, "tensor range")
        blocks[name] = raw[8+n+lo:8+n+hi]
        spans.append((lo, hi))
    spans.sort()
    need(spans[0][0] == 0 and spans[-1][1] == len(raw)-8-n and
         all(a[1] == b[0] for a, b in zip(spans, spans[1:])), "complete contiguous tensor payload")
    return blocks

def guard():
    need(time.process_time() <= 2.5 and time.monotonic()-ENTRY_WALL <= 14,
         "fixed calculation guard; no adaptive extension")

def bind(raw, protocol):
    candidate = parse(raw["CANDIDATE"])
    need(sha(canonical({k: v for k, v in candidate.items() if k != "candidate_id"})) ==
         candidate["candidate_id"] == protocol["candidate_id"], "complete candidate identity")
    need(candidate["adapter_sha256"] == sha(raw["ADAPTER"]) == protocol["adapter_sha256"],
         "actual current adapter identity")
    need(candidate["objective"]["schema"] == "heptatrader.laya-resident-objective.v8" and
         candidate["action_output_profile"] == "FROZEN_TRAIN_ONLY_ACTION_TEMPERATURE_V2" and
         candidate["action_input_profile"] == candidate["price_input_profile"] ==
         "LEGACY_RAW_CAUSAL_QUOTES_V1", "actual current RAW v8 routing")
    profile = candidate["action_training_profile"]
    need(sha(canonical({k: v for k, v in profile.items() if k != "profile_id"})) ==
         profile["profile_id"] == protocol["action_profile_id"], "frozen temperature profile identity")
    need(profile["action_optimizer_admitted"] is True and
         profile["action_head_trade_permission"] is False and profile["model_promotion"] is False,
         "admitted research profile, no trading/promotion")
    temperature = F(profile["action_temperature_training_only"])
    need(temperature == F(0x2a03a9, 0x400) and 1 <= temperature <= 1000000, "unchanged exact T")
    need(F(8, 3)+F(5, 96) == F(87, 32) < F(11, 4) and F(11, 4)**3 < 25,
         "rational proof log(5)>3/2")
    native = parse(raw["NATIVE_STDOUT"])
    ref = parse(raw["REFERENCE_RESULT"])
    np = parse(raw["NATIVE_PROTOCOL"])
    rp = parse(raw["REFERENCE_PROTOCOL"])
    q = parse(raw["NATIVE_QUALIFICATION"])
    need(q["status"] == "COMPLETE_QUALIFIED_NATIVE_CUBE_PARITY_AND_REFUSALS" and
         q["all_fixed_completion_gates_passed"] is True and q["all_launched_children_reaped"] is True and
         q["final_aggregate_budget_gate_passed"] is True and q["cost_partial"] is False and
         q["protocol_sha256"] == sha(raw["NATIVE_PROTOCOL"]), "prior complete native qualification")
    call = q["calls"][0]
    need(call["name"] == "actual_42" and call["exit_code"] == 0 and call["child_reaped"] is True and
         call["stdout"] == {"bytes": len(raw["NATIVE_STDOUT"]), "sha256": sha(raw["NATIVE_STDOUT"])} and
         call["request"] == np["input_pins"]["ACTUAL_REQUEST.private.json"], "complete original native output/request")
    need(native["schema"] == "hepta.laya.act.confidence-cube-stored-f32-report.v1" and
         native["request_sha256"] == call["request"]["sha256"] and
         native["complete_model_request_sha256"] == np["original_model_request_sha256"], "typed old native request")
    unsigned = dict(native)
    payload = unsigned.pop("complete_result_payload_sha256")
    need(sha(canonical(unsigned)) == payload == q["exact_parity"]["payload_sha256"] and
         q["exact_parity"]["status"] == "PASS_COMPLETE_EXACT_PARITY", "complete native payload and prior parity")
    need(ref["status"] == "COMPLETE" and ref["protocol_sha256"] == sha(raw["REFERENCE_PROTOCOL"]) ==
         np["reference_protocol_sha256"] and
         ref["source_sha256"] == sha(raw["REFERENCE_SOURCE"]) == np["reference_source_sha256"] and
         sha(raw["REFERENCE_RESULT"]) == np["reference_result_sha256"], "original reference bytes/source/protocol")
    need(native["named_source_binding_sha256"] == sha(raw["NATIVE_SOURCE_BINDING"]) ==
         np["named_source_binding_sha256"] and
         native["math_profile_sha256"] == sha(raw["CUBE_PROOF"]) == np["math_profile_sha256"] and
         sha(raw["NATIVE_VERIFIER"]) == np["verification_source"]["sha256"], "original qualified proof/source/verifier")
    for name, expected in (("head", "HEAD"), ("adapter", "ADAPTER"), ("input", "INPUT772")):
        need(ref["input_identities"][name] ==
             {"bytes": len(raw[expected]), "sha256": sha(raw[expected])}, "same captured model/input "+name)
    need(native["input_identities"]["head_sha256"] == sha(raw["HEAD"]) and
         native["input_identities"]["adapter_sha256"] == sha(raw["ADAPTER"]) and
         native["input_identities"]["ordered_feature_sha256"] ==
         [v["sha256"] for v in ref["original_feature_identities"]] and
         len(ref["original_feature_identities"]) == 42, "all original42 identities and ordering")
    need(ref["algorithm"] == rp["algorithm"] and ref["algorithm"]["rank"] == 1 and
         ref["algorithm"]["support"] == list(range(64)) and
         ref["algorithm"]["matrix_radius_fraction"] == "1/200" and
         ref["algorithm"]["marker_word"] == "3ce0e0e1", "unchanged exact editing family")
    need(len(raw["INPUT772"]) == 42*772*4 and
         all(raw["INPUT772"][4*(i*772+771):4*(i*772+772)] == bytes.fromhex("e1e0e03c")
             for i in range(42)), "original stored k/255 word, not integer7")
    for key in np["required_false_fields"]:
        need(native[key] is False, "original nonclaims remain false: "+key)
    need(native["conditional_scope"] ==
         "fixed_pooled_W1_b1_k_rank1_P64_stored_matrix_balls_RNE32_expression_activation_error_finite_outputs",
         "unchanged conditional expression domain")
    need(trace(native["common_interval_denominator"]) == NATIVE_DH and DH % NATIVE_DH == 0,
         "exact fixed integer interval lift")
    for key in ("gamma_W1", "gamma_readout", "first_layer_additive_error", "readout_additive_error"):
        need(native_ratio(native[key]) == reference_ratio(ref[key]), "native/reference global scalar "+key)
    need(len(native["centers"]) == len(ref["centers"]) == 2, "all original/current centers")
    for actual, saved, name in zip(native["centers"], ref["centers"], CENTERS):
        need(actual["name"] == saved["name"] == name and set(actual) == set(saved) and
             actual["stored_reference_words_sha256"] == saved["stored_reference_words_sha256"], "center identities")
        for key in set(saved)-{"name", "stored_reference_words_sha256"}:
            need(native_ratio(actual[key]) == reference_ratio(saved[key]), "all center rational bindings")
    need(native["parameter_rounding_trace"] == parse(raw["PARAMETER_TRACE"]) and
         ref["traces"]["parameter_rounding"] ==
         {"bytes": len(raw["PARAMETER_TRACE"]), "sha256": sha(raw["PARAMETER_TRACE"])},
         "prior qualified complete parameter trace")
    return candidate, profile, temperature, native, ref

def calculate(raw, protocol):
    candidate, action, T, native, ref = bind(raw, protocol)
    hb = tensor_blocks(raw["HEAD"], HEAD_SCHEMA)
    ab = tensor_blocks(raw["ADAPTER"], ADAPTER_SCHEMA)
    wwords = struct.unpack("<512H", hb["act_head.2.weight"])
    bwords = struct.unpack("<2H", hb["act_head.2.bias"])
    awords = struct.unpack("<64I", ab["model.act_head.2.A"])
    bfactor = struct.unpack("<2I", ab["model.act_head.2.B"])
    w, bias = [word_units(v, 16) for v in wwords], [word_units(v, 16) for v in bwords]
    av, bv = [word_units(v, 32) for v in awords], [word_units(v, 32) for v in bfactor]
    WORK["unique_head_readout_words"] = 514
    WORK["unique_adapter_factor_words"] = 66
    c = [bv[r]*av[j] for r in range(2) for j in range(64)]
    WORK["exact_reference_C_products"] = 128
    c2 = F(sum(v*v for v in c), DV*DV)
    WORK["reference_C_square_products"] = 128
    need(c2 == reference_ratio(ref["centers"][1]["exact_reference_C_norm_squared"]) and
         reference_ratio(ref["centers"][0]["exact_reference_C_norm_squared"]) == 0, "same exact BA centers")
    orig = [widen16(v) for v in wwords]
    current = list(orig)
    parameters = native["parameter_rounding_trace"]
    need(len(parameters) == 128 and
         [(r["row"], r["column"]) for r in parameters] ==
         [(r, j) for r in range(2) for j in range(64)], "fixed prior parameter-trace order")
    for item in parameters:
        product, total = int(item["product_word"], 16), int(item["sum_word"], 16)
        need(format(product, "08x") == item["product_word"] and
             format(total, "08x") == item["sum_word"], "canonical prior rounding words")
        word_units(product, 32); word_units(total, 32)
        current[item["row"]*256+item["column"]] = total
        WORK["bound_parameter_rounding_trace_words"] += 2
    for name, words, center in zip(CENTERS, (orig, current), ref["centers"]):
        need(sha(struct.pack("<512I", *words)) == center["stored_reference_words_sha256"],
             "complete512 stored center words "+name)
    vd = [(w[j]-w[256+j]) << 274 for j in range(256)]
    vc = [vd[j]+(c[j]-c[64+j] if j < 64 else 0) for j in range(256)]
    vectors = (vd, vc)
    bias_term = (bias[0]-bias[1])*(DH << 274)
    denominator = DH*DV
    gamma = reference_ratio(ref["gamma_readout"])
    add = reference_ratio(ref["readout_additive_error"])
    need(gamma == F(644, (1 << 24)-644), "same644-rounded-primitive envelope")
    need(len(native["profiles"]) == len(ref["profiles"]) == 4, "all4 original profiles")
    rows, summaries = [], []
    for pindex, ((cube, epsilon), np, rp) in enumerate(zip(PROFILES, native["profiles"], ref["profiles"])):
        guard()
        for p in (np, rp):
            need(p["cube_upper"] == cube and p["activation_error_condition"] == epsilon and
                 p["activation_condition_proved_for_opaque_backend"] is False and len(p["rows"]) == 84,
                 "fixed complete profile; no subset")
        need(len(np["hidden_boxes"]) == 42, "all42 retained boxes")
        group = []
        for i, box in enumerate(np["hidden_boxes"]):
            guard()
            need(box["index"] == i and len(box["lower"]) == len(box["upper"]) == 256, "box row order")
            lift = DH//NATIVE_DH
            lo = [trace(v)*lift for v in box["lower"]]
            hi = [trace(v)*lift for v in box["upper"]]
            need(all(a <= b for a, b in zip(lo, hi)), "all retained intervals ordered")
            WORK["hidden_endpoint_words_lifted_without_rounding"] += 512
            maxima = [max(abs(a), abs(b)) for a, b in zip(lo, hi)]
            h2 = F(sum(v*v for v in maxima[:64]), DH*DH)
            WORK["hidden_norm_square_products"] += 64
            absolute = [F(abs(bias[r])*DH+sum(abs(w[r*256+j])*maxima[j] for j in range(256)),
                          DH << 24) for r in range(2)]
            WORK["absolute_base_products"] += 512
            for cindex, (name, vector) in enumerate(zip(CENTERS, vectors)):
                k = 2*i+cindex
                a, saved = np["rows"][k], rp["rows"][k]
                need(a["index"] == saved["index"] == i and a["center"] == saved["center"] == name,
                     "original row-center order")
                for field in ("first_layer_finite_domain", "hidden_range_domain", "conditional_action_zero_proved"):
                    need(type(a[field]) is bool and a[field] == saved[field], "same original domain truth")
                for field in ("hidden_square_upper", "hidden_norm_upper", "center_box_margin_lower",
                              "matrix_margin_loss_upper", "remaining_margin_lower"):
                    need(native_ratio(a[field]) == reference_ratio(saved[field]), "all old rational row bindings")
                for field in ("absolute_base_terms", "readout_error_upper"):
                    need(len(a[field]) == len(saved[field]) == 2 and
                         all(native_ratio(x) == reference_ratio(y) for x, y in zip(a[field], saved[field])),
                         "both original readout channels")
                lower_num = bias_term+sum(v*(lo[j] if v >= 0 else hi[j]) for j, v in enumerate(vector))
                upper_num = bias_term+sum(v*(hi[j] if v >= 0 else lo[j]) for j, v in enumerate(vector))
                WORK["linear_box_endpoint_products"] += 512
                lower, upper = F(lower_num, denominator), F(upper_num, denominator)
                need(lower == reference_ratio(saved["center_box_margin_lower"]) and lower <= upper,
                     "independent box lower rebuild and true upper")
                center = ref["centers"][cindex]
                radius = reference_ratio(center["exact_BA_radius_upper"])
                ccap = reference_ratio(center["reference_C_norm_upper"])
                cap = reference_ratio(center["candidate_C_norm_upper"])
                need(radius >= 0 and ccap >= 0 and cap == ccap+radius and
                     ccap*ccap >= (F(0) if name == "original" else c2), "unchanged effective-ball cover")
                hcap = reference_ratio(saved["hidden_norm_upper"])
                need(h2 == reference_ratio(saved["hidden_square_upper"]) and hcap >= 0 and hcap*hcap >= h2,
                     "wholeP64 hidden-norm cap retained")
                need(all(x == reference_ratio(y) for x, y in zip(absolute, saved["absolute_base_terms"])),
                     "independent absolute base readout bounds")
                loss = F(99, 70)*radius*hcap
                errors = [gamma*(u+cap*hcap)+add for u in absolute]
                need(loss == reference_ratio(saved["matrix_margin_loss_upper"]), "original symmetric matrix allowance")
                need(all(x == reference_ratio(y) for x, y in zip(errors, saved["readout_error_upper"])),
                     "original symmetric readout allowances")
                WORK["matrix_loss_equalities"] += 1
                WORK["readout_error_equalities"] += 2
                allowance = loss+sum(errors)
                mlower, mupper = lower-allowance, upper+allowance
                need(mlower == reference_ratio(saved["remaining_margin_lower"]), "old complete lower certificate unchanged")
                WORK["old_lower_and_remaining_equalities"] += 2
                flags = {"upper_below_three_T_over_two": 2*mupper < 3*T,
                         "lower_strictly_above_minus_ten_T": mlower > -10*T,
                         "upper_strictly_below_ten_T": mupper < 10*T}
                WORK["fixed_ideal_rule_predicates"] += 3
                need(a["hidden_range_domain"] == all(v <= (DH << 32) for v in maxima),
                     "same full hidden-range domain")
                domain = a["first_layer_finite_domain"] and a["hidden_range_domain"]
                status = ("CONDITIONAL_IDEAL_V8_ESCALATE_PROVED" if domain and all(flags.values()) else
                          "DOMAIN_NOT_CERTIFIED" if not domain else "FIXED_BOUND_INCONCLUSIVE")
                item = {"cube_upper": cube, "activation_error_condition": epsilon, "index": i, "center": name,
                        "source_domain_certified_conditionally": domain,
                        "center_box_margin_lower": packed(lower), "center_box_margin_upper": packed(upper),
                        "symmetric_matrix_and_readout_allowance": packed(allowance),
                        "complete_margin_lower": packed(mlower), "complete_margin_upper": packed(mupper),
                        "gap_to_sufficient_rule_ceiling": packed(F(3, 2)*T-mupper),
                        "lower_OOD_slack": packed(mlower+10*T), "upper_OOD_slack": packed(10*T-mupper),
                        "predicates": flags, "status": status}
                rows.append(item); group.append(item)
                WORK["complete_row_center_cases"] += 1
        for name in CENTERS:
            family = [v for v in group if v["center"] == name]
            # All42 cases are retained, including nonpositive or unavailable ones.
            summaries.append({"cube_upper": cube, "activation_error_condition": epsilon, "center": name,
                "rows": len(family), "proved": sum(v["status"] == "CONDITIONAL_IDEAL_V8_ESCALATE_PROVED" for v in family),
                "inconclusive": sum(v["status"] == "FIXED_BOUND_INCONCLUSIVE" for v in family),
                "domain_not_certified": sum(v["status"] == "DOMAIN_NOT_CERTIFIED" for v in family),
                "maximum_margin_upper": packed(max(F(int(v["complete_margin_upper"]["numerator_hex"],16),
                    int(v["complete_margin_upper"]["denominator_hex"],16)) for v in family)),
                "minimum_rule_ceiling_slack": packed(min(F(int(v["gap_to_sufficient_rule_ceiling"]["numerator_hex"],16),
                    int(v["gap_to_sufficient_rule_ceiling"]["denominator_hex"],16)) for v in family))})
    need(WORK == EXPECTED_WORK and len(rows) == 336 and len(summaries) == 8, "complete fixed336 counts")
    result = {"schema": "hepta.act.frozen-v8-rule-on-retained-cubes.v1",
        "status": "COMPLETE_FIXED_ALL336_RULE_BRIDGE", "work": dict(WORK), "families": summaries,
        "candidate_id": candidate["candidate_id"], "adapter_sha256": candidate["adapter_sha256"],
        "action_training_profile_id": action["profile_id"], "fixed_temperature": packed(T),
        "centers_retained": ref["centers"], "original_conditional_algorithm": ref["algorithm"],
        "all_original336_cases_retained": True, "no_radius_or_cube_or_epsilon_selection": True,
        "prior_native_qualification_reused_not_rerun": True,
        "new_W1_hidden_or_rounding_kernel_replay": False,
        "fixed_T_and_ideal_softmax_semantics_required": True,
        "actual_Torch_F64_softmax_or_exp_conformance_proved": False,
        "actual_F64_subtraction_or_temperature_division_replayed": False,
        "opaque_backend_conformance_proved": False, "activation_global_error_proved": False,
        "deployed_F64_norm_filter_equivalence_proved": False, "production_eligible": False,
        "scope": "Only all42 original RAW pooled rows, fixedW1/b1/k, original/current exact stored-F32-matrix balls, rank1P64, namedRNE32-expression/activation/finite-output conditions and frozen ideal v8 temperature rule. No COMPACT/scale/whole-model/new-temperature/market/NDU claim.",
        "inference_claim": "If every listed condition holds, the unchanged ideal v8 research rule is ESCALATE on proved cases. This is a conditional editing-family boundary, not actual opaque backend replay or deployment."}
    return result, rows

def write(path, value, raw=False):
    value = value if raw else (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                                          allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as f:
        f.write(value); f.flush()
    need(Path(path).read_bytes() == value, "complete output readback")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True); ap.add_argument("--sha256", required=True)
    args = ap.parse_args()
    pp = Path(args.protocol); pr = pp.read_bytes()
    need(sha(pr) == args.sha256 and sys.flags.optimize == 0, "frozen protocol and unoptimized guards")
    p = parse(pr)
    need(p["status"] == "FROZEN_AFTER_PARENT_REVIEW" and p["scientific_executions_started"] == 0 and
         p["expected_work"] == EXPECTED_WORK, "fixed one approved audit")
    need(p["budget"] == {"whole_CPU_seconds":3, "whole_wall_seconds":15,
         "CPU_soft_limit":4, "CPU_hard_limit":5, "emergency_wall_seconds":20}, "fixed full budget")
    out = Path(p["output"]); reserve = out/"FAILURE_RECEIPT_RESERVE.bin"
    owned = False; reserved = False; error = None; result = None; archive_pin = None; storage = None
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    def expired(signum, frame):
        raise TimeoutError("emergency guard, not successful budget extension")
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 20-(time.monotonic()-ENTRY_WALL)))
    try:
        out.mkdir(parents=False, exist_ok=False); owned = True
        refroot = Path(p["storage"]["reference_root"]).resolve()
        resolved = out.resolve()
        available = os.statvfs(resolved)
        storage = {"resolved_output": str(resolved), "actual_st_dev": out.stat().st_dev,
                   "reference_st_dev": refroot.stat().st_dev,
                   "available_bytes_before_reserve": available.f_bavail*available.f_frsize}
        need(resolved.is_relative_to(refroot) and storage["actual_st_dev"] ==
             storage["reference_st_dev"] == p["storage"]["observed_st_dev"] and
             storage["available_bytes_before_reserve"] >= 2*1024**3, "actual fixed data-volume2GiB admission")
        payload = hashlib.shake_256(b"hepta-act-v8-cube-failure-receipt-reserve-v1").digest(1024**2)
        with reserve.open("xb") as f:
            reserved = True; f.write(payload); f.flush(); os.fsync(f.fileno())
        need(reserve.read_bytes() == payload and reserve.stat().st_blocks*512 >= 1024**2,
             "allocated/readback1MiB receipt reserve")
        raw = {}
        for key, spec in p["inputs"].items():
            b = Path(spec["path"]).read_bytes()
            need({"bytes":len(b),"sha256":sha(b)} == {k:spec[k] for k in ("bytes","sha256")},
                 "complete fixed input:"+key)
            raw[key] = b
        for name, spec in p["sources"].items():
            need(pin(pp.parent/name) == spec, "complete source:"+name)
        result, rows = calculate(raw, p)
        write(out/"ALL336_ROW_BOUNDS_PRIVATE.json", rows)
        result.update(protocol_sha256=args.sha256, source=pin(Path(__file__)),
                      input_pins=p["inputs"], source_pins=p["sources"],
                      row_bounds=pin(out/"ALL336_ROW_BOUNDS_PRIVATE.json"))
        write(out/"RESULT.json", result)
        for key, spec in p["inputs"].items():
            need(pin(spec["path"]) == {k:spec[k] for k in ("bytes","sha256")}, "unchanged input:"+key)
        for name, spec in p["sources"].items():
            need(pin(pp.parent/name) == spec, "unchanged source:"+name)
    except BaseException as exc:
        error = {"type":type(exc).__name__, "message":str(exc), "traceback":traceback.format_exc(),
                 "work":dict(WORK)}
        if reserved:
            try:
                reserve.unlink(); reserved = False
            except BaseException as release_error:
                error["reserve_release_error"] = str(release_error)
        if owned:
            try:
                write(out/"FAILURE.json", error)
            except BaseException as write_error:
                error["failure_write_error"] = str(write_error)
    try:
        if owned:
            members = [{"name":f.name, **pin(f)} for f in sorted(out.iterdir())
                       if f.is_file() and f != reserve]
            write(out/"SCIENTIFIC_MANIFEST.json", {"files":members})
            archive = out/"RETAINED_OUTPUTS.zip"
            with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for row in members:
                    z.write(out/row["name"], row["name"])
                z.write(out/"SCIENTIFIC_MANIFEST.json", "SCIENTIFIC_MANIFEST.json")
            archive_pin = pin(archive)
    except BaseException as exc:
        error = error or {"type":type(exc).__name__, "message":str(exc), "phase":"retention"}
    if reserved:
        try:
            reserve.unlink(); reserved = False
        except BaseException as exc:
            error = error or {"type":type(exc).__name__, "message":str(exc), "phase":"reserve_release"}
    result_pin = None
    try:
        if owned and (out/"RESULT.json").exists():
            result_pin = pin(out/"RESULT.json")
    except BaseException as exc:
        error = error or {"type":type(exc).__name__, "message":str(exc), "phase":"result_hash"}
    cpu, wall = time.process_time(), time.monotonic()-ENTRY_WALL
    passed = result is not None and error is None and archive_pin is not None and not reserved and cpu <= 3 and wall <= 15
    signal.setitimer(signal.ITIMER_REAL, 0)
    receipt = {"status":"COMPLETE_WITHIN_BUDGET" if passed else "FAILED_RETAINED",
        "protocol_sha256":args.sha256, "CPU_seconds":cpu, "wall_seconds":wall,
        "work":dict(WORK), "result":result_pin, "archive":archive_pin, "error":error,
        "storage":storage, "output_directory_owned":owned, "reserve_remaining":reserved,
        "children_created":0, "automatic_retries":0,
        "cost_scope":"Whole single-process setup/imports/storage reserve/all input-source hashes/exact audit/output/archive/reserve-release; only final small receipt write/readback/print/exit excluded. Prior cube construction costs are separate reused evidence."}
    if owned:
        try:
            write(out/"COMPLETE_COST.json", receipt)
        except BaseException as exc:
            passed = False
            receipt.update(status="FAILED_FINAL_COST_WRITE", final_cost_write_error=str(exc))
    print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    return 0 if passed else 1

if __name__ == "__main__":
    sys.exit(main())
