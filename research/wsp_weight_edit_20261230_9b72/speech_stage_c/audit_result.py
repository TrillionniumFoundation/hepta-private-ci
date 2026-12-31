"""Independently check the saved real-checkpoint matrix without new model calls."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXPECTED = "99228ee260d9053a4627190ff0458946155fe0b302feec7f9469aa8d5fd817bf"
BETA = Fraction.from_float(0.1)


def q(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def main():
    raw = (ROOT / "RESULT.original.json").read_bytes()
    assert len(raw) == 201173 and hashlib.sha256(raw).hexdigest() == EXPECTED
    result = json.loads(raw)
    assert result["status"] == "COMPLETED_FOUR_CHECKPOINT_PARAMETER_COMPARISONS"
    assert result["execution_completed"] and result["matrix_completed"]
    assert result["all_before_after_identities_pass"]
    assert result["identities_before"] == result["identities_after"]
    assert len(result["identities_before"]) == 66
    assert result["counts"] == {
        "checkpoint_load_attempts": 4, "checkpoint_loads_completed": 4,
        "speech_model_constructions": 4, "predictor_attempts": 224,
        "predictor_completed": 224, "proxy_tanh": 2064,
        "scalar_autograd_attempts": 2048, "scalar_autograd_completed": 2048,
        "parameter_edit_attempts": 12, "parameter_edits_completed": 12,
        "restore_attempts": 12, "restores_completed": 12,
        "restore_replay_batches": 96,
    }
    assert result["original_checkpoint_files_written"] == 0
    assert result["model_parameter_backward_calls"] == 0
    assert not result["validation_test_read_or_selected"]
    assert not result["production_eligible"]
    rows = []
    for arm in result["arms"]:
        assert arm["all_original_CURRENT_tensors_unchanged"] and arm["all_methods_complete"]
        methods = {item["method"]: item for item in arm["methods"]}
        assert set(methods) == {"unchanged", "direct_B", "projected_gradient_512", "zero_endpoint"}
        original_moments = None
        objective = {}
        for name, method in methods.items():
            assert len(method["Y"]) == len(method["MSE"]) == 64
            terminal = list(map(Fraction.from_float, method["Y"]))
            value = method["rounded_terminal_objective"]
            mean, variance = q(value["mean"]), q(value["variance"])
            lo, hi = map(q, value["interval"])
            # Recover the implied sqrt bounds and check their exact squares.
            # This audit imports neither the original interval arithmetic nor the model.
            root_lo = 1 + (mean - hi) / BETA
            root_hi = 1 + (mean - lo) / BETA
            assert 0 <= root_lo <= root_hi
            assert root_lo ** 2 <= 1 + variance <= root_hi ** 2
            assert root_hi - root_lo <= Fraction(1, 1 << 128)
            # The unedited image population must contribute identical first and
            # second moments across all four speech candidates.
            implied_image = (
                128 * mean - sum(terminal),
                128 * (variance + mean ** 2) - sum(x * x for x in terminal),
            )
            if original_moments is None:
                original_moments = implied_image
            assert implied_image == original_moments
            assert abs(sum(method["MSE"]) / 64 - method["mean_MSE"]) < 1e-16
            assert method["actual_upstream_h_bits_equal_stage_A"]
            assert method["actual_proxy_Y_max_abs"] == 0
            objective[name] = (lo, hi)
            if name != "unchanged":
                assert method["all_parameter_bytes_restored"]
                assert method["full_restore_replay_bits_identical"]
                assert method["private_weights"]["bytes"] == 2129920
                assert 0 <= method["k"] <= 1
        parent = objective["unchanged"]
        for name, method in methods.items():
            reported = tuple(map(q, method["quality_vs_parent"]["interval"]))
            if name == "unchanged":
                assert reported == (0, 0)
                continue
            actual = (objective[name][0] - parent[1], objective[name][1] - parent[0])
            assert reported == actual and actual[0] > 0
            assert method["quality_vs_parent"]["decision"] == "NONDEGRADING"
        midpoint = {name: sum(bounds) / 2 for name, bounds in objective.items()}
        gain = midpoint["direct_B"] - midpoint["unchanged"]
        step = arm["train_step"]
        assert 0 < q(step["L_exact"]) <= q(step["L_up"])
        assert q(step["eta_down"]) * q(step["L_up"]) <= 1
        assert arm["PG"]["steps"] == arm["PG"]["scalar_autograd_calls"] == 512
        rows.append({
            "arm": arm["arm"],
            "MSE": {name: m["mean_MSE"] for name, m in methods.items()},
            "F_rounded_display": {name: float(v) for name, v in midpoint.items()},
            "k": {name: m["k"] for name, m in methods.items()},
            "direct_gain_F": float(gain),
            "direct_minus_PG_F": float(midpoint["direct_B"] - midpoint["projected_gradient_512"]),
            "direct_gain_beyond_zero_F": float(midpoint["direct_B"] - midpoint["zero_endpoint"]),
            "zero_explains_fraction_of_F_gain": float((midpoint["zero_endpoint"] - midpoint["unchanged"]) / gain),
            "direct_search_seconds": arm["stage_B_cost"]["wall_seconds"],
            "direct_interval_evaluations": arm["stage_B_evaluations"],
            "PG_512_seconds": arm["PG"]["wall_seconds"],
        })
    report = {
        "schema": "hepta.ndu.speech-stage-c.saved-result-review.v1",
        "status": "PASSED", "original_result_sha256": EXPECTED,
        "new_model_calls": 0, "new_optimization_steps": 0,
        "unchanged_input_files": 66, "exact_objective_enclosures_checked": 16,
        "exact_quality_differences_checked": 12,
        "scope": "Saved numerical and identity evidence; no new population or economic-performance claim.",
        "rows": rows,
    }
    (ROOT / "RESULT_REVIEW.public.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
