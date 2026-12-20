"""Independent arithmetic on received records; no sampler, solver, or model import."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(value):
    if set(value) == {"exact", "display"}:
        exact = F(*map(int, value["exact"]))
        assert float(exact) == value["display"]
        return exact
    return value


def read(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw, object_hook=decode)


def main():
    attempts = read(HERE / "EXECUTION_ATTEMPTS.json")["attempts"]
    assert len(attempts) == 1
    attempt = attempts[0]
    packed = (HERE / attempt["artifact"]).read_bytes()
    raw = gzip.decompress(packed)
    assert len(packed) == attempt["artifact_bytes"] and sha(packed) == attempt["artifact_sha256"]
    assert len(raw) == attempt["raw_bytes"] and sha(raw) == attempt["raw_sha256"]
    result = json.loads(raw, object_hook=decode)
    assert all(attempt[k] == v for k, v in result["attempt"].items())
    assert attempt["number"] == 1 and attempt["status"] == "complete"
    assert attempt["model_training_updates"] == attempt["actual_hia_calls_in_python_sampler"] == 0
    assert attempt["real_media_generation"] is False
    bindings = {}
    for collection in ("source_sha256", "input_sha256"):
        for relative, digest in attempt[collection].items():
            path = (HERE / relative).resolve()
            data = path.read_bytes()
            assert sha(data) == digest
            assert data == subprocess.check_output([
                "git", "show", attempt["freeze_commit"] + ":" + path.relative_to(REPO).as_posix()
            ], cwd=REPO)
            bindings[relative] = {"bytes": len(data), "sha256": digest}
    protocol = read(HERE / "EXECUTION_PROTOCOL.json")
    calibration = read(HERE.parent / "episode_calibration/RESULTS.json.gz")["attempts"][0]
    assert calibration["status"] == "complete" and len(result["contexts"]) == len(calibration["contexts"]) == 128
    selected, refused, positive, episodes, failures, outcomes = 0, 0, 0, 0, 0, []
    population_rows = 0
    for c, (current, prior) in enumerate(zip(result["contexts"], calibration["contexts"], strict=True)):
        assert current["context_index"] == prior["context_index"] == c
        assert [s["mode"] for s in current["selections"]] == ["expected", "entropic"]
        candidates = prior["candidates"]
        bounds = [next(v["bounds"] for v in p["looks"] if v["n"] == protocol["calibration_look"]) for p in candidates]
        for mode_index, item in enumerate(current["selections"]):
            source = next(s for s in prior["selections"] if s["n"] == protocol["calibration_look"] and s["mode"] == item["mode"])
            assert item["source_status"] == source["status"]
            if source["status"] != "optimal":
                assert set(item) == {"mode", "source_status"}
                refused += 1
                continue
            selected += 1
            compiled = item["compiled"]
            counts, d, weights = compiled["counts"], compiled["denominator"], source["weights"]
            assert d == 2**40 and len(counts) == len(candidates) == len(weights)
            assert all(type(k) is int and k >= 0 for k in counts) and sum(counts) == d
            support = [i for i, w in enumerate(weights) if w]
            assert len(support) in (1, 2) and sum(weights) == 1 and min(weights) >= 0
            expected = [0] * len(weights)
            if len(support) == 1:
                expected[support[0]] = d
            else:
                lo, hi = sorted(support, key=lambda i: (bounds[i]["F"], i))
                expected[hi] = (d * weights[hi]).numerator // (d * weights[hi]).denominator
                expected[lo] = d - expected[hi]
            assert counts == expected
            for key in ("F", "L", "M"):
                assert compiled["before"][key] == sum((w * b[key] for w, b in zip(weights, bounds)), F(0))
                assert compiled["after"][key] == sum((F(k, d) * b[key] for k, b in zip(counts, bounds)), F(0))
            assert compiled["after"]["F"] <= compiled["before"]["F"] <= F(1, 10)
            key, sign, span = ("L", -1, F(7, 5)) if item["mode"] == "expected" else ("M", 1, F(21, 10))
            gap = sign * (compiled["after"][key] - compiled["before"][key])
            assert gap == compiled["minimization_objective_gap"] and compiled["gap_bound"] == span / d
            assert 0 <= gap <= span / d
            positive += gap > 0
            population = {}
            for k, candidate in zip(counts, candidates, strict=True):
                assert int(candidate["population_denominator"]) == d**9
                original = {i: int(m) for i, m in candidate["population_histogram"]}
                assert len(original) == len(candidate["population_histogram"]) and sum(original.values()) == d**9
                for i, m in original.items():
                    population[i] = population.get(i, 0) + k * m
            population = {i: m for i, m in population.items() if m}
            got = {i: int(m) for i, m in item["population_histogram"]}
            assert len(got) == len(item["population_histogram"]) and got == population
            assert int(item["population_denominator"]) == sum(got.values()) == d**10
            population_rows += len(got)
            for key in ("F", "L", "M_lo", "M_hi"):
                assert item["population"][key] == sum((F(k, d) * p["population"][key] for k, p in zip(counts, candidates)), F(0))
            assert item["population"]["F"] <= F(1, 10) and item["quality_violation"] is False
            n = item["sampled_episodes"]
            assert n == item["scalar_replayed_episodes"] == protocol["episodes_per_lottery"] == 8192
            assert item["seed_sequence"] == [protocol["sample_seed"], c, mode_index]
            assert item["scalar_replay_equal"] is True and sum(item["root_component_counts"]) == n
            assert all(k or observed == 0 for k, observed in zip(counts, item["root_component_counts"], strict=True))
            hist = dict(item["sampled_terminal_histogram"])
            assert len(hist) == len(item["sampled_terminal_histogram"]) and sum(hist.values()) == n
            assert set(hist) <= set(population) and all(type(v) is int and v > 0 for v in hist.values())
            failed = item["sampled_statistics"]["F"] * n
            assert failed.denominator == 1 and 0 <= failed <= n
            for key in ("F", "L", "M_hi"):
                assert item["absolute_sampling_error"][key] == abs(item["sampled_statistics"][key] - item["population"][key])
            for key in ("draws_sha256", "terminal_ids_sha256", "component_ids_sha256"):
                assert len(item[key]) == 64 and set(item[key]) <= set("0123456789abcdef")
            episodes += n
            failures += int(failed)
            outcomes.append({"context_index": c, "mode": item["mode"], "population_failure_probability": float(item["population"]["F"]),
                             "sampled_failed_episodes": int(failed), "sampled_episodes": n,
                             "rounding_objective_cost": float(gap), "absolute_sampling_error_F": float(item["absolute_sampling_error"]["F"])})
    assert (selected, refused, episodes, positive) == (16, 240, 131072, 12)
    assert result["selected_lotteries"] == selected and result["refused_lotteries"] == refused
    assert result["sampled_episodes"] == result["scalar_replayed_episodes"] == episodes
    assert result["selected_quality_violations"] == 0 and result["positive_rounding_gaps"] == positive
    report = {"schema": "hepta.portfolio-independent-reception.v1", "status": "PASS", "scientific_freeze": attempt["freeze_commit"],
              "archive_sha256": sha(packed), "source_and_input_bindings": bindings, "contexts": 128,
              "selected": selected, "refused": refused, "population_histogram_rows_independently_checked": population_rows,
              "sampled_episodes": episodes, "sampled_failed_episodes_reported": failures,
              "positive_rounding_costs": positive, "population_risk_budget_violations": 0, "outcomes": outcomes,
              "root_audit_new_sampler_calls": 0, "root_audit_new_solver_calls": 0, "root_audit_model_calls": 0,
              "scalar_replay_scope": "Original frozen executor asserted terminal and component arrays identical on all 131072 draws; this receiver checks the retained summary and histogram totals, without regenerating draws.",
              "population_scope": "Independent exact linear mixture of previously published candidate statistics and complete integer populations; no new terminal-observable derivation.",
              "quality_semantics": "Zero selected-quality violations means each selected population has failure probability <= 1/10; sampled failed episodes remain present.",
              "real_media_generated": False, "training_updates": 0, "hia_calls_in_this_python_experiment": 0}
    (HERE / "ROOT_RECEPTION.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("status", "contexts", "selected", "refused", "sampled_episodes", "sampled_failed_episodes_reported", "population_risk_budget_violations", "population_histogram_rows_independently_checked")}))


if __name__ == "__main__":
    main()
