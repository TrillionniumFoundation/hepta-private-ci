"""Exact rational application to authenticated saved words, with no science replay.

The only exponentiation enclosure is the frozen rational Taylor utility. No
floating exp/log/tanh/sqrt, native, NumPy, model, codec or target module is used.
"""
from fractions import Fraction as F
from pathlib import Path
import ast
import hashlib
import json
import os
import resource
import struct
import time
import traceback

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
OUT = ROOT / "first_application_v2"
START = time.monotonic()
CHECKS = []
POLICY_ROWS = []
LAW_ROWS = []
GAIN_ROWS = []
STOP_ROWS = []
DATA = {}
RAW = {}


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check(label, condition):
    CHECKS.append({"label": label, "passed": bool(condition)})
    if not condition:
        raise ValueError(label)
    if time.monotonic() - START > 120:
        raise RuntimeError("Fixed pure saved-word application deadline")


def save(name, value):
    raw = canonical(value)
    if len(raw) > 16 << 20:
        raise ValueError("Fixed output cap")
    path = OUT / name
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("Complete output readback differs")
    return identity(raw)


def rational(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def packed(value):
    value = F(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def key(value):
    if type(value) is dict and set(value) == {"tuple"}:
        return tuple(key(x) for x in value["tuple"])
    if type(value) in (str, int, bool) or value is None:
        return value
    raise TypeError("Saved mapping key ABI")


def mapping(value):
    pairs = value["dict_items"]
    result = {}
    for k, v in pairs:
        k = key(k)
        if k in result:
            raise ValueError("Repeated original mapping key")
        result[k] = v
    return result


def word_bytes(value):
    names = [x for x in ("raw_le_hex", "ieee754_le_hex") if x in value]
    if len(names) != 1 or set(value) != {"f64_hex", names[0]}:
        raise TypeError("Exact saved F64 word ABI")
    raw = bytes.fromhex(value[names[0]])
    if len(raw) != 8 or struct.unpack("<d", raw)[0].hex() != value["f64_hex"]:
        raise ValueError("Original F64 bytes/hex mismatch")
    return raw


def word(value):
    return F.from_float(struct.unpack("<d", word_bytes(value))[0])


def word_row(value):
    if set(value) != {"dtype", "shape", "raw_hex"} or value["dtype"] != "<f8" or value["shape"] != [2]:
        raise TypeError("Original N2 F64 array ABI")
    raw = bytes.fromhex(value["raw_hex"])
    if len(raw) != 16:
        raise ValueError("Original N2 array size")
    return [F.from_float(x) for x in struct.unpack("<2d", raw)]


def projected_word(raw):
    if len(raw) != 8:
        raise ValueError("One original F64 word")
    return {"f64_hex": struct.unpack("<d", raw)[0].hex(),
            "ieee754_le_hex": raw.hex()}


def primal_map(value):
    result = {}
    for entry in value["tuple"]:
        name, v = entry["tuple"]
        if type(name) is not str or name in result:
            raise TypeError("Original native primal tuple ABI")
        result[name] = v
    return result


def line(original, kind):
    obj = mapping(original)
    raw = bytes.fromhex(obj["raw_hex"])
    check("one original native line", raw.endswith(b"\n") and raw.count(b"\n") == 1 and b"\r" not in raw)
    digest_body = raw[:-1] if kind == "request" else raw
    check("original " + kind + " line SHA", hashlib.sha256(digest_body).hexdigest() == obj[kind + "_sha256"])
    return obj, raw[:-1].decode("ascii").split("\t")


def payload_descriptor(name):
    return {k: BINDING["inputs"][name][k] for k in ("bytes", "sha256")}


def verify_inputs():
    before = {}
    for name, pin in BINDING["inputs"].items():
        path = Path(pin["path"])
        if path.is_symlink() or not path.is_file():
            raise ValueError("Regular pinned saved input")
        raw = path.read_bytes()
        check("input bytes/SHA " + name, len(raw) <= 16 << 20 and identity(raw) == payload_descriptor(name))
        before[name] = identity(raw)
        RAW[name] = raw
        if path.suffix == ".json":
            DATA[name] = json.loads(raw)
    save("INPUT_BEFORE.json", before)
    return before


def apply():
    from interval_math import TERMS, DYADIC_BITS, ABS_INPUT_BOUND, exp_hex_interval, log_mass_abs_bound

    check("frozen Taylor and dyadic profile", (TERMS, DYADIC_BITS, ABS_INPUT_BOUND) == (96, 200, F(16)))
    projection = DATA["projection_result"]
    audit = DATA["full_audit_result"]
    actual = DATA["scientific_result"]
    check("successful independent original-word projection", projection["passed"] is True and projection["checks_passed"] == 333 and projection["original_captures_read"] == 169)
    check("successful independent full original audit", audit["passed"] is True and audit["checks_passed"] == 11211 and audit["original_G_status"] == "FAILED" and audit["original_G_relabelled"] is False)
    check("original science success remains distinct from G failure", actual["passed"] is True and actual["original_G_status"] == "FAILED" and actual["training_rows_only"] == [8, 9])
    check("projection exact word files", projection["policy_file"] == payload_descriptor("policy_words") and projection["scalar_file"] == payload_descriptor("scalar_words"))
    report_pin = payload_descriptor("objective_words")
    check("complete objective word report bound to successful audit", audit["reports"]["COMPLETE_SAVED_OBJECTIVES.words.json"] == report_pin == DATA["full_audit_manifest"]["files"]["COMPLETE_SAVED_OBJECTIVES.words.json"])
    status = json.loads(DATA["projection_normal_status"]["content"][0]["text"])
    logs = json.loads(DATA["projection_normal_logs"]["content"][0]["text"])
    check("original successful projection normal", status["job_id"] == logs["job_id"] == projection["normal_job_id"] == "1a2b600d0d9-d253-3a42e" and status["state"] == "succeeded" and status["exit_code"] == 0 and status["output_complete"] and status["output_durable"] and not any(status[k] for k in ("timed_out", "automatic_retry", "cancelled")))
    for stream, expected in (("stdout", 153), ("stderr", 0)):
        row = logs[stream]
        raw = bytes.fromhex(row["bytes_hex"])
        check("original complete normal " + stream, row["offset"] == 0 and row["eof"] and row["size"] == row["next_offset"] == len(raw) == expected and raw.decode() == row["text"] and status["log_bytes"][stream] == {"seen": expected, "stored": expected} and status["log_synced"][stream] and not status["log_truncated"][stream] and status["log_errors"][stream] is None)
    mf = DATA["scientific_source_manifest"]
    check("actual scientific source manifest", payload_descriptor("scientific_source_manifest")["sha256"] == actual["source_manifest_sha256"] == audit["original_source_manifest_sha256"])
    for label, relative in (("ce_source", "legacy/vendor/natural400_objective_adaptive_actor_native.py"), ("objective_source", "research/mth_objective.py"), ("native_adapter_source", "native/native_weighted_adapter.py"), ("native_client_source", "native/native_c0_client.py")):
        check("actual frozen source " + label, mf["files"][relative] == payload_descriptor(label))
    assignments = [ast.literal_eval(n.value) for n in ast.parse(RAW["ce_source"]).body
                   if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ETA" for t in n.targets)]
    check("original ETA literal", len(assignments) == 1 and type(assignments[0]) is float and F(assignments[0]) == 4)
    eta = F(assignments[0])
    objs = {name: mapping(value) for name, value in mapping(DATA["objective_words"]["actual_objectives"]).items()}
    base, new, static = (objs[name] for name in ("base_dynamic", "shared_dynamic", "shared_static"))
    check("same-owner static comparator", new["owner_identity"] == static["owner_identity"] and new["static"] is False and static["static"] is True)
    check("common dynamic physical tree", base["original_control_tree"] == new["original_control_tree"])
    ce, cr = word(new["emit_fee_f64"]), word(new["refine_fee_f64"])
    check("positive original fees", ce > 0 and cr > 0)
    for name, obj in objs.items():
        summary = actual["actual_objectives"][name]
        for field in ("emit_fee_f64", "refine_fee_f64"):
            check("summary exact fee word " + name + "/" + field, struct.pack("<d", summary[field]) == word_bytes(obj[field]))
        for field in ("base_setup_copy_fee", "extra_root_fee", "row_fixed_fee"):
            check("summary exact fee array " + name + "/" + field, struct.pack("<2d", *summary[field]) == bytes.fromhex(obj[field]["raw_hex"]))
    for field in ("emit_fee_f64", "refine_fee_f64", "base_setup_copy_fee", "extra_root_fee", "row_fixed_fee"):
        check("same before/after gain fee " + field, base[field] == new[field])
    check("same comparator emit/refine words", all(new[k] == static[k] for k in ("emit_fee_f64", "refine_fee_f64")))
    fee_report = {"eta_from_original_source": {"f64_hex": assignments[0].hex(), "exact": packed(eta), "source": payload_descriptor("ce_source")}, "emit_fee_original": new["emit_fee_f64"], "refine_fee_original": new["refine_fee_f64"], "emit_fee_exact_word": packed(ce), "refine_fee_exact_word": packed(cr), "dynamic_row_fixed_original": new["row_fixed_fee"], "static_row_fixed_original": static["row_fixed_fee"], "base_setup_copy_and_extra": {n: {k: objs[n][k] for k in ("base_setup_copy_fee", "extra_root_fee")} for n in ("shared_dynamic", "shared_static")}}
    save("ACTUAL_FEE_AND_ETA_WORDS.json", fee_report)

    policies = DATA["policy_words"]["rows"]
    check("all22 policy arrays", len(policies) == 22)
    active = ((),) + tuple(((a, s),) for a in (1, 2) for s in (-1, 1))
    paths = active + tuple(((a, s), (b, t)) for a in (1, 2) for s in (-1, 1) for b in (1, 2) for t in (-1, 1))
    expected_arrays = {("dynamic_tree", p) for p in paths} | {("static_tree", ())}
    check("all exact dynamic/static policy positions", {(p["tree_kind"], tuple(map(tuple, p["path"]))) for p in policies} == expected_arrays)
    root_policy = {}
    for array in policies:
        p = tuple(map(tuple, array["path"]))
        kind = array["tree_kind"]
        raw = bytes.fromhex(array["raw_le_hex"])
        check("policy array bytes and descriptor", array["dtype"] == "<f8" and array["shape"] == [2, 3] and len(raw) == 48 and hashlib.sha256(raw).hexdigest() == array["raw_sha256"] and array["descriptor_content_key"] == "npy:" + array["npy"]["sha256"])
        check("physical tree binds original policy", array["tree_identity"] == (new if kind == "dynamic_tree" else static)["original_control_tree"])
        check("policy capture pin", DATA["projection_captures"][array["capture"]["name"]] == array["capture"])
        for i, entries in enumerate(array["rows"]):
            check("policy row raw words", len(entries) == 3 and b"".join(word_bytes(w) for w in entries) == raw[24*i:24*(i+1)])
            intervals = [exp_hex_interval(w["f64_hex"]) for w in entries]
            lower = sum((e[0] for e in intervals), F())
            upper = sum((e[1] for e in intervals), F())
            epsilon = max(abs(lower - 1), abs(upper - 1))
            logabs = log_mass_abs_bound(lower, upper)
            row = {"tree_kind": kind, "path": array["path"], "row": i, "forced_Emit": array["forced_Emit"], "source_capture": array["capture"], "descriptor_content_key": array["descriptor_content_key"], "original_npy": array["npy"], "original_words": entries, "exp_intervals": [{"lower": packed(a), "upper": packed(b)} for a, b in intervals], "mass_interval": {"lower": packed(lower), "upper": packed(upper)}, "epsilon": packed(epsilon), "log_mass_abs_upper": packed(logabs), "eta": packed(eta), "h": packed(logabs / eta)}
            POLICY_ROWS.append(row)
            save("policy_rows/row_%02d.json" % (len(POLICY_ROWS)-1), row)
            check("positive close-to-one action mass", 0 < lower <= upper and epsilon < 1)
            if array["forced_Emit"]:
                check("forcedEmit exact words and unit mass", [e["f64_hex"] for e in entries] == ["0x0.0p+0", "-inf", "-inf"] and lower == upper == 1 and logabs == 0)
            if kind == "dynamic_tree" and not p:
                root_policy[i] = row
    check("all44 original policy rows", len(POLICY_ROWS) == 44 and len(root_policy) == 2)
    h = max(rational(r["h"]) for r in POLICY_ROWS)

    lo, hi = F(-7, 20), F(1)
    width = hi-lo
    scalar_rows = DATA["scalar_words"]["rows"]
    check("20 common C0 positions", len(scalar_rows) == 20 and {(tuple(map(tuple, r["path"])), r["action"], r["row"]) for r in scalar_rows} == {(p, a, i) for p in active for a in (1, 2) for i in (0, 1)})
    handles = set()
    exact_norm_differences = []
    for entry in scalar_rows:
        pth, action, i = tuple(map(tuple, entry["path"])), entry["action"], entry["row"]
        common = entry["common_original_words"]
        p, q = word(common["probability_plus"]), word(common["complement"])
        xm, xp = map(word, common["increments"]["tuple"])
        rho, kappa, amplitude = map(word, common["coefficients"]["tuple"])
        check("positive raw event inputs and fixed ordered support", 0 < p < 1 and 0 < q < 1 and xp > xm)
        mass = p+q
        pstar, qstar = p/mass, q/mass
        dx = xp-xm
        exact_covariance = pstar*qstar*dx*dx
        left = min(qstar, pstar)*dx*dx
        right = 2*amplitude*width
        pair = {}
        for mode in ("base_dynamic", "shared_dynamic"):
            saved = entry["original_steps"][mode]
            scalar_step = mapping(mapping(objs[mode]["fresh_native_steps"])[pth, action])
            fees = list(map(word, scalar_step["current_fees"]["tuple"]))
            sc = mapping(scalar_step["scalar_steps"]["tuple"][i])
            check("original scalar fee and common fields", fees == [cr, cr] and word(sc["probability_plus"]) == p and word(sc["complement"]) == q and tuple(map(word, sc["increments"]["tuple"])) == (xm, xp) and tuple(map(word, sc["coefficients"]["tuple"])) == (rho, kappa, amplitude))
            diagnostic = actual["actual_objectives"][mode]["whole_box_diagnostics"]
            same = [b["value"][i] for b in diagnostic if b["key"] == [entry["path"], action]]
            check("original whole-box diagnostic cardinality", len(same) == 1)
            d = same[0]
            check("original diagnostic exact quantities", rational(d["raw_mass"]) == mass and rational(d["normalized_min_mass"]) == min(qstar, pstar) and rational(d["delta_x"]) == dx and rational(d["left"]) == left and rational(d["right"]) == right and rational(d["strictly_positive_margin"]) == left-right)
            primal = primal_map(saved["native_primal_returned"])
            req, fields = line(saved["native_request"]["original"], "request")
            ret, answer = line(saved["native_return"]["original"], "return")
            handle = primal["handle"]
            check("fresh original handle binding", handle not in handles and req["sequence"] == ret["sequence"] == handle and req["command"] == ret["command"] == "LINEARIZE")
            handles.add(handle)
            expected = [word_bytes(common[k])[::-1].hex() for k in ("complement", "probability_plus")]
            expected += [word_bytes(v)[::-1].hex() for v in common["increments"]["tuple"]]
            check("exact original request law words", len(fields) == 9 and fields[:3] == ["LINEARIZE", str(handle), saved["conditioning_digest"]] and fields[3:7] == expected and fields[3:] == primal["input_words"]["tuple"])
            check("original successful native response identity", len(answer) == 22 and answer[:5] == ["OK", str(handle), "LINEARIZE", req["request_sha256"], str(handle)] and answer[21] == primal["authority"] == "DENY_ALL")
            check("request and return digests", primal["request_digest"] == req["request_sha256"] and [primal[k] for k in ("law_digest", "estimate_digest", "receipt_digest")] == answer[5:8])
            native_word_fields = ("mean_increment", "mean_utility", "covariance", "cross_moment", "z", "normalized_weight_minus", "normalized_weight_plus", "maximum_weight", "scaled_total_weight", "normalization_residual", "condition_estimate", "increment_eigenvalue_lower_estimate", "maximum_relative_residual")
            check("all native returned F64 fields", all(word_bytes(primal[k])[::-1].hex() == answer[8+j] for j, k in enumerate(native_word_fields)))
            nr = list(map(word, saved["native_normalized_weights_returned"]["tuple"]))
            check("actual normalized return independently bound", nr == [word(primal["normalized_weight_minus"]), word(primal["normalized_weight_plus"])] and all(0 < v <= 1 for v in nr))
            children = [F.from_float(struct.unpack(">d", bytes.fromhex(v))[0]) for v in fields[7:9]]
            check("retained actual comparison children in common box", all(lo <= v <= hi for v in children))
            for tag in ("scalar_callback",):
                check("original scalar capture identity", DATA["projection_captures"][saved[tag]["name"]] == saved[tag])
            for tag in ("native_request", "native_return"):
                cap = saved[tag]["capture"]
                check("original wire capture identity", DATA["projection_captures"][cap["name"]] == cap)
            diff = [nr[0]-qstar, nr[1]-pstar]
            exact_norm_differences.extend(diff)
            pair[mode] = {"scalar_capture": saved["scalar_callback"], "native_request_capture": saved["native_request"]["capture"], "native_return_capture": saved["native_return"]["capture"], "original_request_line_hex": req["raw_hex"], "original_request_sha256": req["request_sha256"], "original_return_line_hex": ret["raw_hex"], "original_return_sha256": ret["return_sha256"], "original_normalized_return_words": saved["native_normalized_weights_returned"], "actual_returned_normalized_values": list(map(packed, nr)), "actual_return_minus_exact_raw_normalization": list(map(packed, diff)), "actual_normalization_sum_residual": packed(sum(nr)-1), "native_covariance_word": primal["covariance"], "native_covariance_minus_exact_raw_law": packed(word(primal["covariance"])-exact_covariance), "exact_raw_law_cross_moment_for_retained_children": packed(pstar*qstar*(children[1]-children[0])*dx), "exact_raw_law_z_for_retained_children": packed((children[1]-children[0])/dx), "conditioning_digest": saved["conditioning_digest"], "original_scalar_coefficients": sc["coefficients"]}
        row = {"path": entry["path"], "action": action, "row": i, "original_common_words": common, "raw_mass": packed(mass), "exact_normalized_minus": packed(qstar), "exact_normalized_plus": packed(pstar), "exact_delta_x": packed(dx), "exact_covariance": packed(exact_covariance), "rho": packed(rho), "kappa": packed(kappa), "A": packed(amplitude), "common_interval": [packed(lo), packed(hi)], "M2_left": packed(left), "M2_right": packed(right), "M2_margin": packed(left-right), "original_native_steps": pair}
        LAW_ROWS.append(row)
        save("law_rows/row_%02d.json" % (len(LAW_ROWS)-1), row)
        check("exact normalized positive finite event law", pstar+qstar == 1 and min(pstar, qstar) > 0 and exact_covariance > 0)
        check("original coefficient ranges", F(1, 20) <= rho <= F(1, 8) and F(1, 50) <= kappa <= F(1, 16) and F(1, 10) <= amplitude <= F(1, 4))
        check("strict whole-box M2", left > right)
        check("roots lie inside minus-one/one for all common-box children", -(1+rho)-kappa < lo-amplitude and (1+rho)+kappa > hi)
        check("root derivative upper 21/16", 1+rho+3*kappa <= F(21, 16))
    check("forty distinct original LINEARIZE returns", len(handles) == 40 and len(LAW_ROWS) == 20)

    emit_lo, emit_hi = -ce, 1-ce
    cont_lo, cont_hi = -F(1, 3)-cr, F(20, 21)-cr
    lower_margin = min(emit_lo, cont_lo)-lo
    upper_margin = hi-max(emit_hi, cont_hi)
    box = {"I": [packed(lo), packed(hi)], "h_all44_rows": packed(h), "emit_interval": [packed(emit_lo), packed(emit_hi)], "continuation_corner_interval": [packed(cont_lo), packed(cont_hi)], "lower_margin_before_logmass": packed(lower_margin), "upper_margin_before_logmass": packed(upper_margin), "lower_margin_after_logmass": packed(lower_margin-h), "upper_margin_after_logmass": packed(upper_margin-h), "normalized_event_law_is_exact_raw_law": True, "global_IEEE_bound": False}
    save("COMMON_BOX_AND_MASS_BRIDGE.json", box)
    check("raw-log action CE preserves I", h < min(lower_margin, upper_margin))

    gross_base = mapping(base["gross_f64"])
    gross_new = mapping(new["gross_f64"])
    exact_base = mapping(base["gross_exact"])
    exact_new = mapping(new["gross_exact"])
    check("all21 before/after terminal arrays", set(gross_base) == set(gross_new) == set(exact_base) == set(exact_new) == set(paths))
    hard_new = {tuple(map(tuple, x["key"])): x["value"] for x in actual["hard_scores"]["shared_dynamic"]}
    for pth in paths:
        bw, nw = word_row(gross_base[pth]), word_row(gross_new[pth])
        be, ne = list(map(rational, exact_base[pth]["tuple"])), list(map(rational, exact_new[pth]["tuple"]))
        for i in (0, 1):
            row = {"path": [list(x) for x in pth], "row": i, "base_gross_original_bytes": bytes.fromhex(gross_base[pth]["raw_hex"])[8*i:8*i+8].hex(), "new_gross_original_bytes": bytes.fromhex(gross_new[pth]["raw_hex"])[8*i:8*i+8].hex(), "base_gross_word_exact": packed(bw[i]), "new_gross_word_exact": packed(nw[i]), "word_gain": packed(nw[i]-bw[i]), "base_exact_quality": packed(be[i]), "new_exact_quality": packed(ne[i]), "exact_quality_gain": packed(ne[i]-be[i])}
            GAIN_ROWS.append(row)
            check("original actual hard gross row", ne[i] == rational(hard_new[pth][i]["gross_quality"]))
            check("all terminal qualities inside zero/one", 0 <= bw[i] <= 1 and 0 <= nw[i] <= 1 and 0 <= be[i] <= 1 and 0 <= ne[i] <= 1)
            check("all42 saved-word gains strictly exceed 1/5", nw[i]-bw[i] > F(1, 5))
    minimum_word = min(rational(r["word_gain"]) for r in GAIN_ROWS)
    minimum_exact = min(rational(r["exact_quality_gain"]) for r in GAIN_ROWS)
    retention = F(16, 21)
    conservative_gain = F(1, 5)*retention**2
    check("required 256/2205 strict gain applicability", conservative_gain == F(256, 2205) and minimum_word*retention**2 > conservative_gain)
    prior = DATA["prior_gain_premises"]
    check("exact-quality gain agrees with separate saved proof", minimum_exact == rational(prior["minimum_exact_terminal_gain"]) and minimum_exact*retention**2 == rational(prior["exact_quality_real_root_gain_lower"]))

    ceiling = F(15, 16)
    fmin = F(21, 20)*ceiling + F(1, 50)*ceiling**3
    rstar = ceiling-cr
    ceiling_margin = fmin-(1-ce+h)
    check("strict continuing root ceiling", fmin == F(8199, 8192) and ceiling_margin > 0 and rstar < 1-ce)
    static_gross = mapping(static["gross_f64"])
    check("same-owner actual root hard bytes", static_gross[()] == gross_new[()])
    dynamic_fixed, static_fixed = word_row(new["row_fixed_fee"]), word_row(static["row_fixed_fee"])
    root_gross = word_row(static_gross[()])
    for i in (0, 1):
        pr = root_policy[i]
        total_upper = rational(pr["mass_interval"]["upper"])
        sc = sum((rational(pr["exp_intervals"][a]["lower"]) for a in (1, 2)), F()) / total_upper
        hirow = rational(pr["h"])
        d = dynamic_fixed[i]-static_fixed[i]
        gap = root_gross[i]-ce-rstar
        lower = d+sc*gap-hirow
        row = {"row": i, "training_index": 8+i, "owner_identity": new["owner_identity"], "gross_original_word": projected_word(bytes.fromhex(static_gross[()]["raw_hex"])[8*i:8*i+8]), "g": packed(root_gross[i]), "emit_fee": packed(ce), "refine_fee": packed(cr), "dynamic_combined_root_fee": packed(dynamic_fixed[i]), "static_combined_root_fee": packed(static_fixed[i]), "d_actual_combined_word_difference": packed(d), "d_minus_nominal_1_over_2000": packed(d-F(1, 2000)), "continuation_root_upper_strict": packed(ceiling), "R_star": packed(rstar), "g_minus_cE_minus_R_star": packed(gap), "s_C_lower": packed(sc), "root_h": packed(hirow), "all_node_h": packed(h), "static_minus_dynamic_lower": packed(lower), "fixed_context_min_preserves_bound": True}
        STOP_ROWS.append(row)
        save("stopping_rows/row_%02d.json" % i, row)
        check("positive actual fee difference and positive multiplier", d > 0 and gap > 0 and 0 < sc <= 1)
        check("strict same-owner static advantage", lower > 0)
    summary = {"schema": "ndu.raw-logmass.actual-saved-word-application.v2", "passed": True, "original_G_status": "FAILED", "original_head_status": "PASSED", "scope": "Fixed exposed training rows8/9, raw saved logword real action masses and exact raw-normalized event law; not IEEE execution equivalence.", "counts": {"policy_arrays": 22, "policy_rows": len(POLICY_ROWS), "action_exp_enclosures": 132, "common_C0_locations": len(LAW_ROWS), "original_native_step_bindings": len(handles), "terminal_gain_pairs": len(GAIN_ROWS), "stopping_rows": len(STOP_ROWS)}, "max_h": packed(h), "common_box": box, "raw_normalization_vs_actual_return": {"comparisons": len(exact_norm_differences), "all_actual_returned_words_equal_exact_raw_normalization": all(x == 0 for x in exact_norm_differences), "maximum_absolute_difference": packed(max(map(abs, exact_norm_differences)))}, "gain": {"minimum_saved_word_terminal_gain": packed(minimum_word), "minimum_exact_quality_terminal_gain": packed(minimum_exact), "gain_retention_per_continuation": packed(retention), "maximum_continuation_depth": 2, "saved_word_real_root_gain_strict_lower": packed(conservative_gain), "saved_word_real_root_gain_non_strict_lower": packed(minimum_word*retention**2), "exact_quality_real_root_gain_non_strict_lower": packed(minimum_exact*retention**2), "same_action_and_context_weights_required": True}, "strict_ceiling": {"F_min_at_15_over_16": packed(fmin), "strict_margin": packed(ceiling_margin), "R_star": packed(rstar)}, "global_static_minus_dynamic_real_lower": packed(min(rational(r["static_minus_dynamic_lower"]) for r in STOP_ROWS)), "new_scientific_model_native_codec_score_target_calls": 0, "floating_exp_log_tanh_sqrt_calls": 0, "transcendental_return_recomputation": False, "full_IEEE_graph_error_bound": False, "new_holdout_or_population_claim": False}
    return summary


def main():
    global BINDING
    os.umask(0o077)
    OUT.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (125, 126))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20,)*2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    error, result, finalization_errors = None, None, []
    source_before, input_before = {}, {}
    try:
        BINDING = json.loads((SOURCE / "INPUT_BINDING.json").read_bytes())
        mf = json.loads((SOURCE / "SOURCE_MANIFEST.json").read_bytes())
        source_before = {n: identity((SOURCE/n).read_bytes()) for n in mf["files"]}
        check("frozen own source identities", source_before == mf["files"])
        save("SOURCE_BEFORE.json", source_before)
        input_before = verify_inputs()
        result = apply()
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        save("FAILURE.json", error)
    finally:
        for name, rows in (("POLICY_MASS_INTERVALS.json", POLICY_ROWS), ("C0_LAW_BINDINGS.json", LAW_ROWS), ("TERMINAL_GAIN_WORDS.json", GAIN_ROWS), ("STRICT_STATIC_ADVANTAGE.json", STOP_ROWS)):
            try:
                save(name, {"complete_prefix": rows, "completed_rows": len(rows), "error": error})
            except BaseException as exc:
                finalization_errors.append({"stage": name, "error": repr(exc)})
        try:
            sa = {n: identity((SOURCE/n).read_bytes()) for n in source_before}
            ia = {n: identity(Path(BINDING["inputs"][n]["path"]).read_bytes()) for n in input_before}
            save("SOURCE_AFTER.json", sa)
            save("INPUT_AFTER.json", ia)
            check("own source and all saved inputs unchanged", sa == source_before and ia == input_before)
        except BaseException as exc:
            finalization_errors.append({"stage": "unchanged originals", "error": repr(exc)})
        save("CHECKS.json", CHECKS)
        if result is not None and error is None and not finalization_errors:
            result["checks_passed"] = len(CHECKS)
            save("RESULT.json", result)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process = {"passed": result is not None and error is None and not finalization_errors, "error": error, "finalization_errors": finalization_errors, "wall_seconds": time.monotonic()-START, "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime, "max_rss_kib": usage.ru_maxrss, "new_scientific_calls": 0, "floating_exp_log_calls": 0}
        save("PROCESS.json", process)
        files = {p.relative_to(OUT).as_posix(): identity(p.read_bytes()) for p in sorted(OUT.rglob("*")) if p.is_file()}
        save("FILE_MANIFEST.json", {"files": files, "inventory_errors": []})
        print(json.dumps({"passed": process["passed"], "checks": len(CHECKS), "result": str(OUT/"RESULT.json") if process["passed"] else None, "error": error}, sort_keys=True), flush=True)
    return 0 if process["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
