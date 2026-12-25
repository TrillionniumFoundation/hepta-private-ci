"""Exact arithmetic comparison of every retained native output; no solver/model."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rational_bits(text):
    if len(text) != 16:
        raise ValueError("expected sixteen hex characters")
    value = struct.unpack(">d", bytes.fromhex(text))[0]
    if not math.isfinite(value):
        raise ValueError("nonfinite FP64")
    return Fraction(value)


def record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "approximate": float(value)}


def main(evidence, destination):
    start = time.perf_counter()
    manifest = read(evidence / "FILES.json")
    for row in manifest["files"]:
        raw = (evidence / row["path"]).read_bytes()
        if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
            raise ValueError("evidence changed: " + row["path"])
    protocol = read(evidence / "inputs/PROTOCOL.json")
    suite = read(evidence / "RESULT.json")
    if not suite["passed"] or suite["actual_forward_evaluations"] != 32 or suite["actual_cold_processes"] != 10:
        raise ValueError("expected complete frozen native suite")
    u, eta = Fraction(1, 2**53), Fraction(1, 2**1075)
    rows, refusals = [], []
    for case in protocol["requests"]:
        request_raw = (evidence / "inputs" / case["path"]).read_bytes()
        if sha(request_raw) != case["sha256"]:
            raise ValueError("frozen request changed")
        request = json.loads(request_raw)
        output_raw = (evidence / "outputs" / case["path"]).read_bytes()
        output = json.loads(output_raw)
        if output["input_sha256"] != case["sha256"] or output["accepted"] != case["expected_accept"]:
            raise ValueError("native output identity/acceptance mismatch")
        if not case["expected_accept"]:
            if output["error"] != case["expected_error"] or output["forward_evaluations"] != 0:
                raise ValueError("wrong cross-version rejection")
            refusals.append({"case": case["path"], "error": output["error"], "native_output_sha256": sha(output_raw)})
            continue
        artifact = json.loads(request["artifact_utf8"])
        contract = json.loads(request["contract_utf8"])
        features = json.loads(contract["feature_source_utf8"])
        scope = request["scope"]
        if sha(request["artifact_utf8"].encode()) != scope["artifact"] or sha(request["contract_utf8"].encode()) != scope["contract"]:
            raise ValueError("outer native pins mismatch")
        if sha(contract["feature_source_utf8"].encode()) != scope["feature_source"]:
            raise ValueError("wrong feature reference")
        if sha(contract["candidate_source_utf8"].encode()) != scope["candidate_source"]:
            raise ValueError("wrong original proposal source")
        weights = [rational_bits(f"{x:016x}") for x in artifact["readout"]["weight"]["bits"]]
        bias = rational_bits(f"{artifact['readout']['bias']['bits'][0]:016x}")
        if len(weights) != 7 or len(features["rows"]) != 4 or len(output["rows"]) != 4 or output["deny_all"] is not True:
            raise ValueError("unexpected actual feature/head/output geometry")
        for row, native in zip(features["rows"], output["rows"], strict=True):
            if row["row_id"] != native["row_id"]:
                raise ValueError("row mapping changed")
            x = [rational_bits(value) for value in row["features_bits_hex"]]
            terms = [w * value for w, value in zip(weights, x, strict=True)]
            exact = bias + sum(terms, Fraction())
            observed = rational_bits(native["value_bits_hex"])
            if struct.pack(">d", native["value"]).hex() != native["value_bits_hex"]:
                raise ValueError("native decimal/bits mismatch")
            magnitude = abs(bias) + sum(map(abs, terms), Fraction())
            bound = (14 * u * magnitude + 14 * eta) / (1 - 14 * u)
            error = abs(observed - exact)
            rows.append({"case": case["path"], "row_id": row["row_id"], "candidate": case["candidate"],
                         "feature_domain": case["feature_domain"], "native_output_bits_hex": native["value_bits_hex"],
                         "native_output_sha256": sha(output_raw), "exact_affine_output": record(exact),
                         "absolute_error": record(error), "absolute_bound": record(bound),
                         "error_to_bound": record(error / bound), "passed": error <= bound})
    if len(rows) != 32 or len(refusals) != 2:
        raise ValueError("incomplete frozen suite coverage")
    passed = all(row["passed"] for row in rows)
    result = {"schema": "hepta.hcsn-native-forward-dyadic-result.v2", "passed": passed,
              "rows_checked": len(rows), "refusals_checked": len(refusals), "rows": rows, "refusals": refusals,
              "maximum_absolute_error": max(row["absolute_error"]["approximate"] for row in rows),
              "maximum_error_to_bound": max(row["error_to_bound"]["approximate"] for row in rows),
              "native_evidence_manifest_sha256": sha((evidence / "FILES.json").read_bytes()),
              "execution_protocol_sha256": sha((evidence / "inputs/PROTOCOL.json").read_bytes()),
              "reviewer_source_sha256": sha(Path(__file__).read_bytes()), "elapsed_seconds": time.perf_counter() - start,
              "new_flow_calls": 0, "new_native_forward_calls": 0, "new_solver_calls": 0, "new_task_episodes": 0,
              "producer_equivalence_gate": "FAILED remains unchanged", "source_authentication_claimed": False,
              "scope": "exact actual bits, each candidate evaluated within its separately named recorded feature domain"}
    destination.mkdir(exist_ok=False)
    with (destination / "RESULT.json").open("x") as out:
        json.dump(result, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "refusals")}, sort_keys=True))
    if not passed:
        raise RuntimeError("an actual native output exceeded the frozen rounding bound")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    main(args.evidence, args.destination)
