"""Independent read-only paired timing audit; never executes a fit or forward."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sealed(directory):
    raw = (directory / "SEALED.json").read_bytes()
    seen = set()
    for entry in json.loads(raw)["files"]:
        name = entry["path"]
        assert Path(name).name == name and name not in seen
        seen.add(name)
        data = (directory / name).read_bytes()
        assert len(data) == entry["bytes"] and hashlib.sha256(data).hexdigest() == entry["sha256"]
    return hashlib.sha256(raw).hexdigest()


def close(a, b):
    assert abs(a - b) <= 1e-12 * (1 + abs(b)), (a, b)


def distribution(values):
    assert values and all(math.isfinite(v) and v > 0 for v in values)
    return {"geometric_mean": math.exp(math.fsum(math.log(v) for v in values) / len(values)),
            "median": statistics.median(values), "minimum": min(values), "maximum": max(values),
            "all_values": values}


def main(args):
    root, original = args.paired, args.original
    summary = json.loads((root / "SUMMARY.json").read_bytes())
    readiness_raw = (root / "READINESS.json").read_bytes()
    readiness = json.loads(readiness_raw)
    assert readiness["schema"] == "hepta.hcsn.paired-timing-readiness.v2"
    assert readiness["cloud_resources_inactive"] is True
    assert readiness["concurrent_new_compute"] is False
    assert sha(root / "source/summarize_paired_timing.py") == summary["summarizer_sha256"]
    assert summary["real_fits"] == 48 and summary["fixed_pairs"] == 24
    assert summary["synthetic_warmup_fits"] == 8
    reference = {}
    for family in ("h48", "h48_q48"):
        for li in range(3):
            for method in ("analytic", "autograd_newton", "lbfgs"):
                identifier = f"{family}_{method}_l{li}"
                directory = original / identifier
                seal = sealed(directory)
                record = json.loads((directory / (identifier + ".result.json")).read_bytes())
                assert summary["original_18_statuses"][identifier]["seal_sha256"] == seal
                assert record["identifier"] == identifier and record["status"] == "converged"
                reference[identifier] = record
    rows, warmups, rounds, pair_rows = [], [], [], []
    per_fit_summary = {row["identifier"]: row for row in summary["per_fit"]}
    assert len(per_fit_summary) == 48
    for ri in range(4):
        directory = root / ("round_" + str(ri))
        assert sealed(directory) == summary["round_seals"][str(ri)]
        start = json.loads((directory / "START.json").read_bytes())
        result = json.loads((directory / "RESULT.json").read_bytes())
        assert start["round"] == result["round"] == ri
        assert result["status"] == "all_attempts_terminated"
        assert result["real_fits_converged"] == result["real_fits_terminated"] == 12
        assert len(start["schedule"]) == len(result["fits"]) == 12
        assert start["readiness"] == readiness
        assert start["readiness_sha256"] == result["readiness_sha256"] == hashlib.sha256(readiness_raw).hexdigest()
        assert start["torch_threads"] == start["torch_interop_threads"] == 1
        assert start["source_pins"] == result["source_pins"] == summary["source_pins"]
        for name, digest in start["source_pins"].items():
            assert sha(root / "source" / name) == digest
        assert result["new_model_forward_calls"] == result["encoder_backward_calls"] == 0
        assert result["test_bytes_read"] == result["validation_rows_scored"] == result["calibrations"] == 0
        assert len(result["warmups"]) == 2
        for wi, warmup in enumerate(result["warmups"]):
            method = ("analytic", "autograd_newton")[wi]
            assert warmup["identifier"] == "synthetic_warmup_" + method
            assert warmup["status"] == "converged" and warmup["gradient_gate"]
            assert warmup["gradient_max"] <= 1e-8 and warmup["lambda"] == .1
            assert warmup["real_data_reads"] == warmup["real_model_reads"] == 0
            assert warmup["progress_disk_callback"] is False
            warmups.append(warmup)
        for ci in range(6):
            family, li = ("h48" if ci < 3 else "h48_q48"), ci % 3
            order = ("analytic", "autograd_newton") if (ri + ci) % 2 == 0 else ("autograd_newton", "analytic")
            cell_rows = {}
            for position, method in enumerate(order):
                item_index = 2*ci + position
                plan, fit = start["schedule"][item_index], result["fits"][item_index]
                identifier = f"r{ri}_c{ci}_{family}_l{li}_{method}"
                expected = {"round": ri, "cell": ci, "family": family, "lambda_index": li,
                            "lambda": (1e-6, 1e-4, 1e-2)[li], "method": method,
                            "position": position, "pair_order": "AB" if (ri+ci) % 2 == 0 else "BA",
                            "identifier": identifier}
                assert plan == expected
                assert all(fit[key] == value for key, value in expected.items())
                assert json.loads((directory / (identifier + ".result.json")).read_bytes()) == fit
                assert fit["status"] == "converged" and fit["gradient_gate"] and fit["gradient_max"] <= 1e-8
                assert fit["timing_includes_callback_setup"] and fit["timing_includes_final_diagnostics"]
                assert fit["progress_disk_callback"] is False
                old_id = f"{family}_{method}_l{li}"
                old = reference[old_id]
                for suffix, digest_key in (("head", "head_sha256"), ("theta.f64", "theta_sha256")):
                    actual = (directory / (identifier + "." + suffix)).read_bytes()
                    previous = (original / old_id / (old_id + "." + suffix)).read_bytes()
                    assert actual == previous
                    assert hashlib.sha256(actual).hexdigest() == fit["actual_head"][digest_key] == old["actual_head"][digest_key]
                for key in ("objective", "gradient_max", "hessian_vector_calls", "completed_newton_steps", "backward_calls"):
                    assert fit[key] == old[key]
                assert fit["options"] == old["options"]
                prepared = json.loads((directory / (family + ".prepared.json")).read_bytes())
                old_prepared = json.loads((original / old_id / (family + ".prepared.json")).read_bytes())
                for key in ("design_sha256", "parent_start_sha256", "fit_indices_sha256"):
                    assert prepared[key] == old_prepared[key]
                for key in ("timed_cpu_seconds", "timed_wall_seconds", "objective", "gradient_max"):
                    assert per_fit_summary[identifier][key] == fit[key]
                cell_rows[method] = fit
                rows.append(fit)
            a, b = cell_rows["analytic"], cell_rows["autograd_newton"]
            gap = abs(a["objective"] - b["objective"])
            assert gap <= 1e-10 * (1 + max(abs(a["objective"]), abs(b["objective"])))
            pair_rows.append({"round": ri, "cell": ci, "family": family, "lambda_index": li,
                              "objective_absolute_gap": gap,
                              "cpu_ratio": b["timed_cpu_seconds"] / a["timed_cpu_seconds"],
                              "wall_ratio": b["timed_wall_seconds"] / a["timed_wall_seconds"]})
        rounds.append(result)
    cpu = distribution([p["cpu_ratio"] for p in pair_rows])
    wall = distribution([p["wall_ratio"] for p in pair_rows])
    for metric, computed in (("cpu", cpu), ("wall", wall)):
        reported = summary["all_pair_" + metric + "_ratios"]
        assert computed["all_values"] == reported["all_values"]
        for key in ("geometric_mean", "median", "minimum", "maximum"):
            close(computed[key], reported[key])
    per_cell = []
    for ci in range(6):
        group = [p for p in pair_rows if p["cell"] == ci]
        row = {"cell": ci, "family": group[0]["family"], "lambda_index": ci % 3,
               "cpu": distribution([p["cpu_ratio"] for p in group]),
               "wall": distribution([p["wall_ratio"] for p in group])}
        for metric in ("cpu", "wall"):
            for key in ("geometric_mean", "median", "minimum", "maximum"):
                close(row[metric][key], summary["per_cell"][ci][metric + "_ratios"][key])
        per_cell.append(row)
    totals = {
        "real_solver_cpu_seconds": sum(r["timed_cpu_seconds"] for r in rows),
        "real_solver_wall_seconds": sum(r["timed_wall_seconds"] for r in rows),
        "warmup_cpu_seconds": sum(r["timed_cpu_seconds"] for r in warmups),
        "warmup_wall_seconds": sum(r["timed_wall_seconds"] for r in warmups),
        "round_main_cpu_seconds": sum(r["main_cpu_seconds"] for r in rounds),
        "round_main_wall_seconds": sum(r["main_wall_seconds"] for r in rounds),
        "real_backward_calls": sum(r["backward_calls"] for r in rows),
        "warmup_backward_calls": sum(r["backward_calls"] for r in warmups),
    }
    for key, value in totals.items():
        close(value, summary["totals"][key])
    method_totals = {method: {metric: sum(r["timed_" + metric + "_seconds"] for r in rows if r["method"] == method)
                             for metric in ("cpu", "wall")}
                     for method in ("analytic", "autograd_newton")}
    loads = [r[side]["load_average"][0] for r in rows for side in ("before", "after")]
    result = {
        "schema": "hepta.hcsn.independent-paired-evidence-audit.v1",
        "original_fits": 18, "paired_fits": len(rows), "paired_observations": len(pair_rows),
        "synthetic_warmups": len(warmups), "all_seals_sources_schedule_and_options_verified": True,
        "all_f64_coefficients_and_f32_heads_byte_identical_to_original": True,
        "all_recorded_diagnostics_equal_independently_audited_original": True,
        "all_pairs_pass_same_objective_and_convergence_gates": True,
        "cpu_B_over_A": cpu, "wall_B_over_A": wall, "per_cell": per_cell,
        "totals": totals, "method_totals": method_totals,
        "pooled_cpu_B_over_A": method_totals["autograd_newton"]["cpu"] / method_totals["analytic"]["cpu"],
        "pooled_wall_B_over_A": method_totals["autograd_newton"]["wall"] / method_totals["analytic"]["wall"],
        "observed_one_minute_load_range": [min(loads), max(loads)],
        "resource_scope": readiness["scope"], "release_status_is_not_success": True,
        "summary_sha256": sha(root / "SUMMARY.json"),
        "readiness_sha256": hashlib.sha256(readiness_raw).hexdigest(),
        "source_pins": summary["source_pins"],
        "new_fits": 0, "new_forwards": 0, "new_test_scores": 0,
    }
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"out": str(args.out), "fits": len(rows), "cpu_geomean": cpu["geometric_mean"],
                      "wall_geomean": wall["geometric_mean"], "totals": totals}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paired", required=True, type=Path)
    parser.add_argument("--original", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    main(parser.parse_args())
