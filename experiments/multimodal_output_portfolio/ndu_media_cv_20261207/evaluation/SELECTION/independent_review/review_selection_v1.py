"""Independently recompute the complete new media-CV SELECTION from actual rows.

Only standard-library code is imported. No sealed selector, model, optimizer,
Torch module, or neural execution is called. This audit verifies recorded
population identities and arithmetic; the already completed strict collector
owns the separate media/core/ledger verification.
"""

import argparse
import csv
from decimal import Decimal, localcontext
import hashlib
import itertools
import json
import math
from pathlib import Path
import resource
import sys
import time
import traceback


SOURCE = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
REGISTRY = "1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8"
ROWS = "3c03b292ef31f5d65cb6cd0cf39febe4bebe8036ccff0430ab6a41c79326cfb3"
SELECTION = "7aefcdc98886125517dfe1cf00119725944a6e36fa3df9a510ab2077c81f20ff"
EXECUTION = "c6764d1e20873fb65de2d2470bef2d4c7c630302fd87959dae7740d7881494a0"
COLLECTION = "2a8afd44cf24c177a13ee6a89e2188d0412af3f10cecc17f2758070dc994843f"
QUALIFICATION = "32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f"
PROTOCOL = "5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4"
ASSIGNMENT = "fbf5ae066486f84da14c8cf0c3ee0e6b83dc8f776c030b30e7443329a941d059"
CASE_POPULATION = "9f5795a3f8ca38cf0631a9d77eac3dfdb686f8f7c3938387f321953d6b2efb1b"
PLAN_SCHEMA = "hepta.sampled-service-media-cv-training.plan.v5"
NAMESPACE = "ndu-media-cv-training-20261208-456586-v1/selection"
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
REPLICATES = (2026120701, 2026120702)
OLD_ARMS = (
    "joint_score_anchor",
    "joint_text_rb_anchor",
    "anchor_only",
    "actor_risk_text_rb_anchor",
)
CV_ARM = "joint_media_cv_anchor"
BUDGETS = (65, 90, 115, 140, 190)
ACTIONS = ("shared", "image", "audio", "video", "text", "verify", "stop")
FEES = {"shared": 40, "image": 25, "audio": 25, "video": 25, "text": 25, "verify": 30}
METRICS = ("service_only_return", "net_with_audit_close")
DESCRIPTORS = ("model_id", "ancestor", "arm", "replicate", "kind")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def identity(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def read(path, expected):
    require(sha(path) == expected, "File pin differs: " + str(path))
    return json.loads(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def descriptors():
    result = [
        {
            "model_id": a + "--initial",
            "ancestor": a,
            "arm": None,
            "replicate": None,
            "kind": "initial",
        }
        for a in ANCESTORS
    ]
    old = list(itertools.product(ANCESTORS, REPLICATES, OLD_ARMS))
    triples = [(a, arm, seed) for a, seed, arm in old]
    triples.sort(key=lambda row: (identity({"role": "run_order", "row": row}), row))
    fresh = [(a, CV_ARM, seed) for a in ANCESTORS for seed in REPLICATES]
    fresh.sort(
        key=lambda row: (identity({"schema": PLAN_SCHEMA, "run_order": row}), row)
    )
    for kind, runs in (("trained", triples), ("media_cv_trained", fresh)):
        result.extend(
            {
                "model_id": f"{a}--r{seed}--{arm}",
                "ancestor": a,
                "arm": arm,
                "replicate": seed,
                "kind": kind,
            }
            for a, arm, seed in runs
        )
    require(len(result) == 44, "Independent model population changed")
    return result


def independent_library():
    prefixes = {()}
    for length in (1, 2):
        prefixes.update(itertools.product(ACTIONS[:-1], repeat=length))
    prefixes.update((action, action, action) for action in ACTIONS[:5])
    prefixes.update((ACTIONS[:3], tuple(reversed(ACTIONS[:5]))[:3]))
    result = []
    for prefix in sorted(prefixes, key=lambda item: (len(item), item)):
        spent, fresh, valid = 10, False, True
        for action in prefix:
            if (action == "verify" and fresh) or 190 - spent < FEES[action] + 55:
                valid = False
                break
            spent += FEES[action]
            fresh = action == "verify"
        if valid:
            result.append({"schedule": list(prefix), "required_credits": spent + 55})
    require(len(result) == 49, "Independent library cardinality differs")
    counts = [
        sum(c["required_credits"] <= budget for c in result) for budget in BUDGETS
    ]
    require(counts == [1, 5, 23, 46, 49], "Independent affordability counts differ")
    return result


def independent_cases(models):
    cases = []
    for source_id, draw in itertools.product(range(8), range(2)):
        seed = int(
            identity(
                {
                    "schema": PLAN_SCHEMA,
                    "role": "SELECTION",
                    "qualification": False,
                    "source_id": source_id,
                    "draw": draw,
                    "budget": 190,
                    "stream": "runtime",
                }
            )[:15],
            16,
        )
        block = []
        for model in models:
            for index in range(49):
                block.append(
                    {
                        "role": "SELECTION",
                        "qualification": False,
                        "model_id": model["model_id"],
                        "source_id": source_id,
                        "draw": draw,
                        "budget": 190,
                        "policy": "fixed",
                        "candidate_index": index,
                        "namespace": NAMESPACE,
                        "seed": seed,
                    }
                )
        block.sort(
            key=lambda case: (
                identity({"schema": PLAN_SCHEMA, "order": case}),
                identity(case),
            )
        )
        cases.extend(block)
    require(
        len(cases) == 34496 and identity(cases) == CASE_POPULATION,
        "Independent exact case ordering or seed population differs",
    )
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root, output = Path(args.study_root), Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {
        "schema": "hepta.media-cv-selection-independent-review.v1",
        "status": "failed_retained",
        "new_neural_requests": 0,
        "new_optimizer_updates": 0,
        "sealed_selector_imported_or_called": False,
        "python": sys.version,
        "script_sha256": sha(__file__),
        "media_core_ledger_reopened_in_this_arithmetic_audit": False,
        "prior_strict_collector_execution_sha256": EXECUTION,
        "TEST_or_old_DEV_consumed": False,
    }
    phase = "input_identity"
    try:
        paths = {
            "registry": (root / "models44-v1/MODEL_REGISTRY.json", REGISTRY),
            "rows": (root / "SELECTION-analysis/COLLECTED_ROWS.json", ROWS),
            "selection": (root / "SELECTION-analysis/SELECTION.json", SELECTION),
            "execution": (root / "SELECTION-analysis/RESULTS.json", EXECUTION),
            "assignment": (root / "FROZEN_EVALUATION_ASSIGNMENT.json", ASSIGNMENT),
            "source": (root / "source/SOURCE_MANIFEST.json", SOURCE),
        }
        data = {name: read(*entry) for name, entry in paths.items()}
        registry, rows, selected = data["registry"], data["rows"], data["selection"]
        execution, source = data["execution"], data["source"]
        require(
            len(source["files"]) == 110
            and source["protocol_canonical_sha256"] == PROTOCOL,
            "Frozen source identity differs",
        )
        for name, pin in source["files"].items():
            require(
                sha(root / "source" / name) == pin,
                "Declared source file differs: " + name,
            )
        models = descriptors()
        require(
            [{k: m[k] for k in DESCRIPTORS} for m in registry["models"]] == models,
            "Registry does not retain all 44 ordered endpoints",
        )
        require(
            registry["source_sha256"] == SOURCE
            and registry["protocol_sha256"] == PROTOCOL
            and registry["qualification_sha256"] == QUALIFICATION
            and registry["qualification"] is False
            and registry["selected_endpoint"] is False,
            "Registry study binding differs",
        )
        require(
            selected["models"] == registry["models"], "Selected model payload differs"
        )
        require(
            execution["actual_rows"] == 34496
            and execution["complete_population"] is True
            and execution["observed_failure_rows_dropped"] == 0
            and execution["role"] == "SELECTION"
            and execution["qualification"] is False
            and execution["registry_sha256"] == REGISTRY
            and execution["rows_sha256"] == ROWS
            and execution["result_sha256"] == SELECTION
            and execution["collection_sha256"] == COLLECTION
            and execution["protocol_sha256"] == PROTOCOL
            and execution["selection_sha256"] is None
            and execution["source"]["manifest_sha256"] == SOURCE
            and execution["model_or_controller_executed_during_analysis"] is False,
            "Prior completed collector receipt does not bind this population",
        )
        require(
            selected["schema"]
            == "hepta.sampled-media-cv-training-analysis.v5.selection"
            and selected["role"] == "SELECTION"
            and selected["actual_requests"] == 34496,
            "Selected result identity differs",
        )
        expected_binding = {
            "source_sha256": SOURCE,
            "registry_sha256": REGISTRY,
            "rows_sha256": ROWS,
            "protocol_sha256": PROTOCOL,
            "models_payload_sha256": identity(registry["models"]),
            "rows_payload_sha256": identity(rows),
            "qualification": False,
            "file_bytes_verified_by_calling_collector": True,
            "file_bytes_reverified_by_pure_module": False,
        }
        require(selected["binding"] == expected_binding, "Selection binding differs")
        require(
            selected["selection_metric"] == "service_only_return_exponential_moment"
            and selected["all_candidates_retained"] is True
            and selected["same_selected_schedule_for_both_metrics"] is True
            and selected["TEST_consumed"] is False
            and selected["old_selection_or_DEV_reused"] is False,
            "Selection role or metric changed",
        )
        phase = "independent_population"
        cases, library = independent_cases(models), independent_library()
        require(
            type(rows) is list and len(rows) == len(cases),
            "Missing or extra actual rows",
        )
        entries = {m["model_id"]: m for m in registry["models"]}
        seen, grouped, failures = set(), {}, 0
        for row, case in zip(rows, cases, strict=True):
            cid = identity(case)
            require(
                row["case"] == case and row["case_id"] == cid and cid not in seen,
                "Actual case/order/seed differs or is duplicated",
            )
            seen.add(cid)
            require(
                row["model_sha256"] == entries[case["model_id"]]["model_sha256"],
                "Actual row endpoint differs",
            )
            require(
                row["failure"] is None
                or isinstance(row["failure"], str)
                and row["failure"],
                "Missing explicit failure field",
            )
            failures += row["failure"] is not None
            for metric in METRICS:
                require(
                    type(row[metric]) in (int, float) and math.isfinite(row[metric]),
                    "A retained return is missing or nonfinite",
                )
            grouped.setdefault((case["model_id"], case["candidate_index"]), {})[
                (case["source_id"], case["draw"])
            ] = row
        require(
            selected["failed_requests_retained"] == failures,
            "Failure denominator differs",
        )
        require(
            set(selected["candidate_statistics"]) == set(entries)
            and set(selected["selected_candidate_indices"]) == set(entries),
            "Candidate/choice model population differs",
        )
        phase = "independent_arithmetic"
        checked, max_scaled_error, decimal_rank_changes = 0, 0.0, []

        def check(actual, reference, label):
            nonlocal checked, max_scaled_error
            require(
                type(reference) in (int, float) and math.isfinite(reference),
                "Nonfinite saved statistic: " + label,
            )
            error = abs(actual - reference) / max(1.0, abs(actual), abs(reference))
            max_scaled_error = max(max_scaled_error, error)
            require(error <= 1e-12, "Recomputed statistic differs: " + label)
            checked += 1

        candidate_rows, choice_rows, choice_map = [], [], {}
        with localcontext() as ctx:
            ctx.prec = 50
            for model in models:
                mid = model["model_id"]
                saved = selected["candidate_statistics"][mid]
                require(len(saved) == 49, "Missing fixed candidate")
                moments_by_candidate, decimal_means = {}, {}
                for index, specification in enumerate(library):
                    cell = grouped[mid, index]
                    require(
                        set(cell) == set(itertools.product(range(8), range(2))),
                        "A candidate lacks exact source/draw coverage",
                    )
                    current = saved[index]
                    require(
                        current["candidate_index"] == index
                        and current["schedule"] == specification["schedule"]
                        and current["required_credits"]
                        == specification["required_credits"]
                        and current["request_count"] == 16
                        and current["failure_count"]
                        == sum(r["failure"] is not None for r in cell.values()),
                        "Candidate descriptor or denominator differs",
                    )
                    summary = {
                        **model,
                        "candidate_index": index,
                        "schedule": json.dumps(specification["schedule"]),
                        "required_credits": specification["required_credits"],
                        "requests": 16,
                        "failures": current["failure_count"],
                    }
                    for metric in METRICS:
                        decimal_sources, binary_sources = [], []
                        for source_id in range(8):
                            values = [
                                cell[source_id, draw][metric] for draw in range(2)
                            ]
                            terms = [
                                (-Decimal(2) * Decimal.from_float(float(v))).exp()
                                for v in values
                            ]
                            decimal_sources.append(sum(terms, Decimal(0)) / Decimal(2))
                            binary_sources.append(
                                math.fsum(math.exp(-2.0 * v) for v in values) / 2.0
                            )
                        require(
                            len(current["source_moments"][metric]) == 8,
                            "Saved source cluster count differs",
                        )
                        for s, moment in enumerate(decimal_sources):
                            check(
                                float(moment),
                                current["source_moments"][metric][s],
                                f"{mid}/{index}/{metric}/source{s}",
                            )
                        mean = sum(decimal_sources, Decimal(0)) / Decimal(8)
                        ce = -mean.ln() / Decimal(2)
                        check(
                            float(mean),
                            current["mean_exponential_moment"][metric],
                            "candidate moment",
                        )
                        check(float(ce), current["CE"][metric], "candidate CE")
                        summary[metric + "_CE"] = float(ce)
                        summary[metric + "_mean_moment"] = float(mean)
                        summary[metric + "_source_moments"] = json.dumps(
                            [float(m) for m in decimal_sources]
                        )
                        if metric == METRICS[0]:
                            moments_by_candidate[index] = (
                                math.fsum(binary_sources) / 8.0
                            )
                            decimal_means[index] = mean
                    candidate_rows.append(summary)
                choices = selected["selected_candidate_indices"][mid]
                require(
                    set(choices) == set(map(str, BUDGETS)),
                    "A model lacks a budget choice",
                )
                choice_map[mid] = {}
                for budget in BUDGETS:
                    affordable = [
                        i
                        for i, spec in enumerate(library)
                        if spec["required_credits"] <= budget
                    ]
                    best = min(affordable, key=lambda i: (moments_by_candidate[i], i))
                    high_precision_best = min(
                        affordable, key=lambda i: (decimal_means[i], i)
                    )
                    require(
                        type(choices[str(budget)]) is int
                        and choices[str(budget)] == best,
                        "Frozen choice differs from independent binary64 argmin/tie-break",
                    )
                    if high_precision_best != best:
                        decimal_rank_changes.append(
                            {
                                "model_id": mid,
                                "budget": budget,
                                "binary64": best,
                                "decimal50": high_precision_best,
                            }
                        )
                    choice_map[mid][str(budget)] = best
                    choice_rows.append(
                        {
                            **model,
                            "budget": budget,
                            "candidate_index": best,
                            "schedule": json.dumps(library[best]["schedule"]),
                            "required_credits": library[best]["required_credits"],
                            "affordable_candidates": len(affordable),
                            "service_CE": float(-decimal_means[best].ln() / Decimal(2)),
                            "exact_binary64_ties": sum(
                                moments_by_candidate[i] == moments_by_candidate[best]
                                for i in affordable
                            ),
                            "decimal50_same_choice": high_precision_best == best,
                        }
                    )
        for filename, values in (
            ("CANDIDATES.csv", candidate_rows),
            ("CHOICES.csv", choice_rows),
        ):
            with (output / filename).open("x", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(values[0]))
                writer.writeheader()
                writer.writerows(values)
        write(output / "INDEPENDENT_CHOICES.json", choice_map)
        for name, (path, pin) in paths.items():
            require(
                sha(path) == pin, "Input changed during independent review: " + name
            )
        require(
            len(candidate_rows) == 2156
            and len(choice_rows) == 220
            and checked == 43120,
            "Arithmetic review population differs",
        )
        result.update(
            status="passed",
            input_pins={name: pin for name, (_, pin) in paths.items()},
            protocol_sha256=PROTOCOL,
            collection_sha256=COLLECTION,
            actual_rows=34496,
            retained_failures=failures,
            source_files_verified=110,
            independently_rebuilt_case_population_sha256=identity(cases),
            independent_library=library,
            affordable_counts_by_budget=dict(
                zip(map(str, BUDGETS), (1, 5, 23, 46, 49), strict=True)
            ),
            candidate_statistics_checked=2156,
            selected_choices_checked=220,
            source_moment_mean_and_CE_comparisons=checked,
            decimal_precision=50,
            max_scaled_decimal_vs_saved_error=max_scaled_error,
            binary64_selector_all_choices_exact=True,
            decimal50_choice_rank_changes=decimal_rank_changes,
            selection_actual_initial_credits=190,
            source_draws_per_candidate=16,
            source_clusters_per_candidate=8,
            selection_CE_is_not_untouched_TEST_performance=True,
            all_input_files_unchanged_at_end=True,
        )
    except BaseException as error:
        result["failure"] = {
            "phase": phase,
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    result["wall_seconds"] = time.perf_counter() - started
    result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["output_files"] = {
        p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in sorted(output.iterdir())
        if p.is_file()
    }
    write(output / "REVIEW.json", result)
    print(
        json.dumps(
            {
                "status": result["status"],
                "review_sha256": sha(output / "REVIEW.json"),
                "actual_rows": result.get("actual_rows"),
                "failure": result.get("failure"),
            },
            allow_nan=False,
        )
    )
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
