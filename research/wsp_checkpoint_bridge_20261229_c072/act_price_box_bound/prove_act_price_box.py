"""Exact real-GELU margin and parent-ball exclusion bounds; no model forwards."""
import argparse
import decimal
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import time
import types
import zipfile


def frozen_sources(args):
    raw = args.protocol.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise ValueError("PROTOCOL_SHA_OR_SIZE")
    protocol = json.loads(raw)
    root = Path(__file__).resolve().parent
    checked = {}
    for name, expected in protocol["sources"].items():
        source = (root/name).read_bytes()
        if len(source) > 65536 or hashlib.sha256(source).hexdigest() != expected:
            raise ValueError("FROZEN_SOURCE_SHA_OR_SIZE")
        checked[name] = source
    helper = types.ModuleType("act_box_common")
    exec(compile(checked["act_box_common.py"], str(root/"act_box_common.py"), "exec"), helper.__dict__)
    return protocol, helper


def dyadic_record(integer, scale):
    if integer:
        shift = min(scale, (abs(integer) & -abs(integer)).bit_length()-1)
        numerator, power = integer >> shift, scale-shift
    else:
        numerator, power = 0, 0
    with decimal.localcontext() as context:
        context.prec = max(40, len(str(abs(numerator)))+power+2)
        exact = decimal.Decimal(numerator)/decimal.Decimal(1 << power)
        context.prec, context.rounding = 40, decimal.ROUND_FLOOR
        lower_display = str(+exact)
    return {"numerator": str(numerator), "denominator_power_of_two": power,
            "strictly_positive": integer > 0, "decimal_display_rounded_down": lower_display}


def load_packet(args, p, c):
    receipt = c.parsed(c.read_bound(args.export_receipt, args.export_receipt_sha256, 65536))
    c.need(receipt["status"] == "PASS_PRIVATE_ACT_EXPORT_ONLY"
           and receipt["protocol_sha256"] == args.protocol_sha256, "FROZEN_EXPORT_RECEIPT")
    raw = c.read_bound(args.packet, receipt["private_packet_sha256"], 1048576)
    specs = {**p["base_tensors"], **p["child_tensors"]}
    expected_names = {"PRIVATE_MANIFEST.json", *p["packet_sources"]}
    expected_names.update("tensors/"+name+".bin" for name in specs)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        c.need(set(c.zip_inventory(archive, 11, 1048576, 524288)) == expected_names, "EXACT_PACKET_MEMBERS")
        mraw = archive.read("PRIVATE_MANIFEST.json")
        c.need(c.sha(mraw) == receipt["private_manifest_sha256"], "PRIVATE_MANIFEST_SHA")
        manifest = c.parsed(mraw)
        c.need(manifest["pins"] == p["pins"] and manifest["protocol_sha256"] == args.protocol_sha256,
               "PRIVATE_MANIFEST_BINDING")
        c.need(manifest["parent_ACT_adapter_absent"] is True and manifest["child_ACT_columns"] == [0, 64]
               and manifest["child_ACT_scale"] == "exactly one; no extra scale", "ACT_ROLE_CONTRACT")
        for target, source in p["packet_sources"].items():
            c.need(c.sha(archive.read(target)) == p["payload_members"][source], "ORIGINAL_ACT_SOURCE_SHA")
        tensors = {}
        c.need(set(manifest["tensors"]) == set(specs), "EXACT_TENSOR_SET")
        for name, spec in specs.items():
            record = manifest["tensors"][name]
            c.need(record == receipt["tensor_records"][name] and record["dtype"] == spec["dtype"]
                   and record["shape"] == spec["shape"] and record["member"] == "tensors/"+name+".bin",
                   "TENSOR_MANIFEST_BINDING")
            data = archive.read(record["member"])
            c.need(len(data) == record["bytes"] and c.sha(data) == record["sha256"], "ACT_TENSOR_SHA")
            tensors[name] = c.decode_exact(data, record["dtype"])
    return tensors, receipt


def load_states(args, p, c):
    c.need([(v["measurement_index"], v["order_index"]) for v in p["states"]]
           == [(0, 0), (0, 1), (15, 0), (15, 1), (31, 0), (31, 1)], "FIXED_SIX_STATE_ORDER")
    result = c.parsed(c.read_bound(args.prior_result, p["pins"]["full_forward_result"], 262144))
    c.need(result["status"] == "PASS_FIXED_SCIENTIFIC_MATRIX"
           and result["private_fresh_output"]["sha256"] == p["pins"]["fresh_npz"], "ORIGINAL_FORWARD_RESULT")
    raw = c.read_bound(args.fresh_npz, p["pins"]["fresh_npz"], 1048576)
    records = {(r["measurement_index"], r["order_index"]): r for r in result["records"]
               if r["configuration"] == "child"}
    c.need(len(records) == 6, "SIX_ORIGINAL_CHILD_RECORDS")
    states = []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        c.zip_inventory(archive, 132, 2097152, 65536)
        for spec in p["states"]:
            key = spec["measurement_index"], spec["order_index"]
            r = records[key]
            c.need(r["act_input_sha256"] == spec["act_input_sha256"]
                   and r["pooled_sha256"] == spec["pooled_sha256"], "FROZEN_STATE_IDENTITY")
            data = c.npy_f32(archive.read(spec["npz_member"]), [1, 772])
            c.need(c.tensor_hash(data, [1, 772]) == spec["act_input_sha256"]
                   and c.tensor_hash(data[:3072], [1, 768]) == spec["pooled_sha256"], "ACT_INPUT_RAW_IDENTITY")
            c.need(struct.pack("<4f", *r["actual_native_ACT_scalars"]) == data[-16:]
                   and data[-4:].hex() == p["fixed_s4_f32_little_endian_hex"], "SAVED_SCALAR_IDENTITY")
            numbers = c.decode_exact(data, "F32")
            c.need(all(0 <= v <= (1 << c.Q) for v in numbers[-4:]), "SAVED_STATISTIC_DOMAIN")
            states.append((spec, numbers[:768], numbers[-1]))
    c.need(len(states) == 6, "EXACT_SIX_STATE_COUNT")
    return states


def budget_record(spec, margin, norm_squared, hidden_squared, stop, c):
    q = c.Q
    left = 40000*margin*margin
    right = (2*norm_squared*hidden_squared) << (2*q)
    excluded = margin > 0 and left > right
    return {"measurement_index": spec["measurement_index"], "order_index": spec["order_index"],
            "parent_reference": True, "support": "first64" if stop == 64 else "all256",
            "affected_rows": [0, 1], "column_stop_exclusive": stop, "rank_constraint_relaxed": True,
            "global_constraint_ignored": True, "radius_relative_to_parent": "1/200",
            "parent_margin_numerator_at_common_scale": str(margin), "margin_scale": 4*q,
            "parent_W2_norm_squared": dyadic_record(norm_squared, 2*q),
            "hidden_abs_upper_squared_sum": dyadic_record(hidden_squared, 4*q),
            "integer_left_40000_M_squared": str(left),
            "integer_right_2_N_H_shift_2Q": str(right),
            "strict_margin_sign_positive": margin > 0, "strict_squared_comparison": left > right,
            "classification": "NO_ACT_FLIP_IN_DECLARED_REAL_BALL" if excluded else "BOUND_INCONCLUSIVE"}


def exact_bounds(tensors, states, c, output, records, budget_records):
    q = c.Q
    first = tensors["act_head.0.weight"]
    first_bias = tensors["act_head.0.bias"]
    last = tensors["act_head.2.weight"]
    last_bias = tensors["act_head.2.bias"]
    a, b = tensors["model.act_head.2.A"], tensors["model.act_head.2.B"]
    c.need(len(first) == 256*772 and len(first_bias) == 256 and len(last) == 512
           and len(last_bias) == 2 and len(a) == 64 and len(b) == 2, "EXACT_ACT_DIMENSIONS")
    parent = [value << q for value in last]
    child = parent.copy()
    for row in range(2):
        for column in range(64):
            child[row*256+column] += b[row]*a[column]
    differences = {"parent": [parent[i]-parent[256+i] for i in range(256)],
                   "child": [child[i]-child[256+i] for i in range(256)]}
    bias = (last_bias[0]-last_bias[1]) << (3*q)
    norm_squared = sum(value*value for value in last)
    c.need(norm_squared > 0, "POSITIVE_PARENT_ACT_NORM")
    half = 1 << (2*q-1)
    witnesses = []
    for spec, pooled, fixed_s4 in states:
        intervals = []
        for unit in range(256):
            row = first[unit*772:(unit+1)*772]
            offset = sum(w*h for w, h in zip(row[:768], pooled))
            offset += (first_bias[unit] << q)+row[771]*fixed_s4
            low = offset+(sum(min(v, 0) for v in row[768:771]) << q)
            high = offset+(sum(max(v, 0) for v in row[768:771]) << q)
            c.need(low <= high, "EXACT_INTERVAL_ORDER")
            intervals.append((low, high))
        hidden_abs = [max(abs(max(low, 0)-half), max(high, 0)) for low, high in intervals]
        witness = {"state": spec, "interval_scale": 2*q,
                   "lower_numerators": [str(v[0]) for v in intervals],
                   "upper_numerators": [str(v[1]) for v in intervals],
                   "hidden_abs_upper_numerators": [str(v) for v in hidden_abs], "bounds": {}}
        margins = {}
        for role in ("parent", "child"):
            bound = bias
            for coefficient, (low, high) in zip(differences[role], intervals):
                bound += coefficient*(max(low, 0)-half if coefficient >= 0 else max(high, 0))
            margins[role] = bound
            record = {"measurement_index": spec["measurement_index"], "order_index": spec["order_index"],
                      "ACT_role": role, "pooled_sha256": spec["pooled_sha256"],
                      "act_input_sha256": spec["act_input_sha256"],
                      "exact_margin_lower_bound": dyadic_record(bound, 4*q),
                      "classification": "ALL_BOX_POINTS_ACT" if bound > 0 else "BOUND_INCONCLUSIVE"}
            records.append(record)
            c.need(len(records) <= 12, "TWELVE_FIXED_MARGIN_CAP")
            witness["bounds"][role] = str(bound)
            with (output/"PROGRESS.public.ndjson").open("ab") as stream:
                stream.write(c.canonical({"kind": "fixed_ACT_margin", "completed": len(records), **record})+b"\n")
        for stop in (64, 256):
            hidden_squared = sum(value*value for value in hidden_abs[:stop])
            record = budget_record(spec, margins["parent"], norm_squared, hidden_squared, stop, c)
            budget_records.append(record)
            c.need(len(budget_records) <= 12, "TWELVE_PARENT_BUDGET_CAP")
            with (output/"PROGRESS.public.ndjson").open("ab") as stream:
                stream.write(c.canonical({"kind": "parent_ACT_budget", "completed": len(budget_records), **record})+b"\n")
        witnesses.append(witness)
    return {"coefficient_scale": 2*q, "bias_scale": 4*q,
            "margin_bias_numerator": str(bias), "parent_norm_squared_numerator": str(norm_squared),
            "parent_norm_squared_scale": 2*q,
            "coefficients": {role: [str(x) for x in values] for role, values in differences.items()},
            "states": witnesses}


def main():
    parser = argparse.ArgumentParser()
    for name in ("protocol", "packet", "export-receipt", "prior-result", "fresh-npz", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--export-receipt-sha256", required=True)
    args = parser.parse_args()
    p, c = frozen_sources(args)
    os.umask(0o077)
    args.output.mkdir(mode=0o700, exist_ok=False)
    started, cpu_start = time.monotonic(), time.process_time()
    records, budget_records = [], []
    result = {"schema": "hepta.act-price-box.exact-real-bound.v1", "protocol_sha256": args.protocol_sha256,
              "sources": p["sources"], "pins": p["pins"], "encoder_forwards": 0, "ACT_module_forwards": 0,
              "PRICE_forwards": 0, "training_steps": 0, "new_candidates": 0, "new_market_observations": 0,
              "native_F32_universal_claim": False, "ACT_label_or_trade_permission_claim": False,
              "claim_domain": "Exact real GELU; six fixed saved pooled states and fixed s4; s1,s2,s3 in [0,1]^3.",
              "budget_domain": "Parent-centered effective ACT W2 Frobenius real ball of relative radius 1/200; fixed W0 and biases; first64/all256 columns; rank/global constraints relaxed."}
    try:
        c.isolated_process()
        c.need(list(sys.version_info[:3]) == p["runtime"]["python_version"], "PYTHON_VERSION_PIN")
        c.need(p["integer_scale_Q"] == 149 and p["budget_checks"]["radius_denominator"] == 200
               and p["budget_checks"]["column_stops"] == [64, 256], "FIXED_MATHEMATICAL_FAMILY")
        tensors, receipt = load_packet(args, p, c)
        states = load_states(args, p, c)
        witness = exact_bounds(tensors, states, c, args.output, records, budget_records)
        c.need(len(records) == 12 and len(budget_records) == 12, "COMPLETE_FIXED_BOUND_MATRIX")
        c.write_json(args.output/"PRIVATE_INTEGER_WITNESS.json", witness)
        witness_raw = (args.output/"PRIVATE_INTEGER_WITNESS.json").read_bytes()
        c.need(len(witness_raw) <= 2097152, "PRIVATE_WITNESS_SIZE_CAP")
        positive = sum(r["exact_margin_lower_bound"]["strictly_positive"] for r in records)
        exclusions = sum(r["classification"] == "NO_ACT_FLIP_IN_DECLARED_REAL_BALL" for r in budget_records)
        result.update(status="COMPLETED_FIXED_24_ANALYTIC_CHECKS", positive_fixed_ACT_bounds=positive,
                      parent_budget_exclusions=exclusions, completed_fixed_ACT_bounds=12, completed_budget_checks=12,
                      preactivation_intervals=1536, exact_pool_dot_products=1536, child_BA_products=128,
                      private_packet_sha256=receipt["private_packet_sha256"],
                      private_integer_witness={"bytes": len(witness_raw), "sha256": c.sha(witness_raw)},
                      cgroup=c.resources(), python=sys.version)
    except Exception as exc:
        result.update(status="FAILED_BOUND_STAGE_RETAINED", completed_fixed_ACT_bounds=len(records),
                      completed_budget_checks=len(budget_records), error_type=type(exc).__name__, error=str(exc))
    result.update(fixed_ACT_records=records, budget_records=budget_records,
                  wall_seconds=time.monotonic()-started, CPU_seconds=time.process_time()-cpu_start)
    c.write_json(args.output/"RESULT.public.json", result)
    print(json.dumps({"status": result["status"], "completed_fixed_ACT_bounds": len(records),
                      "completed_budget_checks": len(budget_records),
                      "result_sha256": c.sha((args.output/"RESULT.public.json").read_bytes())}, sort_keys=True))
    return 1 if result["status"] == "FAILED_BOUND_STAGE_RETAINED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
