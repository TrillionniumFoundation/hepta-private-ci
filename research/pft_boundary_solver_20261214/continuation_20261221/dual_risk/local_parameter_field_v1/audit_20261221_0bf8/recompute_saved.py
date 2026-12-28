"""Read-only audit of pinned, previously published PFT experiment records.

No model, native image, worker, training loop or original analyzer is executed.
The optional source bundle supports connector-materialized original UTF-8 bytes.
Without it, source files are read relative to the parent local field directory.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


PIN = "5a2bee2f68a8856541198d034a680ea313cf9aad"
EXPECTED = {
    "decentral_v1/INPUTS.json": "4143311add2d7c0fe5d2edc9bcb9421f1fb6853fb971b4ad51924c299e0189d8",
    "decentral_v1/run_v1/central/RESULTS.json": "491aaf8ff22833abfe2b093a923e70f787d7c2d97dd840a406a26f3e811065d1",
    "decentral_v1/run_v1/round_08.json": "30820a2a8f4c02a0e5f8caf58b0e0986dc596a1630c592e98bc5aa62e807cc21",
    "decentral_v1/run_v1/CONTROLLER_ACCOUNTING.json": "5c359d141b593404ec959b8ecadbf343b328023d5f8bc336c73d50c4bd26fcd8",
    "decentral_v1/run_v1/EXECUTION_RECEIPT.json": "150d9b8bef5cf45d8a5c663856996e245c595c9f3ab5a7c79006262c5ce83600",
    "online_commit_v1/run_v1/RESULTS.json": "503541b2835181888acbb9a5d70b566a4ff7aace6c51024c12716d3073839ca4",
    "native/prefilter_batch_v1/run_v1/RESULTS.json": "9dd077e2bc4c09cf81de8db7dd51afbd3e6e678d3afe773bc66413464276eaba",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--source-bundle", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "output already exists")
    bundled = None
    if args.source_bundle:
        bundle = json.loads(args.source_bundle.read_bytes())
        require(bundle["source_commit"] == PIN, "source bundle commit differs")
        bundled = {entry["path"]: entry["content"].encode("utf-8") for entry in bundle["sources"]}
        require(len(bundled) == len(bundle["sources"]), "duplicate bundled path")
    data = {}
    identities = []
    for path, expected in EXPECTED.items():
        raw = bundled[path] if bundled is not None else (args.source_root / path).read_bytes()
        observed = hashlib.sha256(raw).hexdigest()
        require(observed == expected, f"original byte identity differs: {path}")
        identities.append({"path": path, "bytes": len(raw), "sha256": observed})
        data[path] = json.loads(raw)

    inputs = data["decentral_v1/INPUTS.json"]
    central = data["decentral_v1/run_v1/central/RESULTS.json"]
    final = data["decentral_v1/run_v1/round_08.json"]
    accounting = data["decentral_v1/run_v1/CONTROLLER_ACCOUNTING.json"]
    receipt = data["decentral_v1/run_v1/EXECUTION_RECEIPT.json"]
    owners = [json.loads(raw) for raw in final["raw_outputs"]]
    requests = [json.loads(raw) for raw in final["raw_requests"]]
    require(len(owners) == len(requests) == 2, "two owner records required")
    require(all(p["completed"] and p["round"] == 8 for p in owners), "incomplete final owner")
    require(all(p["model_calls"] == p["third_panel_reads"] == p["actual_candidate_changes"] == 0 for p in owners), "unexpected scientific execution")
    cells = {row["id"]: row for row in inputs["cells"]}
    coefficients = {row["id"]: row for owner in owners for row in owner["coefficients"]}
    central_coefficients = {row["id"]: row for row in central["coefficients"]}
    require(sorted(cells) == sorted(coefficients) == sorted(central_coefficients) == list(range(33)), "incomplete coordinate coverage")
    require(sum(len(owner["coefficients"]) for owner in owners) == 33, "duplicate owner coordinate")
    require(all(coefficients[i]["a_hex"] == central_coefficients[i]["a_hex"] for i in cells), "coefficient bits differ from central")
    for i, (request, owner) in enumerate(zip(requests, owners)):
        require(request["owner"] == owner["owner"] == i, "owner mismatch")
        require(request["round"] == owner["round"] == 8, "round mismatch")
        require(request["lambda_hex"] == [owner["rows"][0][0]], "lambda mismatch")
        require(request["cells"] == [cells[j] for j in range(i, 33, 2)], "partition inputs differ")
    lambda_hex = owners[0]["rows"][0][0]
    require(all(owner["rows"][0][0] == lambda_hex for owner in owners), "different common multipliers")
    multiplier = float.fromhex(lambda_hex)
    alpha = float.fromhex(inputs["alpha_hex"])
    losses, energies, gradients, corrections = [], [], [], []
    for i in range(33):
        q, s = float.fromhex(cells[i]["q_hex"]), float.fromhex(cells[i]["s_hex"])
        a = float.fromhex(coefficients[i]["a_hex"])
        require(q > 0 and a >= 0 and all(map(math.isfinite, (q, s, a))), "invalid coordinate")
        z = s - a
        loss = max(z, 0) + math.log1p(math.exp(-abs(z)))
        probability = 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))
        gradient = a / q - multiplier * probability
        losses.append(loss)
        energies.append(a * a / (2 * q))
        gradients.append(gradient)
        corrections.append(q * gradient * gradient)
        require(math.isclose(loss, float.fromhex(coefficients[i]["loss_hex"]), rel_tol=2e-15, abs_tol=1e-18), "saved cell loss inconsistent")
    loss, energy = math.fsum(losses), math.fsum(energies)
    max_gradient = max(map(abs, gradients))
    lower = energy + multiplier * (loss - alpha) - math.fsum(corrections) / 2
    require(loss <= alpha, "final loss exceeds budget")
    require(max_gradient < 1e-14, "large recomputed stationarity residual")
    require(math.isclose(loss, central["diagnostics"]["loss"], rel_tol=2e-15), "central loss inconsistent")
    require(math.isclose(energy, central["diagnostics"]["energy"], rel_tol=2e-15), "central energy inconsistent")
    calls = [call for round_ in accounting["rounds"] for call in round_["calls"]]
    costs = {
        "rounds": len(accounting["rounds"]),
        "h_calls": len(calls),
        "h_call_wall_sum_ms": sum(call["wall_ms"] for call in calls),
        "h_request_serialized_bytes": sum(call["request_payload_bytes"] for call in calls),
        "h_response_serialized_bytes": sum(call["response_payload_bytes"] for call in calls),
        "round_wall_sum_ms": sum(round_["wall_including_receipt_ms"] for round_ in accounting["rounds"]),
        "distributed_window_ms_from_original_receipt": receipt["costs"]["distributed_window_ms"],
        "owner_cpu_seconds_from_original_receipt": receipt["costs"]["owner_cpu_seconds"],
        "central_cpu_seconds_from_original_record": central["cpu_seconds"],
    }
    require(costs["rounds"] == 9 and costs["h_calls"] == 72 and not any(call["failed"] for call in calls), "controller counts differ")
    require(costs["h_call_wall_sum_ms"] == receipt["distributed_H_costs"]["call_wall_sum_ms"], "H wall sum differs")
    require(costs["h_request_serialized_bytes"] == receipt["distributed_H_costs"]["request_serialized_bytes"], "request bytes differ")
    require(costs["h_response_serialized_bytes"] == receipt["distributed_H_costs"]["response_serialized_bytes"], "response bytes differ")
    require(costs["round_wall_sum_ms"] == receipt["costs"]["round_wall_sum_ms"], "round wall sum differs")
    online = data["online_commit_v1/run_v1/RESULTS.json"]
    require(len(online["checks"]) == online["checks_total"] == online["checks_passed"] == 300, "online recorded check count differs")
    require(all(check["passed"] for check in online["checks"]) and not online["failures"], "online recorded failure")
    require(len(online["groups"]) == 8 and all(group["passed"] for group in online["groups"]), "online groups differ")
    require(len(online["processes"]) == len({process["pid"] for process in online["processes"]}) == 19, "online process count differs")
    crashes = [process for process in online["processes"] if process.get("exit_code") == 71]
    require(len(crashes) == 8 and all(process["marker"]["reached"] == process["stage"] for process in crashes), "crash markers differ")
    require(online["model_calls"] == online["training_calls"] == online["real_panel_reads"] == 0, "online scientific scope differs")
    native = data["native/prefilter_batch_v1/run_v1/RESULTS.json"]
    require(native["passed"] and len(native["functional"]) == native["functional_checks"] == 32 and all(row["passed"] for row in native["functional"]), "native recorded functional count differs")
    benchmark = []
    for row in native["benchmark"]:
        medians = {name: statistics.median(values) for name, values in row["per_call_samples_seconds"].items()}
        require(medians == row["median_per_call_seconds"], "benchmark median differs")
        ratio = medians["batch33"] / medians["reference"]
        pair_ratio = medians["batch33"] / medians["single_pair"]
        require(ratio == row["batch_over_reference"] and pair_ratio == row["batch_over_single_pair"], "benchmark ratio differs")
        require(row["exact_logit_words_equal"], "native recorded equivalence failed")
        benchmark.append({"mode": row["mode"], "rows": row["rows"], "batch_over_numpy": ratio, "batch_over_single_pair": pair_ratio})
    result = {
        "schema": "pft.decentralized-hia.saved-record-audit.v1",
        "source_commit": PIN,
        "completed": True,
        "scope": "New read-only recomputation of previously published bytes; no new model, distributed worker, ledger crash test or native execution.",
        "sources": identities,
        "decentralized_final": {"coordinates": 33, "coefficient_bits_equal_to_central": True, "lambda": multiplier, "loss": loss, "alpha": alpha, "energy": energy, "max_stationarity_abs": max_gradient, "ordinary_float_dual_lower": lower, "ordinary_float_gap": energy - lower, "interval_enclosure": False},
        "controller_accounting": costs,
        "online_record_consistency": {"checks_recorded_passed": 300, "groups": 8, "unique_pids": 19, "exit71_markers": 8, "processes_reexecuted": 0},
        "native_record_consistency": {"functional_recorded_passed": 32, "new_native_calls": 0, "benchmark_recomputed": benchmark},
        "new_model_calls": 0,
        "new_training_calls": 0,
        "new_distributed_worker_calls": 0,
        "public_evidence_limit": "Public receipts and saved bytes are audited; private original H job identities are not independently authenticated by this script.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps({"completed": True, "source_files": len(identities), "loss": loss, "energy": energy, "max_stationarity_abs": max_gradient, "output": str(args.output)}, allow_nan=False))


if __name__ == "__main__":
    main()
