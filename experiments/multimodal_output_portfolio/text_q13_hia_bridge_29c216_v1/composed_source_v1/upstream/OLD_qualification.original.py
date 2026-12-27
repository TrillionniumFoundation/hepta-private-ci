"""One fixed 752-class saved-input qualification, never a model/HIA runner."""
from pathlib import Path
import base64
import json
import struct
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from q13_io import Store, encoded, fraction_record, identity, load_json, package_inventory, read_regular
from q13_math import EXPORT, MOD, qualify_class, group_margins


def f64hex(x):
    if type(x) is not float:
        raise TypeError("original JSON float expected; integer coercion forbidden")
    raw = struct.pack("<d", x)
    if (int.from_bytes(raw, "little") >> 52) & 2047 == 2047:
        raise ValueError("nonfinite original JSON binary64 value")
    return raw.hex()


def split_words(h, n):
    if type(h) is not str or len(h) != n * 16 or bytes.fromhex(h).hex() != h:
        raise ValueError("complete canonical saved binary64 array")
    return [h[16*i:16*(i+1)] for i in range(n)]


def array_words(values, n):
    if type(values) is not list or len(values) != n:
        raise ValueError("fixed saved JSON array shape")
    return [f64hex(x) for x in values]


def admit_inputs(root, cache, progress):
    lock = load_json(read_regular(root / "contracts/INPUT_LOCK.json"))
    if lock["schema"] != "ndu.text-q13-hia.saved-input-lock.v1":
        raise ValueError("saved input lock schema")
    raw_by_name, pins, checks = {}, {}, {}
    progress["input_reads"] = []
    for row in lock["members"]:
        name = row["path"]
        raw = read_regular(root / name)
        pin = identity(raw)
        progress["input_reads"].append({"path": name, **pin})
        if name in raw_by_name:
            raise ValueError("duplicate fixed input member")
        raw_by_name[name], pins[name] = raw, pin
        checks["input_identity:" + name] = pin == {k: row[k] for k in ("bytes", "sha256")}
    # Identity failures stop before interpreting candidate words.
    if not all(checks.values()):
        return {"input_pins": pins, "checks": checks}
    def j(name):
        return load_json(raw_by_name[name])
    upstream = j("inputs/reference/FILE_MANIFEST.json")
    admission = j("inputs/reference_control/ROOT_ADMISSION.json")
    checks["upstream_actual_passed"] = admission["passed"] is True and admission["normal"]["exit_code"] == 0 and admission["normal"]["timed_out"] is False
    checks["upstream_reference_count_eight"] = admission["new_candidate_reference_calls"] == 8
    checks["upstream_manifest_pin"] = identity(raw_by_name["inputs/reference/FILE_MANIFEST.json"]) == admission["manifest"]
    checks["upstream_result_pin"] = identity(raw_by_name["inputs/reference/RESULT.json"]) == admission["result"]
    checks["upstream_member_list_equal"] = upstream["members"] == admission["full_members"]
    for member in upstream["members"]:
        name = "inputs/reference/" + member["path"]
        checks["upstream_member:" + member["path"]] = pins.get(name) == {k: member[k] for k in ("bytes", "sha256")}
    params = j("inputs/reference/PARAMETERS.json")
    checks["parameter_layout"] = params["shapes"] == {"T_weight": [4, 94, 16], "T_bias": [4, 94]} and params["words"] == 6392 and params["box"] == 4
    for role in ("T_weight", "T_bias"):
        checks["parameter_pin:" + role] = pins["inputs/reference/" + params[role]["path"]] == {k: params[role][k] for k in ("bytes", "sha256")}
    wraw, braw = raw_by_name["inputs/reference/T_weight.f64le"], raw_by_name["inputs/reference/T_bias.f64le"]
    checks["parameter_raw_lengths"] = len(wraw) == 4 * 94 * 16 * 8 and len(braw) == 4 * 94 * 8
    groups, raw_rows = {}, []
    for row in range(2):
        before = j("inputs/raw/RAW_before_%d.json" % row)
        after = j("inputs/raw/RAW_after_%d.json" % row)
        for key in ("packet_identity", "selected_positions", "labels", "features_words", "original_selected_words", "beta_word"):
            checks["same_original_input:%d:%s" % (row, key)] = before[key] == after[key]
        checks["raw_row_identity:%d" % row] = before["row"] == row == after["row"]
        fwords = split_words(before["features_words"], 16)
        hwords = split_words(before["original_selected_words"], 4 * 94)
        beta_word = split_words(before["beta_word"], 1)[0]
        checks["four_saved_slots:%d" % row] = len(before["labels"]) == 4 and len(before["selected_positions"]) == 4
        raw_rows.append({"row": row, "packet_identity": before["packet_identity"],
                         "positions": before["selected_positions"], "labels": before["labels"],
                         "feature_words": fwords, "beta_word": beta_word})
        for slot in range(4):
            stem = "inputs/reference/REF_%d_%d" % (slot, row)
            req, ret, saved_checks = j(stem + ".REQUEST.json"), j(stem + ".RETURN.json"), j(stem + ".CHECKS.json")
            if set(req) != {"row", "slot", "features", "head", "weights", "bias", "beta", "label", "position"}:
                raise ValueError("exact original reference request ABI")
            if set(ret) != {"affine", "counts_at_return", "output", "partial_sums", "predicted_ascii", "products", "progress", "scaled"}:
                raise ValueError("complete original successful reference return ABI")
            tag = "%d:%d" % (row, slot)
            checks["saved_scope:" + tag] = req["row"] == row and req["slot"] == slot and req["label"] == before["labels"][slot] and req["position"] == before["selected_positions"][slot]
            checks["saved_features:" + tag] = array_words(req["features"], 16) == fwords
            checks["saved_head:" + tag] = array_words(req["head"], 94) == hwords[94*slot:94*(slot+1)]
            checks["saved_beta:" + tag] = f64hex(req["beta"]) == beta_word
            checks["saved_check_scope:" + tag] = saved_checks["row"] == row and saved_checks["slot"] == slot and saved_checks["position"] == req["position"] and saved_checks["target"] == req["label"]
            checks["saved_full_return_pin:" + tag] = {k: saved_checks["retained_full_return"][k] for k in ("bytes", "sha256")} == pins[stem + ".RETURN.json"]
            if len(req["weights"]) != 94 or len(req["bias"]) != 94 or len(saved_checks["real_output_of_rounded_candidate"]) != 94 or len(saved_checks["F64_minus_real_output"]) != 94:
                raise ValueError("complete 94-class parameter/reference vectors")
            for field in ("affine", "output", "scaled"):
                array_words(ret[field], 94)
            for field in ("products", "partial_sums"):
                if len(ret[field]) != 94:
                    raise ValueError("complete per-class retained F64 intermediate vector")
                for xs in ret[field]:
                    array_words(xs, 16)
            requests = []
            for c in range(94):
                off = (slot * 94 + c) * 16 * 8
                ww = [wraw[off+8*k:off+8*(k+1)].hex() for k in range(16)]
                boff = (slot * 94 + c) * 8
                bw = braw[boff:boff+8].hex()
                checks["parameter_words:%s:%d" % (tag, c)] = array_words(req["weights"][c], 16) == ww and f64hex(req["bias"][c]) == bw
                requests.append({"row": row, "slot": slot, "ascii": c + 33, "position": req["position"],
                    "target": req["label"], "feature_words": fwords, "weight_words": ww,
                    "head_word": hwords[slot * 94 + c], "bias_word": bw, "beta_word": beta_word,
                    "saved_output_word": f64hex(ret["output"][c]),
                    "saved_exact_affine": fraction_record(saved_checks["real_output_of_rounded_candidate"][c]),
                    "saved_signed_residual": fraction_record(saved_checks["F64_minus_real_output"][c]),
                    "original_request": pins[stem + ".REQUEST.json"], "original_return": pins[stem + ".RETURN.json"],
                    "original_checks": pins[stem + ".CHECKS.json"]})
            groups[(row, slot)] = {"requests": requests, "label": req["label"], "position": req["position"],
                                   "saved_prediction": ret["predicted_ascii"]}
    cache.update({"groups": groups, "raw_rows": raw_rows, "input_pins": pins})
    return {"input_pins": pins, "upstream_root_admission": pins["inputs/reference_control/ROOT_ADMISSION.json"],
            "raw_rows": raw_rows, "fixed_groups": 8, "fixed_classes": 752,
            "upstream_predicted_correct_count_not_used_as_new_qualification": True,
            "checks": checks}


def make_workload(row, compact, progress):
    if len(compact) != 376:
        raise ValueError("one full saved row requires 4*94 cases")
    cases, mapping = [], []
    progress["cases"] = cases
    for i, c in enumerate(compact):
        args = c["arguments"]
        expected = c["expected_u64"]
        if any(type(x) is not int or not 0 <= x < MOD for x in args + [expected]):
            raise ValueError("exact integer workload ABI")
        cases.append({"function": EXPORT, "arguments": args,
                      "expected": {"status": "returned", "values": [expected]}})
        mapping.append({"case_index": i, "row": row, "slot": c["slot"], "ascii": c["ascii"],
                        "class_return": c["return"], "arguments_decimal_strings": [str(x) for x in args],
                        "expected_u64_decimal_string": str(expected), "expected_signed_i64": c["expected_i64"]})
    workload = {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0, "repetitions": 1, "cases": cases}
    raw = encoded(workload)
    transport = base64.b64encode(raw).decode("ascii")
    restored = load_json(raw)
    # Python int preserves the complete u64 decimal token. No JS Number path exists here.
    integer_types = all(type(x) is int for c in restored["cases"] for x in c["arguments"] + c["expected"]["values"])
    return {"row": row, "workload": workload, "workload_bytes": identity(raw), "mapping": mapping,
            "workload_base64": transport,
            "checks": {"workload_roundtrip_exact": restored == workload,
                       "base64_transport_roundtrip_exact": base64.b64decode(transport, validate=True) == raw,
                       "integer_tokens_remain_integers": integer_types,
                       "within_schema_512_case_limit": len(cases) == 376 <= 512,
                       "fixed_order_slot_then_ascii": [(x["slot"], x["ascii"]) for x in mapping] == [(s, c) for s in range(4) for c in range(33, 127)]}}


def main(root, out):
    root, out = Path(root).resolve(), Path(out).absolute()
    store = Store(out)
    error, status, groups_summary, workloads = None, "FAILED", [], []
    completed_classes = completed_groups = rounding_returns = opcode_returns = 0
    before = None
    try:
        store.save("REQUEST.json", {"schema": "ndu.text-q13-hia.qualification-request.v1",
                   "root": str(root), "fixed_classes": 752, "fixed_groups": 8, "competitors": 744,
                   "top_level_calls": 763, "rounding_returns": 26320, "local_core_opcode_returns": 130848,
                   "workloads": [376, 376], "model_codec_target_native_HIA_calls": 0,
                   "auto_retry": False, "scope": "new exact arithmetic on retained development words"})
        before = package_inventory(root)
        store.save("SOURCE_BEFORE.json", before)
        core = load_json(read_regular(root / "core/text_q13.core.json"))
        cache = {}
        admitted, _ = store.invoke("admit_saved_inputs", {"input_lock": identity(read_regular(root / "contracts/INPUT_LOCK.json"))},
                                    lambda p: admit_inputs(root, cache, p))
        for row in range(2):
            compact = []
            for slot in range(4):
                group = cache["groups"][(row, slot)]
                class_values, class_pins = [], []
                for req in group["requests"]:
                    value, pin = store.invoke("class_r%d_s%d_c%d" % (row, slot, req["ascii"]), req,
                                               lambda p, req=req: qualify_class(req, core, p))
                    completed_classes += 1
                    rounding_returns += value["rounding_return_count"]
                    opcode_returns += value["core_reference"]["opcode_count_including_call_sites"]
                    class_values.append(value)
                    class_pins.append(pin)
                    compact.append({"slot": slot, "ascii": req["ascii"], "arguments": value["arguments_u64"],
                                    "expected_u64": value["integer_reference"]["returned_u64"],
                                    "expected_i64": value["integer_reference"]["exact_q26_integer"], "return": pin})
                result, pin = store.invoke("margin_r%d_s%d" % (row, slot),
                    {"row": row, "slot": slot, "target": group["label"], "class_returns": class_pins},
                    lambda p: group_margins(row, slot, group["label"], group["position"], class_values, group["saved_prediction"], p))
                completed_groups += 1
                groups_summary.append({"row": row, "slot": slot, "target": group["label"], "return": pin,
                    "winner_saved_first_tie": result["winner_saved_first_tie"],
                    "winner_q13_signed_first_tie": result["winner_q13_signed_first_tie"],
                    "minimum_strict_margin_slack": min(x["strict_margin_slack"] for x in result["comparisons"]),
                    "all_93_strict_bridge_margins": result["checks"]["all_93_strict_bridge_margins"]})
                del class_values
            result, pin = store.invoke("workload_r%d" % row, {"row": row, "class_returns": [x["return"] for x in compact]},
                                       lambda p: make_workload(row, compact, p))
            wpin = store.save("WORKLOAD_ROW%d.v1.json" % row, result["workload"])
            bpin = store.save("WORKLOAD_ROW%d.v1.base64.txt" % row, result["workload_base64"].encode("ascii"), raw=True)
            mpin = store.save("WORKLOAD_ROW%d.MAP.json" % row, result["mapping"])
            workloads.append({"row": row, "workload": wpin, "base64_transport": bpin, "mapping": mpin, "complete_return": pin})
        counts = store.counts()
        completion_checks = {"classes": completed_classes == 752, "groups": completed_groups == 8,
                             "rounding_returns": rounding_returns == 26320, "opcode_returns": opcode_returns == 130848,
                             "requests": counts["requests"] == 763, "returns": counts["returns"] == 763,
                             "failed_calls": counts["failed_calls"] == 0, "failed_checks": counts["failed_checks"] == 0,
                             "workloads": len(workloads) == 2}
        store.save("COMPLETION_CHECKS.json", completion_checks)
        if not all(completion_checks.values()):
            raise ValueError("fixed whole-run count or integrity gate failed")
        after = package_inventory(root)
        store.save("SOURCE_AFTER.json", after)
        if after != before:
            raise ValueError("source/input bytes changed")
        status = "PASSED"
    except BaseException as e:
        error = {"type": type(e).__name__, "message": str(e), "traceback": traceback.format_exc(),
                 "last_call": store.last, "completed_classes": completed_classes, "completed_groups": completed_groups}
        store.save("FAILED_PREFIX.json", error, critical=True)
        if before is not None:
            try:
                store.save("SOURCE_AFTER_FAILURE.json", package_inventory(root), critical=True)
            except BaseException as late:
                store.save("SOURCE_AFTER_FAILURE_ERROR.json", {"type": type(late).__name__, "message": str(late)}, critical=True)
    result = {"schema": "ndu.text-q13-hia.qualification-result.v1", "status": status,
              "passed": status == "PASSED", "error": error, "source_before": before,
              "counts": store.counts(), "classes_completed": completed_classes,
              "groups_completed": completed_groups, "rounding_returns": rounding_returns,
              "local_core_opcode_returns": opcode_returns, "groups": groups_summary, "workloads": workloads,
              "HIA_candidate_imports": 0, "HIA_proofs": 0, "native_calls": 0,
              "model_calls": 0, "codec_calls": 0, "new_target_source_reads": 0,
              "hardware_or_loaded_execution_admission": False,
              "scope": "saved two-row four-slot arithmetic bridge only; fixed Core and original output epsilon"}
    store.save("RESULT.json", result, critical=True)
    store.save("FILE_MANIFEST.json", {"schema": "ndu.text-q13-hia.return-manifest.v1", "members": list(store.members)}, critical=True)
    print(json.dumps({"passed": result["passed"], "classes_completed": completed_classes,
                      "groups_completed": completed_groups, "counts": result["counts"],
                      "HIA_proofs": 0}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: qualification.py PACKAGE_ROOT NEW_OUTPUT_DIR")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
