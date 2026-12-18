"""Read/hash retained observations and fixed arrays only; no project import or fit.

This is an audit of existing records, not a new scientific experiment.
It never regenerates tasks, executes candidate programs, solves weights, selects
hyperparameters, produces new model features, or evaluates a new candidate.
"""
from pathlib import Path
from collections import Counter
import hashlib
import json
import math

ROOT = Path(__file__).resolve().parent
RETAINED = ROOT / "retained"


def read(name):
    return json.loads((RETAINED / name).read_text())


def mean(values):
    return sum(values) / len(values)


manifest = read("MANIFEST.json")["files"]
for path, expected in manifest.items():
    raw = (RETAINED / path).read_bytes()
    assert len(raw) == expected["bytes"], path
    assert hashlib.sha256(raw).hexdigest() == expected["sha256"], path
sources = read("SOURCE.json")
for path, expected in sources.items():
    assert hashlib.sha256((ROOT / "capsule" / path).read_bytes()).hexdigest() == expected, path

pairs, result = read("PAIRS.json"), read("RESULT.json")
original_rows = read("authenticated_sources.json")
original_population = {}
for split in ["train", "development"]:
    rows = [row for row in original_rows if row["split"] == split]
    original_population[split] = dict(rows=len(rows), error_targets=sum(int(row["target"][0]) for row in rows))
names = ["selected_only", "ordinary_same_mask_svd", "full_oracle"]
checkpoints = {arm: read(arm + "/checkpoint.json") for arm in names}
statistics, cases = {}, {}
maximum_dot_difference = 0.0
for split, cohort in pairs.items():
    predictions = {arm: read(arm + "/" + split + "_predictions.json") for arm in names}
    records = []
    for index, pair in enumerate(cohort):
        decision, outcomes = pair["decision"], list(map(int, pair["actual_outcomes"]))
        phi = pair["features"] + [1.0]
        assert len(phi) == 7
        assert pair["features"][:2] == decision["raw_scores"]
        assert pair["features"][2] == phi[0] - phi[1]
        assert sum(pair["selected_mask"]) == 1
        assert sum(v is None for v in pair["selected_visible_outcomes"]) == 1
        row = dict(source_group=decision["source_group"], context=pair["context"],
                   features=pair["features"], actual_outcomes=outcomes, methods={})
        parent_scores, parent_choice = decision["raw_scores"], decision["selected_index"]
        for arm in ["parent"] + names:
            if arm == "parent":
                scores, choice = parent_scores, parent_choice
            else:
                pred = predictions[arm][index]
                assert pred["source_group"] == decision["source_group"]
                assert pred["actual_original_outcomes"] == pair["actual_outcomes"]
                scores, choice = pred["raw_scores"], pred["selected_index"]
                # Arithmetic identity check against already frozen checkpoint;
                # this neither imports the predictor nor creates a candidate.
                dots = [sum(a*b for a, b in zip(w, phi)) for w in checkpoints[arm]["parameters"]]
                maximum_dot_difference = max(maximum_dot_difference,
                                              max(abs(a-b) for a, b in zip(dots, scores)))
                assert all(math.isclose(a, b, abs_tol=1e-12, rel_tol=1e-12)
                           for a, b in zip(dots, scores))
                assert pred["actual_selected_goal_error"] == bool(outcomes[choice])
            assert choice == min(range(2), key=lambda a: (scores[a], decision["task_ids"][a]))
            mse = mean([(score-target)**2 for score, target in zip(scores, outcomes)])
            row["methods"][arm] = dict(scores=scores, choice=choice, goal_error=outcomes[choice],
                                      margin_left_minus_right=scores[0]-scores[1], pair_mse=mse)
        row["selected_only_error_change"] = row["methods"]["selected_only"]["goal_error"] - row["methods"]["parent"]["goal_error"]
        row["selected_only_mse_change"] = row["methods"]["selected_only"]["pair_mse"] - row["methods"]["parent"]["pair_mse"]
        records.append(row)
    stats = dict(pairs=len(records), right_is_correct=sum(r["actual_outcomes"][1] == 0 for r in records), methods={})
    for arm in ["parent"] + names:
        ref = result["parent"][split] if arm == "parent" else result["arms"][arm]["metrics"][split]
        armstats = dict(raw_mse=mean([r["methods"][arm]["pair_mse"] for r in records]),
                        selected_errors=sum(r["methods"][arm]["goal_error"] for r in records),
                        right_choices=sum(r["methods"][arm]["choice"] == 1 for r in records),
                        changed_from_parent=sum(r["methods"][arm]["choice"] != r["methods"]["parent"]["choice"] for r in records))
        assert math.isclose(armstats["raw_mse"], ref["raw_mse"], rel_tol=1e-14, abs_tol=1e-14)
        assert math.isclose(armstats["selected_errors"]/len(records), ref["selected_goal_error"], abs_tol=1e-14)
        armstats["by_context"] = {}
        for context in ["numeric", "sequence", "text"]:
            group = [r for r in records if r["context"] == context]
            armstats["by_context"][context] = dict(pairs=len(group),
                raw_mse=mean([r["methods"][arm]["pair_mse"] for r in group]),
                selected_errors=sum(r["methods"][arm]["goal_error"] for r in group))
        stats["methods"][arm] = armstats
    statistics[split], cases[split] = stats, records

observations = {}
margin = {}
for arm, checkpoint in checkpoints.items():
    obs = checkpoint["observations"]
    counts = Counter((r["executed_action"], int(r["goal_error"])) for r in obs)
    observations[arm] = {a: {"rows": sum(n for (action, _), n in counts.items() if action == a),
                             "error_targets": counts[(a, 1)]}
                         for a in ["left", "right"]}
    w = checkpoint["parameters"]
    d = [a-b for a, b in zip(w[0], w[1])]
    # Use rL=m+delta/2, rR=m-delta/2, delta=rL-rR.
    margin[arm] = dict(weights=w, coefficient_delta=(d[0]-d[1])/2+d[2],
                       coefficient_mean=d[0]+d[1],
                       context_constants={c:d[i+3]+d[6]
                                          for i,c in enumerate(["numeric","sequence","text"])})
audit = dict(schema="hepta.retained-credit-source-arithmetic-audit.v1",
             source_commit="962e8614fc5e94861a31db8925b08f995adb5cf6",
             method="Parse retained JSON; hash exact bytes; summarize old decisions and algebraically check frozen coefficients",
             new_fits=0, new_project_executions=0, new_tasks=0, new_encoder_forwards=0,
             new_scientific_candidates=0, old_confirmation_rows_loaded=0,
             evidence_files_hash_verified=len(manifest), source_files_hash_verified=len(sources),
             maximum_frozen_dot_difference=maximum_dot_difference,
             original_population=original_population,
             statistics=statistics, observed_training=observations, margins=margin, cases=cases)
(ROOT / "CASE_ARITHMETIC.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
print(json.dumps({k:audit[k] for k in ["evidence_files_hash_verified","source_files_hash_verified","maximum_frozen_dot_difference"]}))
print(json.dumps(statistics, indent=2))
print(json.dumps(margin, indent=2))
