"""Predeclared frontier versus exhaustive independent-reference qualification."""
from dataclasses import asdict
from decimal import Decimal, localcontext
import csv
import gzip
import io
import json
from pathlib import Path
import time

from frontier_solver import (WORDS, VERTICES, GUARD, FrozenDriver, parse_export,
    full_context_enumeration, evaluate_complete_policy, solve_frontier,
    combine_contexts, eligibility)
from decimal_enumeration import Enumerator

NUMERICAL_TOLERANCE = 2e-12
BASELINE_RANK = 118098


def encode(value):
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def save(path, data):
    path.write_text(json.dumps(data, default=encode, ensure_ascii=False, indent=2)+"\n")


def candidate_id(name, left, right):
    return name+":original" if left is None else f"{name}:v:{left:03d}:{right:03d}"


def row(rank, name, left_index, right_index, left, right, baseline):
    result = combine_contexts(left, right)
    result.update(rank=rank, model=name, left=left_index, right=right_index,
        candidate_id=candidate_id(name, left_index, right_index),
        context_moments=(left.moment, right.moment))
    result.update(eligibility(result, baseline, is_baseline=rank == BASELINE_RANK))
    return result


def all_rows(points, originals, baseline):
    rank = 0
    for name in ("anchor", "selected"):
        for i, left in enumerate(points[name][0]):
            for j, right in enumerate(points[name][1]):
                yield row(rank, name, i, j, left, right, baseline)
                rank += 1
    for name in ("anchor", "selected"):
        yield row(rank, name, None, None, *originals[name], baseline)
        rank += 1
    if rank != 118100:
        raise AssertionError("all 118100 candidate identities must be retained")


def better(candidate, incumbent):
    return candidate["eligible"] and (incumbent is None or
        (candidate["ndu_order_moment"], candidate["rank"])
        < (incumbent["ndu_order_moment"], incumbent["rank"]))


def reference_artifact(reference):
    return [{"points": context["points"], "original": context["original"],
        "subtree_points": [{"node_key": address[0], "word": address[1],
            "value": value[0], "moment": value[1]} for address, value in context["subtrees"].items()],
        "maximum_path_mass_error": context["maximum_path_mass_error"],
        "maximum_external_assembly_difference": context["maximum_external_assembly_difference"]}
        for context in reference]


def compiled_policy(candidate, contexts):
    selected = contexts[candidate["model"]]
    tables = []
    for index, context in enumerate(selected):
        word_index = candidate["left"] if index == 0 else candidate["right"]
        word = None if word_index is None else WORDS[word_index]
        positions = {key: p for p, key in enumerate(context.decision_keys)}
        table = {}
        for key, node in context.nodes.items():
            table[key] = list(node.original_policy if word is None
                else (1., 0., 0.) if node.generation == 2 else VERTICES[word[positions[key]]])
        tables.append({"context": index, "word_index": word_index, "word": word,
                       "decision_keys": context.decision_keys, "probabilities_by_visible_key": table})
    return {"candidate_id": candidate["candidate_id"], "rank": candidate["rank"],
            "model": candidate["model"], "contexts": tables}


def run(data, driver_module, output_directory):
    """No data-dependent hyperparameter adjustment; keep records on failure."""
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = {"passed": False, "stage": "parse", "failures": [], "total_candidates_expected": 118100,
              "engineering_guard": GUARD, "outward_rounded_machine_proof_claimed": False}
    try:
        _run(data, driver_module, output, report)
    except Exception as error:
        import traceback
        report["exception"] = {"type": type(error).__name__, "reason": str(error),
                               "traceback": traceback.format_exc()}
        report["failures"].append("qualification exception")
    finally:
        report["wall_seconds"] = time.monotonic()-started
        save(output/"MATH_QUALIFICATION.json", report)
    return report


def _run(data, driver_module, output, report):
    contexts = parse_export(data)
    driver = FrozenDriver(driver_module)
    points, originals, frontiers, frontier_records = {}, {}, {}, {}
    report["stage"] = "production enumeration and conservative frontier"
    for name in ("anchor", "selected"):
        points[name], originals[name], frontiers[name], frontier_records[name] = [], [], [], []
        for context in contexts[name]:
            points[name].append(full_context_enumeration(context, driver))
            originals[name].append(evaluate_complete_policy(context, driver))
            frontier, records = solve_frontier(context, driver)
            frontiers[name].append(frontier)
            frontier_records[name].append(records)
            by_word = {point.word: point for point in points[name][-1]}
            if any(point != by_word[point.word] for point in frontier):
                raise AssertionError("production frontier differs from complete-policy reverse traversal")
    save(output/"CONTEXT_CANDIDATES.json", {name: [
        {"context": context.index, "decision_keys": context.decision_keys,
         "candidates": [asdict(p) for p in points[name][context.index]],
         "original": asdict(originals[name][context.index])}
        for context in contexts[name]] for name in ("anchor", "selected")})
    save(output/"FRONTIER_RECORDS.json", frontier_records)
    baseline = combine_contexts(*originals["anchor"])
    report["baseline"] = baseline
    original_binding = []
    for model in data["models"]:
        numerical = combine_contexts(*originals[model["name"]])
        reference = model["original_complete_policy_metrics"]
        errors = {field: abs(numerical[field]-reference[source]) for field, source in
            (("ndu", "recursive_ndu"), ("net_ce", "external_net_ce"),
             ("mean_work", "mean_physical_work"))}
        if max(errors.values()) > NUMERICAL_TOLERANCE:
            report["failures"].append("an original complete policy differs from its actual physical export")
        original_binding.append({"model": model["name"], "maximum_errors": errors})
    report["original_complete_policy_binding"] = original_binding
    report["frozen_original_driver_calls"] = driver.calls
    report["model_identities"] = [{key: model[key] for key in
        ("name", "model_id", "parameter_sha256", "original_policy_id")} for model in data["models"]]
    report["context_candidate_counts"] = {name: [len(c) for c in points[name]] for name in points}
    report["context_frontier_counts"] = {name: [len(c) for c in frontiers[name]] for name in frontiers}
    report["stage"] = "independent Decimal enumeration"
    references, enumerators = {}, {}
    maximum_context_errors = {"value": 0., "moment": 0., "work": 0.}
    checked_deletions = 0
    for precision in (90, 120):
        enumerator = Enumerator(precision)
        enumerators[precision] = enumerator
        references[precision] = {name: [enumerator.context(c) for c in contexts[name]]
                                 for name in ("anchor", "selected")}
        save(output/f"DECIMAL{precision}_CONTEXT_CANDIDATES.json", {name:
            reference_artifact(references[precision][name]) for name in ("anchor", "selected")})
        for name in ("anchor", "selected"):
            for index in range(2):
                reference = references[precision][name][index]
                pairs = list(zip(points[name][index], reference["points"]))
                pairs.append((originals[name][index], reference["original"]))
                for f64, decimal in pairs:
                    for field in maximum_context_errors:
                        error = abs(getattr(f64, field)-float(decimal[field]))
                        maximum_context_errors[field] = max(maximum_context_errors[field], error)
                        if error > NUMERICAL_TOLERANCE:
                            report["failures"].append(f"{precision}-digit context {field} disagreement")
                for deletion in frontier_records[name][index]["deletions"]:
                    a = reference["subtrees"][(deletion["node_key"], tuple(deletion["deleted_word"]))]
                    b = reference["subtrees"][(deletion["node_key"], tuple(deletion["witness_word"]))]
                    if not (b[0] > a[0] and b[1] < a[1]):
                        report["failures"].append(f"{precision}-digit Pareto witness disagreement")
                    checked_deletions += 1
    report["maximum_context_errors"] = maximum_context_errors
    report["pareto_witnesses_checked_across_precisions"] = checked_deletions
    report["decimal_original_implicit_solves"] = {str(p): e.implicit_solves for p, e in enumerators.items()}
    _compare_roots(data, contexts, points, originals, frontiers, baseline,
                   references, enumerators, output, report)


def _compare_roots(data, contexts, points, originals, frontiers, baseline,
                   references, enumerators, output, report):
    report["stage"] = "all 118100 root candidates and independent joint constraints"
    baseline_moment = baseline["moment"]
    word_index = {word: index for index, word in enumerate(WORDS)}
    dp_best, dp_count = None, 0
    for model_index, name in enumerate(("anchor", "selected")):
        for left in frontiers[name][0]:
            for right in frontiers[name][1]:
                i, j = word_index[left.word], word_index[right.word]
                candidate = row(model_index*59049+i*243+j, name, i, j, left, right, baseline_moment)
                dp_count += 1
                if better(candidate, dp_best):
                    dp_best = candidate
    for model_index, name in enumerate(("anchor", "selected")):
        candidate = row(BASELINE_RANK+model_index, name, None, None, *originals[name], baseline_moment)
        dp_count += 1
        if better(candidate, dp_best):
            dp_best = candidate
    reference_baselines = {precision: enumerators[precision].joint(
        references[precision]["anchor"][0]["original"],
        references[precision]["anchor"][1]["original"])["moment"] for precision in (90, 120)}
    reference_iterators = {p: enumerators[p].joint_candidates(references[p]) for p in (90, 120)}
    reference_best, reference_feasible = {90: None, 120: None}, {90: 0, 120: 0}
    ref_runner_up = {90: None, 120: None}
    full_best, best_external = None, None
    count = ambiguous_count = eligibility_disagreements = precision_disagreements = 0
    feasible_by_model = {"anchor": 0, "selected": 0}
    minimum_nonbaseline_separation = float("inf")
    maximum_root_errors = {"ndu_order_moment": 0., "moment": 0., "mean_work": 0.}
    maximum_cross_precision_difference = Decimal(0)
    cross_context_example, ambiguous_examples = None, []
    fields = ["rank", "candidate_id", "model", "left", "right", "ndu", "ndu_order_moment",
              "moment", "net_ce", "mean_work", "maximum_work", "eligible", "guard_ambiguous",
              "moment_minus_baseline", "reference90_feasible", "reference120_feasible"]
    with (output/"ALL_ROOT_CANDIDATES.csv.gz").open("wb") as raw:
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as text:
                writer = csv.DictWriter(text, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                for candidate in all_rows(points, originals, baseline_moment):
                    count += 1
                    reference_rows = {}
                    for precision in (90, 120):
                        rank, name, left, right, values = next(reference_iterators[precision])
                        if (rank, name, left, right) != (candidate["rank"], candidate["model"],
                                                       candidate["left"], candidate["right"]):
                            raise AssertionError("independent enumerators disagree on candidate identity")
                        feasible = rank == BASELINE_RANK or values["moment"] <= reference_baselines[precision]
                        reference_feasible[precision] += int(feasible)
                        candidate[f"reference{precision}_feasible"] = feasible
                        reference_rows[precision] = values
                        if candidate["eligible"] != feasible:
                            eligibility_disagreements += 1
                        for field in maximum_root_errors:
                            error = abs(candidate[field]-float(values[field]))
                            maximum_root_errors[field] = max(maximum_root_errors[field], error)
                        if feasible:
                            current = {"rank": rank, "candidate_id": candidate["candidate_id"], **values}
                            old = reference_best[precision]
                            if old is None or (current["ndu_order_moment"], rank) < (old["ndu_order_moment"], old["rank"]):
                                ref_runner_up[precision] = old
                                reference_best[precision] = current
                            elif ref_runner_up[precision] is None or (
                                    current["ndu_order_moment"], rank) < (
                                    ref_runner_up[precision]["ndu_order_moment"], ref_runner_up[precision]["rank"]):
                                ref_runner_up[precision] = current
                    if candidate["reference90_feasible"] != candidate["reference120_feasible"]:
                        precision_disagreements += 1
                    for field in maximum_root_errors:
                        difference = abs(reference_rows[90][field]-reference_rows[120][field])
                        maximum_cross_precision_difference = max(maximum_cross_precision_difference, difference)
                    if candidate["rank"] != BASELINE_RANK:
                        minimum_nonbaseline_separation = min(minimum_nonbaseline_separation,
                            abs(candidate["moment_minus_baseline"]))
                    if candidate["guard_ambiguous"]:
                        ambiguous_count += 1
                        if len(ambiguous_examples) < 20:
                            ambiguous_examples.append(dict(candidate))
                    if candidate["eligible"]:
                        feasible_by_model[candidate["model"]] += 1
                        if better(candidate, full_best):
                            full_best = dict(candidate)
                        if best_external is None or (candidate["moment"], candidate["rank"]) < (
                                best_external["moment"], best_external["rank"]):
                            best_external = dict(candidate)
                        if cross_context_example is None and any(
                            candidate["context_moments"][i] > originals["anchor"][i].moment+GUARD
                                for i in range(2)):
                            cross_context_example = {"candidate_id": candidate["candidate_id"],
                                "context_moments": candidate["context_moments"],
                                "baseline_context_moments": [p.moment for p in originals["anchor"]],
                                "root_moment": candidate["moment"], "baseline_root_moment": baseline_moment}
                    writer.writerow(candidate)
    for iterator in reference_iterators.values():
        if next(iterator, None) is not None:
            raise AssertionError("the independent candidate stream has extra policies")
    if count != 118100 or full_best is None or dp_best is None:
        raise AssertionError("the complete candidate universe or baseline is missing")
    if ambiguous_count:
        report["failures"].append("nonbaseline candidates entered the predeclared moment guard band")
    if eligibility_disagreements or precision_disagreements:
        report["failures"].append("candidate feasibility differs across production or reference arithmetic")
    if dp_best["rank"] != full_best["rank"]:
        report["failures"].append("Pareto DP winner differs from unpruned full enumeration")
    if any(reference_best[p]["rank"] != full_best["rank"] for p in (90, 120)):
        report["failures"].append("high-precision winner differs from the production selected identity")
    if max(maximum_root_errors.values()) > NUMERICAL_TOLERANCE:
        report["failures"].append("high-precision root values differ beyond the fixed tolerance")
    if maximum_cross_precision_difference > Decimal("1e-75"):
        report["failures"].append("90-digit and 120-digit reference values disagree")
    report.update(stage="complete", total_candidates_retained=count,
        eligible_candidates_by_model=feasible_by_model,
        nonbaseline_guard_count=ambiguous_count, guard_examples=ambiguous_examples,
        minimum_nonbaseline_moment_separation=minimum_nonbaseline_separation,
        eligibility_disagreement_count=eligibility_disagreements,
        precision_feasibility_disagreement_count=precision_disagreements,
        maximum_root_errors=maximum_root_errors,
        maximum_cross_precision_difference=maximum_cross_precision_difference,
        pareto_root_candidates_examined=dp_count, pareto_winner=dp_best,
        complete_enumeration_winner=full_best, lowest_external_moment_candidate=best_external,
        joint_constraint_only_feasible_example=cross_context_example,
        reference_feasible_counts=reference_feasible, reference_winners=reference_best,
        reference_runners_up=ref_runner_up)
    report["failures"] = sorted(set(report["failures"]))
    report["passed"] = not report["failures"]
    fallback = row(BASELINE_RANK, "anchor", None, None, *originals["anchor"], baseline_moment)
    selected = full_best if report["passed"] else fallback
    policy = compiled_policy(selected, contexts)
    model_source = next(model for model in data["models"] if model["name"] == selected["model"])
    policy.update(model_id=model_source["model_id"], parameter_sha256=model_source["parameter_sha256"],
                  qualification_passed=report["passed"], baseline_fallback=not report["passed"])
    save(output/"SELECTED_POLICY.json", policy)
    report["selected_policy"] = {k: v for k, v in policy.items() if k != "contexts"}
