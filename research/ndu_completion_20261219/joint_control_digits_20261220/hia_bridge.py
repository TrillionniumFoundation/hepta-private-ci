"""Replay observed greedy actor choices through the retained HIA selector."""
import argparse
import ctypes
import hashlib
import json
import math
from pathlib import Path

ELF_SHA256 = "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206"
SCALE, TOTAL, BASE, ACTOR, TEXT, IMAGE = 65536, 18000, 5792, 1536, 3200, 4928


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, image = args.exports.resolve(), args.image.resolve()
    if args.output.exists():
        raise FileExistsError(args.output)
    image_digest = sha(image.read_bytes())
    if image_digest != ELF_SHA256:
        raise ValueError("Retained ELF digest mismatch")
    states, sources, cases = [], [], 0
    for trace_path in sorted(root.rglob("traces.jsonl")):
        if not trace_path.resolve().is_relative_to(root):
            raise ValueError("Trace path resolves outside exports")
        manifest_bytes = (trace_path.parent / "manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        payload = trace_path.read_bytes()
        expected = manifest["files"]["traces.jsonl"]
        digest = sha(payload)
        if expected["sha256"] != digest or expected["bytes"] != len(payload):
            raise ValueError(f"Trace integrity mismatch: {trace_path}")
        relative = str(trace_path.relative_to(root))
        sources.append({"trace": relative, "traces_sha256": digest, "bytes": len(payload),
                        "manifest_sha256": sha(manifest_bytes),
                        "checkpoint_sha256": manifest.get("checkpoint_sha256"),
                        "training_seed": manifest.get("training_seed"),
                        "input_count": manifest.get("input_count")})
        for line_number, line in enumerate(payload.decode("utf-8").splitlines(), 1):
            if not line.strip():
                continue
            record = json.loads(line)
            if record["mode"] != "greedy_actor":
                continue
            cases += 1
            used, spent, ended = [False, False], BASE, False
            if not record["trace"]:
                raise ValueError("Empty greedy trace")
            for event_index, event in enumerate(record["trace"]):
                if ended or event["spent_before"] != spent:
                    raise ValueError("Truncated or inconsistent execution ledger")
                budget = TOTAL - spent - ACTOR
                costs = [0, TEXT + (0 if used[1] else ACTOR),
                         IMAGE + (0 if used[0] else ACTOR), 0]
                legal = [True, not used[0] and costs[1] <= budget,
                         not used[1] and costs[2] <= budget]
                if budget < 0 or event["legal"] != legal:
                    raise ValueError("Recorded legal menu disagrees with independent budget")
                action = event["action"]
                if type(action) is not int or action not in range(3) or not legal[action]:
                    raise ValueError("Recorded action is infeasible")
                probabilities = event["probabilities"]
                if (len(probabilities) != 3
                    or any(type(p) not in (int, float) or not math.isfinite(p)
                           or not 0 <= p <= 1 for p in probabilities)
                    or abs(sum(probabilities) - 1) > 1e-5
                    or any(probabilities[i] != 0 for i in range(3) if not legal[i])):
                    raise ValueError("Invalid actor probabilities")
                token = event["token"]
                if type(token) is not int or token not in range(10):
                    raise ValueError("Invalid observed digit token")
                indices = [i for i in range(3) if legal[i]]
                quantized = [math.floor(p * SCALE) for p in probabilities] + [0]
                packed = [(quantized[i] << 32) | costs[i] for i in range(4)]
                float_best = max(indices, key=lambda i: probabilities[i])
                integer_best = max(indices, key=lambda i: quantized[i])
                ordered = sorted((probabilities[i] for i in indices), reverse=True)
                gap = ordered[0] - ordered[1] if len(ordered) > 1 else None
                errors = [quantized[i] / SCALE - probabilities[i] for i in range(3)]
                states.append({"trace": relative, "line": line_number, "id": record["id"],
                               "seed": record.get("seed"), "event": event_index, "token": token,
                               "used_before": list(used), "spent_before": spent,
                               "budget_after_actor": budget, "legal": legal,
                               "mask": sum(1 << i for i in indices), "reserved_costs": costs,
                               "probabilities": probabilities, "quantized_scores": quantized,
                               "packed_u64_decimal": [str(word) for word in packed],
                               "quantization_error": errors,
                               "max_abs_quantization_error": max(abs(e) for e in errors),
                               "float_argmax": float_best, "integer_argmax": integer_best,
                               "recorded_action": action, "float_gap": gap,
                               "float_tie": len([i for i in indices
                                                if probabilities[i] == probabilities[float_best]]) > 1,
                               "integer_tie": len([i for i in indices
                                                  if quantized[i] == quantized[integer_best]]) > 1,
                               "gap_gt_two_lsb": None if gap is None else gap > 2 / SCALE,
                               "margin_guaranteed": gap is None or gap > 2 / SCALE})
                spent += ACTOR + (0, TEXT, IMAGE)[action]
                if action:
                    used[action - 1] = True
                ended = action == 0 or all(used)
            if not ended:
                raise ValueError("Greedy trace ends before STOP or both refiners")
    if not states:
        raise ValueError("No observed greedy actor states")
    report = {"schema": "hepta.ndu.digits.hia-greedy-replay.v1",
              "source_sha256": sha(Path(__file__).read_bytes()),
              "elf_sha256": image_digest, "sources": sources, "greedy_cases": cases,
              "expected_states": len(states), "native_calls": 0, "rows": [],
              "scope": "Learned actor argmax only; not globally optimal continuation Q",
              "limitations": ["No equivalence to the stochastic actor policy",
                              "No inference speed or training acceleration conclusion",
                              "Only the three-action probability ranking uses retained HIA code"],
              "passed": False}
    with args.output.open("x", encoding="utf-8") as output:
        try:
            library = ctypes.CDLL(str(image))
            choose = library.choose
            choose.argtypes = [ctypes.c_uint32, ctypes.c_uint8] + [ctypes.c_uint64] * 4
            choose.restype = ctypes.c_uint32
            for state in states:
                words = [int(word) for word in state["packed_u64_decimal"]]
                report["native_calls"] += 1
                native = int(choose(state["budget_after_actor"], state["mask"], *words))
                state["native_action"] = native
                state["matches_integer_reference"] = native == state["integer_argmax"]
                state["matches_float_argmax"] = native == state["float_argmax"]
                state["record_matches_float_argmax"] = state["recorded_action"] == state["float_argmax"]
                state["margin_violation"] = state["margin_guaranteed"] and not state["matches_float_argmax"]
                report["rows"].append(state)
            fields = ("matches_integer_reference", "matches_float_argmax", "record_matches_float_argmax")
            report["mismatch_counts"] = {key: sum(not row[key] for row in report["rows"])
                                        for key in fields}
            report["margin_violations"] = sum(row["margin_violation"] for row in report["rows"])
            report["integer_ties"] = sum(row["integer_tie"] for row in report["rows"])
            report["float_ties"] = sum(row["float_tie"] for row in report["rows"])
            report["passed"] = not any(report["mismatch_counts"].values())
        except Exception as exc:
            report["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            json.dump(report, output, indent=2, sort_keys=True, allow_nan=False)
            output.write("\n")
            output.flush()
    print(json.dumps({"output": str(args.output), "passed": report["passed"],
                      "native_calls": report["native_calls"],
                      "expected_states": report["expected_states"]}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
