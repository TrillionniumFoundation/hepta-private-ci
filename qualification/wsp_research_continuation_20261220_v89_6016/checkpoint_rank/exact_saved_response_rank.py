#!/usr/bin/env python3
"""One fixed four-column rank diagnosis on already saved F32 inputs.

No numerical library, model import, search, fitting, parameter write, or network.
All arithmetic below describes real values represented by F32 storage words,
not the two rounded matrix products in the deployed implementation.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
from fractions import Fraction


def canonical(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def finite_f32_integer(word):
    sign = -1 if word >> 31 else 1
    exponent = (word >> 23) & 255
    mantissa = word & ((1 << 23) - 1)
    need(exponent != 255, "NONFINITE_F32")
    return sign * (mantissa if exponent == 0 else ((1 << 23) + mantissa) << (exponent - 1))


def words(data):
    need(len(data) % 4 == 0, "F32_ALIGNMENT")
    return [finite_f32_integer(w[0]) for w in struct.iter_unpack("<I", data)]


def safetensor(data):
    need(len(data) >= 8, "SAFETENSORS_HEADER")
    n = struct.unpack_from("<Q", data)[0]
    need(2 <= n <= len(data) - 8, "SAFETENSORS_HEADER_LENGTH")
    header = json.loads(data[8:8+n])
    names = [k for k in header if k != "__metadata__"]
    spans, result = [], {}
    for name in names:
        item = header[name]
        need(item["dtype"] == "F32", "EXPECTED_F32")
        lo, hi = item["data_offsets"]
        need(type(lo) is int and type(hi) is int and 0 <= lo <= hi <= len(data)-8-n, "TENSOR_BOUNDS")
        need(hi-lo == 4*math.prod(item["shape"]), "TENSOR_SHAPE")
        spans.append((lo, hi))
        result[name] = {"shape": item["shape"], "data": data[8+n+lo:8+n+hi]}
    spans.sort()
    need(spans and spans[0][0] == 0 and spans[-1][1] == len(data)-8-n, "TENSOR_COVERAGE")
    need(all(a[1] == b[0] for a, b in zip(spans, spans[1:])), "TENSOR_GAP_OR_OVERLAP")
    return result


def matrix(tensors, name, shape):
    item = tensors[name]
    need(item["shape"] == shape, "FACTOR_SHAPE")
    flat = words(item["data"])
    return [flat[r*shape[1]:(r+1)*shape[1]] for r in range(shape[0])]


def determinant(a):
    n = len(a)
    need(n in (2, 4) and all(len(row) == n for row in a), "SMALL_SQUARE_MATRIX")
    total = 0
    for perm in itertools.permutations(range(n)):
        inversions = sum(perm[i] > perm[j] for i in range(n) for j in range(i+1, n))
        total += (-1 if inversions % 2 else 1) * math.prod(a[i][perm[i]] for i in range(n))
    return total


def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_float": float(value)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    cpu0, wall0 = time.process_time(), time.perf_counter()
    protocol_bytes = Path(args.protocol).read_bytes()
    protocol = json.loads(protocol_bytes)
    need(protocol["schema"] == "wsp.saved-four-column-rank.protocol.v1", "PROTOCOL_SCHEMA")
    need(sha(Path(__file__).read_bytes()) == protocol["worker_sha256"], "WORKER_CHANGED")
    need(protocol["selected_columns"] == [{"group":"ACT", "sample":32, "marker":0},
        {"group":"ACT", "sample":32, "marker":1},
        {"group":"PRICE", "sample":0, "marker":0},
        {"group":"PRICE", "sample":0, "marker":1}], "FIXED_COLUMN_SELECTION")
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (128*1024*1024, 128*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024*1024, 1024*1024))
    signal.alarm(10)
    root, output = Path(args.input_root).resolve(), Path(args.output)
    need(not output.exists(), "OUTPUT_ALREADY_EXISTS")
    inputs = {}
    for name, pin in protocol["inputs"].items():
        need(Path(name).name == name, "INPUT_BASENAME")
        path = root / name
        need(not path.is_symlink(), "INPUT_SYMLINK")
        data = path.read_bytes()
        need(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "INPUT_CHANGED:"+name)
        inputs[name] = data
    packed = inputs["SCORER1_72_ORIGINAL.f32le"]
    worklist = json.loads(inputs["tap_worklist.json"])
    need(len(worklist) == 72 and len(packed) == 72*7*768*4, "CAPTURE_LAYOUT")
    for ordinal, row in enumerate(worklist):
        need(row["ordinal"] == ordinal, "CAPTURE_ORDINAL")
        need(row["group"] == ("PRICE_train32" if ordinal < 32 else "ACT_protection40"), "CAPTURE_GROUP")
        tap = row["taps"]["scorer1_input"]
        data = packed[ordinal*21504:(ordinal+1)*21504]
        need(tap["shape"] == [1,7,768] and tap["bytes"] == len(data) and tap["sha256"] == sha(data), "CAPTURE_ROW_PIN")
    parent = safetensor(inputs["parent_adapter.safetensors"])
    current = safetensor(inputs["current_adapter.safetensors"])
    ap = matrix(parent, "model.scorer.1.A", [2,768])
    bp = matrix(parent, "model.scorer.1.B", [4,2])
    ac = matrix(current, "model.scorer.1.A", [2,768])
    bc = matrix(current, "model.scorer.1.B", [4,2])
    selected, column_records = [], []
    for spec in protocol["selected_columns"]:
        offset = (spec["sample"]*7+spec["marker"])*768*4
        raw = packed[offset:offset+768*4]
        selected.append(words(raw))
        column_records.append({**spec, "byte_offset":offset, "bytes":len(raw), "sha256":sha(raw),
                               "input_id":worklist[spec["sample"]]["input_id"],
                               "row_id":worklist[spec["sample"]]["row_id"]})
    p = [[sum(a*x for a,x in zip(arow, selected[j])) for j in (0,1)] for arow in ap]
    c = [[sum(a*x for a,x in zip(arow, selected[j])) for j in (2,3)] for arow in ac]
    bjoin = [bp[r]+bc[r] for r in range(4)]
    y = [[sum(bp[r][k]*p[k][j] for k in range(2)) if j < 2
          else sum(bc[r][k]*c[k][j-2] for k in range(2)) for j in range(4)] for r in range(4)]
    db, dp, dc, dy = map(determinant, (bjoin, p, c, y))
    need(dy == db*dp*dc, "DIRECT_FACTORED_DETERMINANT_DIFFER")
    norm_square_integer = sum(v*v for row in y for v in row)
    nonzero = dy != 0
    bound = Fraction(54*dy*dy, norm_square_integer**3 * (1 << (149*6))) if nonzero else Fraction(0)
    for name, data in inputs.items():
        need((root/name).read_bytes() == data, "INPUT_CHANGED_AFTER:"+name)
    result = {
        "schema":"wsp.saved-four-column-rank.result.v1",
        "status":"RANK_FOUR_EXACT_LAYER_TARGET" if nonzero else "FIXED_MINOR_ZERO_NO_CONCLUSION",
        "protocol_sha256":sha(protocol_bytes), "worker_sha256":protocol["worker_sha256"],
        "inputs":protocol["inputs"], "selected_columns":column_records,
        "integer_scale":"each original F32 value multiplied by 2^149",
        "parent_A_times_selected_ACT_integer":[[str(v) for v in row] for row in p],
        "current_A_times_selected_PRICE_integer":[[str(v) for v in row] for row in c],
        "B_parent_current_join_determinant_integer":str(db),
        "parent_ACT_2x2_determinant_integer":str(dp),
        "current_PRICE_2x2_determinant_integer":str(dc),
        "selected_target_integer":[[str(v) for v in row] for row in y],
        "selected_target_real_denominator":"2^447",
        "selected_target_determinant_integer":str(dy),
        "selected_target_determinant_denominator":"2^1788",
        "direct_equals_factored_determinant":True,
        "selected_target_squared_frobenius_norm_integer":str(norm_square_integer),
        "rank_at_least_four":nonzero,
        "rank_at_most_four_from_four_rows":True,
        "any_real_rank_at_most_three_exact_target_impossible":nonzero,
        "any_rank_two_selected_response_squared_frobenius_error_lower_bound":fraction_record(bound),
        "lower_bound_formula":"54 det(Y)^2 / ||Y||_F^6; exact rational, potentially very loose",
        "original_model_precision_claim":"none; real arithmetic of stored finite F32 values only",
        "full_model_quality_or_NDU_impossibility_claimed":False,
        "actual_deployed_profile_changed":False,
        "counts":{"input_files":len(inputs), "capture_rows_hash_verified":72,
                  "F32_words_numerically_decoded":6160, "length_768_target_dots":8,
                  "target_dot_integer_products":6144, "B_times_AX_integer_products":32,
                  "small_determinants":4, "selected_target_square_terms":16,
                  "new_activation_forwards":0, "model_forwards":0, "gradient_steps":0,
                  "candidate_constructions":0, "model_parameter_writes":0, "network_calls":0},
        "cpu_seconds_before_result_serialization":time.process_time()-cpu0,
        "wall_seconds_before_result_serialization":time.perf_counter()-wall0,
        "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "environment":{"python":sys.version, "executable":sys.executable, "pid":os.getpid()},
    }
    encoded = canonical(result)
    need(len(encoded) < 1024*1024, "OUTPUT_BUDGET")
    with output.open("xb") as handle:
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())
    signal.alarm(0)
    print(json.dumps({"status":result["status"],"result_bytes":len(encoded),"result_sha256":sha(encoded),
                      "rank_two_squared_error_lower_bound":float(bound),
                      "wall_seconds":result["wall_seconds_before_result_serialization"]}, sort_keys=True))


if __name__ == "__main__":
    main()
