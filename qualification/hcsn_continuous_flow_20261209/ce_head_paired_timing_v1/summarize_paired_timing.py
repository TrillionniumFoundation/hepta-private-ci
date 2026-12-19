"""Verify and summarize every fixed timing round; no fits or quality scores."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics

ORIGINAL_SOURCE_PINS = {
    "ce_newton.py": "cc870093ee6b015be4ec1f588de06f3897aad56e64638781d5972181efb71aa3",
    "run_ce_study.py": "35610fc2cacc281239abe05164021367ddd62e541b5e95447eff7749fdc73441",
    "qualify_ce_newton.py": "b92a25e0a518b40d4e3fefe6e6dd99dedff9c4499bc2aec8ab1ad78a73d477ae",
    "PROTOCOL.md": "a83ecedc2f82f0b3ee3d6ec23f13cb168e9a9f49bd68507807f27975a4b84b9a",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sealed(directory):
    raw = (directory / "SEALED.json").read_bytes()
    seal = json.loads(raw)
    for item in seal["files"]:
        assert Path(item["path"]).name == item["path"]
        data = (directory / item["path"]).read_bytes()
        assert len(data) == item["bytes"] and sha(data) == item["sha256"]
    return sha(raw)


def describe(values):
    if not values or any(not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError("all predeclared positive finite timing observations required")
    return {"all_values": values, "geometric_mean": math.exp(statistics.mean(map(math.log, values))),
            "median": statistics.median(values), "minimum": min(values), "maximum": max(values)}


def original_grid(root):
    """All original 18 attempts, including the six nonrepeated LBFGS arms."""
    records = {}
    for family in ("h48", "h48_q48"):
        for li in range(3):
            for method in ("analytic", "autograd_newton", "lbfgs"):
                name = f"{family}_{method}_l{li}"
                directory = root / name
                seal_sha = sealed(directory)
                start_raw = (directory / "START.json").read_bytes()
                start = json.loads(start_raw)
                assert start["schedule"] == {"families": [family], "methods": [method], "lambda_indices": [li]}
                assert {v["path"]: v["sha256"] for v in start["source_pins"]} == ORIGINAL_SOURCE_PINS
                result = json.loads((directory / "RESULT.json").read_bytes())
                record = json.loads((directory / (name + ".result.json")).read_bytes())
                assert result["status"] == "all_attempts_terminated"
                assert result["terminal_fits"] == result["planned_fits"] == 1
                assert result["manifest_sha256"] == sha(start_raw)
                assert result["fits"] == [record] and record["identifier"] == name
                assert record["status"] in ("converged", "not_converged", "failed")
                if record["status"] == "converged":
                    assert record["gradient_gate"] and record["gradient_max"] <= 1e-8
                if record["actual_head"].get("materialized"):
                    assert sha((directory / (name + ".head")).read_bytes()) == record["actual_head"]["head_sha256"]
                    assert sha((directory / (name + ".theta.f64")).read_bytes()) == record["actual_head"]["theta_sha256"]
                records[name] = {"seal_sha256": seal_sha, "result": record,
                    "preparation": json.loads((directory / (family + ".prepared.json")).read_bytes())}
    assert len(records) == 18
    return records


def main(args):
    rounds, sources, raw_rows, seals = [], None, [], {}
    reference = original_grid(args.original_fits)
    for r in range(4):
        directory = args.rounds_root / ("round_" + str(r))
        seals[str(r)] = sealed(directory)
        result = json.loads((directory / "RESULT.json").read_bytes())
        start = json.loads((directory / "START.json").read_bytes())
        assert result["round"] == r and start["round"] == r
        assert result["status"] == "all_attempts_terminated" and result["real_fits_terminated"] == 12
        assert len(result["warmups"]) == 2 and len(result["fits"]) == 12
        if sources is None:
            sources = result["source_pins"]
        assert sources == result["source_pins"] == start["source_pins"]
        for fit, planned in zip(result["fits"], start["schedule"]):
            assert fit["identifier"] == planned["identifier"]
            assert fit["method"] == planned["method"]
            original_id = f"{fit['family']}_{fit['method']}_l{fit['lambda_index']}"
            old = reference[original_id]["result"]
            round_prepared = next(p for p in result["preparations"] if p["family"] == fit["family"])
            for key in ("design_sha256", "parent_start_sha256", "fit_indices_sha256"):
                assert round_prepared[key] == reference[original_id]["preparation"][key]
            current_head = fit["actual_head"].get("head_sha256")
            expected_head = old["actual_head"].get("head_sha256")
            row = {k: fit.get(k) for k in ("identifier", "round", "cell", "family", "lambda_index",
                "lambda", "method", "position", "pair_order", "status", "objective", "gradient_max",
                "gradient_gate", "timed_cpu_seconds", "timed_wall_seconds", "callback_setup_cpu_seconds",
                "callback_setup_wall_seconds", "final_diagnostic_seconds", "hessian_vector_calls",
                "completed_newton_steps", "backward_calls", "before", "after")}
            current_theta = fit["actual_head"].get("theta_sha256")
            old_theta = old["actual_head"].get("theta_sha256")
            current_objective, old_objective = fit.get("objective"), old.get("objective")
            row.update(original_identifier=original_id,
                original_head_sha256=expected_head, repeated_head_sha256=current_head,
                f32_head_equals_original=bool(current_head is not None and current_head == expected_head),
                theta_f64_equals_original=bool(current_theta is not None and current_theta == old_theta),
                objective_difference_from_original=(current_objective-old_objective
                    if current_objective is not None and old_objective is not None else None))
            raw_rows.append(row)
        rounds.append(result)
    pairs = []
    for r in range(4):
        for cell in range(6):
            pair = [v for v in raw_rows if v["round"] == r and v["cell"] == cell]
            assert len(pair) == 2
            a = next(v for v in pair if v["method"] == "analytic")
            b = next(v for v in pair if v["method"] == "autograd_newton")
            expected_order = "AB" if (r+cell) % 2 == 0 else "BA"
            assert a["pair_order"] == b["pair_order"] == expected_order
            assert {v["position"] for v in pair} == {0, 1}
            has_objectives = a["objective"] is not None and b["objective"] is not None
            gap = abs(a["objective"] - b["objective"]) if has_objectives else None
            tolerance = 1e-10 * (1 + max(abs(a["objective"]), abs(b["objective"]))) if has_objectives else None
            eligible = has_objectives and all(v["status"] == "converged" and v["gradient_gate"] and v["gradient_max"] <= 1e-8 for v in pair) and gap <= tolerance
            pairs.append({"round": r, "cell": cell, "family": a["family"], "lambda": a["lambda"],
                "lambda_index": a["lambda_index"], "pair_order": expected_order,
                "both_solvers_converged_and_objective_agreed": eligible,
                "objective_absolute_gap": gap, "objective_gap_tolerance": tolerance,
                "both_heads_equal_original": a["f32_head_equals_original"] and b["f32_head_equals_original"],
                "cpu_ratio_B_over_A": b["timed_cpu_seconds"] / a["timed_cpu_seconds"],
                "wall_ratio_B_over_A": b["timed_wall_seconds"] / a["timed_wall_seconds"]})
    all_eligible = all(v["both_solvers_converged_and_objective_agreed"] for v in pairs)
    cell_summary = []
    for ci in range(6):
        group = [v for v in pairs if v["cell"] == ci]
        cell_summary.append({"cell": ci, "family": group[0]["family"], "lambda": group[0]["lambda"],
            "all_four_pairs_eligible": all(v["both_solvers_converged_and_objective_agreed"] for v in group),
            "cpu_ratios": describe([v["cpu_ratio_B_over_A"] for v in group]),
            "wall_ratios": describe([v["wall_ratio_B_over_A"] for v in group])})
    totals = {"real_solver_cpu_seconds": sum(v["timed_cpu_seconds"] for v in raw_rows),
              "real_solver_wall_seconds": sum(v["timed_wall_seconds"] for v in raw_rows),
              "warmup_cpu_seconds": sum(w["timed_cpu_seconds"] for r in rounds for w in r["warmups"]),
              "warmup_wall_seconds": sum(w["timed_wall_seconds"] for r in rounds for w in r["warmups"]),
              "round_main_cpu_seconds": sum(r["main_cpu_seconds"] for r in rounds),
              "round_main_wall_seconds": sum(r["main_wall_seconds"] for r in rounds),
              "real_backward_calls": sum(v["backward_calls"] for v in raw_rows),
              "warmup_backward_calls": sum(w["backward_calls"] for r in rounds for w in r["warmups"])}
    result = {"schema": "hepta.hcsn.paired-ce-timing.summary.v1", "rounds": 4, "real_fits": 48,
        "summarizer_sha256": sha(Path(__file__).read_bytes()),
        "original_18_terminal_attempts_verified": True,
        "original_18_statuses": {name: {"status": v["result"]["status"],
            "gradient_max": v["result"].get("gradient_max"), "seal_sha256": v["seal_sha256"]}
            for name, v in reference.items()},
        "synthetic_warmup_fits": 8, "fixed_pairs": 24, "round_seals": seals, "source_pins": sources,
        "all_grid_numerically_eligible": all_eligible,
        "all_repeated_f32_heads_equal_original": all(v["f32_head_equals_original"] for v in raw_rows),
        "all_repeated_f64_coefficients_equal_original": all(v["theta_f64_equals_original"] for v in raw_rows),
        "per_fit": raw_rows, "pairs": pairs, "per_cell": cell_summary, "totals": totals,
        "all_pair_cpu_ratios": describe([v["cpu_ratio_B_over_A"] for v in pairs]),
        "all_pair_wall_ratios": describe([v["wall_ratio_B_over_A"] for v in pairs]),
        "aggregate_numerical_solver_ratio_claim_allowed": all_eligible,
        "ratio_interpretation": "descriptive fixed-grid paired B/A observations; no fastest-run selection",
        "quality_transfer_requires_original_f32_identity": True,
        "new_fits_by_summarizer": 0, "new_forwards_by_summarizer": 0, "test_reads": 0}
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"out": str(args.out), "all_grid_numerically_eligible": all_eligible,
        "f32_heads_equal_original": result["all_repeated_f32_heads_equal_original"], "totals": totals}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds-root", required=True, type=Path)
    parser.add_argument("--original-fits", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    main(parser.parse_args())
