"""From published terminal aggregates only. No training, new samples or upstream imports."""
from decimal import Decimal, ROUND_FLOOR, localcontext
from fractions import Fraction as Q
from hashlib import sha1, sha256
from itertools import product
import json
from pathlib import Path
import sys

BASE = Path(__file__).parent
N, SUBMIT = 32768, 23374
MODELS = ("b17", "ball_direct", "ball_adam", "full_mlp_adam")
LAWS = ("learned", "independent")
BETA, TAU = Q(1, 10000), Q(1, 20)
CUT = 10000
MENUS = {"mean": ["1/16", "1/8", "1/4", "1/2", "3/4", "7/8", "15/16"],
         "tail": ["1/32", "1/16", "1/8", "1/4", "1/2", "3/4"]}


def check(condition, context):
    if not condition:
        raise ValueError(context)


def load(folder):
    manifest = json.loads((BASE/"sources.json").read_bytes())
    sources, stamps = {}, {}
    for path, oid in manifest["git_blobs"].items():
        raw = (folder/path).read_bytes()
        check(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == oid, "Git input: "+path)
        stamps[path] = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
        sources[path] = json.loads(raw, parse_float=Decimal)
    summary = sources["ROOT_TERMINAL_SUMMARY.public.json"]
    review = sources["independent_statistics_review/REVIEW.public.json"]["inputs"]
    raw_review = sources["independent_raw_review/RESULT.public.json"]
    for label, path in (("statistics", "STATISTICS.public.json"), ("worker_result", "RESULT.public.json"),
                        ("outer_process", "PROCESS_COST.public.json")):
        check(summary["sources"][label] == stamps[path], "summary link: "+label)
        link = "OUTER_PROCESS_COST" if label == "outer_process" else path
        check(review[link] == stamps[path], "review link: "+label)
    check(review["ROOT_TERMINAL_SUMMARY.public.json"] == stamps["ROOT_TERMINAL_SUMMARY.public.json"],
          "review summary link")
    check(raw_review["producer_result"] == stamps["RESULT.public.json"] and
          raw_review["producer_statistics"] == stamps["STATISTICS.public.json"], "raw review links")
    check(sources["PROCESS_COST.public.json"]["worker_result"] == stamps["RESULT.public.json"],
          "outer receipt")
    return sources


def index(rows, names, expected):
    result = {tuple(x[k] for k in names): x for x in rows}
    check(len(result) == len(rows) and set(result) == set(expected), "unique complete keys")
    return result


def mixture(c):
    """Fold at precision 80, with the original denominator for every zeroed subset."""
    kind = "tail" if c["coordinate"] == "tail" else "mean"
    weights = MENUS[kind]
    size = len(weights)
    check(c["count"] == N and c["precision"] == 80 and c["rounding"] == "Decimal ROUND_FLOOR",
          "precision, rows")
    check(c["bet_fractions"] == weights and Q(c["alpha"]) == BETA and Q(c["threshold"]) == CUT
          and Q(c["target"]) == (2*TAU if kind == "tail" else BETA), "menu or targets")
    terms = list(map(Decimal, c["component_lower"]))
    check(len(terms) == size and Q(c["component_cap"]) == size*CUT and
          all(0 < x <= size*CUT and len(x.as_tuple().digits) <= 80 for x in terms), "component")
    true_sum = sum(map(Q, terms))
    with localcontext() as ctx:
        ctx.prec, ctx.rounding = 80, ROUND_FLOOR
        counts = [0]*(size+1)
        first_loss = size
        for mask in product((True, False), repeat=size):
            value = sum((x for x, use in zip(terms, mask) if use), Decimal(0))/size
            zeros = mask.count(False)
            if zeros == 0:
                measured = Decimal(c["mixture_lower"])
                check(value == measured and Q(value)*size <= true_sum, "terminal lower value")
                check(c["passed"] is (value >= CUT), "terminal pass")
            if value >= CUT:
                counts[zeros] += 1
            else:
                first_loss = min(first_loss, zeros)
        once = Decimal(true_sum.numerator)/Decimal(true_sum.denominator*size)
        gap = (Q(once)-Q(measured))/(Q(10)**(measured.adjusted()-79))
        check(gap.denominator == 1 and gap >= 0, "rounding unit")
    return [int(gap), first_loss, sum(counts)]


def process_check(doc, summary, budget, stat_review, raw, process, review_process):
    actors, count, ends = doc["Actor_counts"], doc["counts"], doc["evaluation_counts"]
    check(doc["completed"] and doc["fixed_endpoint_only"] and not doc["pass_latching"] and
          not doc["production_eligible"] and doc["declared_model_and_sampling_premises_required"],
          "scope")
    check(doc["candidate_frozen_unix_ns"] < doc["holdout_started_unix_ns"] < process["ended_unix_ns"],
          "reported time order")
    check(doc["new_training"] == doc["old_raw_world_reads_during_run"] == doc["full_PMF_flows"] ==
          doc["source_and_checkpoint_writes"] == 0 and doc["new_entropy_acquisitions"] == 1,
          "declared operations")
    check(count["generator_returns"] == count["generator_attempts"] == count["worlds_complete"] ==
          raw["world_records"] == N and count["root_submit_worlds"] == SUBMIT, "world counts")
    check(doc["entropy_identity"]["bytes"] == 16*N and count["rng_choices"] == N*6, "world budget")
    check(summary["observed_worlds"] == {"IID": 0, "OOD": N}, "scope counts")
    check(0 <= SUBMIT <= N and count["duplicate_worlds_retained"] == raw["duplicates_retained"] == 0,
          "counts")
    for model in (*MODELS, "e6"):
        check(actors[model+"_predict_attempts"] == actors[model+"_predict_returns"] ==
              raw["prediction_counts"][model] == (N if model == "e6" else SUBMIT), "predictions")
    for law in LAWS:
        check(ends[law+"_endpoint_attempts"] == ends[law+"_endpoint_returns"] == SUBMIT, "terminals")
    total = N+4*SUBMIT
    check(total == summary["fresh_full_Actor_returns"] == raw["full_saved_prediction_records"]
          and 50*total == raw["F64_words_decoded"], "word totals")
    check(2*SUBMIT == summary["fresh_endpoint_returns"] == raw["saved_endpoint_records"], "endpoints")
    checks = stat_review["checks"]
    updates = (7*8+6*2)*N
    check(checks["directed_component_updates"] == updates and checks["final_coordinates_exactly_replayed"]
          == 10 and checks["observation_chunks"] == checks["intermediate_checkpoints_exactly_replayed"]
          == raw["complete_observation_chunks"] == N//256, "reviewed coverage counts")
    max_work = budget["resource_proposal"]
    for k, n in {"all_predict_max": 5*N, "candidate_predict_max": 4*N, "parent_predict": N,
                 "complete_prediction_words": 6+1+33+9+1, "endpoint_calls_max": 2*N,
                 "full_prediction_numeric_bytes_max": 5*N*50*8, "mixture_component_updates": updates,
                 "uncompressed_observation_cap_bytes": 512*2**20, "flush_interval": 256,
                 "wall_cap_seconds": 3600, "whole_process_CPU_cap_seconds": 1800}.items():
        check(max_work[k] == n, k)
    actual = doc["uncompressed_observation_bytes"]
    check(50*total*8 <= actual == raw["uncompressed_observation_bytes"] ==
          checks["uncompressed_observation_bytes"] <= 512*2**20, "bytes")
    check(process == summary["outer_process"] and process["attempt_count"] == 1
          and process["returncode"] == 0 and process["successful_complete_process"] and
          not process["wall_timeout"] and process["freeze"] == doc["freeze"], "outer gate")
    cpu, wall = process["worker_CPU_including_import_and_exit"], process["wall_seconds"]
    check(0 < cpu == stat_review["observed_original_process_CPU_seconds"] <
          process["hard_child_RLIMIT_CPU_seconds"] == 1800, "outer CPU")
    check(0 < wall == stat_review["observed_original_process_wall_seconds"] <
          process["subprocess_wall_timeout_seconds"] == 3600, "outer wall")
    check(doc["CPU_seconds"] == summary["nested_worker_CPU_seconds"] <= cpu and
          doc["wall_seconds"] == summary["nested_worker_wall_seconds"] <= wall, "nested times")
    check(review_process["returncode"] == 0 and review_process["new_model_calls"] ==
          review_process["new_native_calls"] == review_process["new_worlds"] == 0, "review cost")
    return dict(worlds=N, root_eligible=SUBMIT, evaluations=2*SUBMIT, predictions=total,
                words=total*50, numeric_bytes=total*400, updates=updates, chunks=N//256,
                observed_bytes=actual, remaining_bytes=512*2**20-actual,
                CPU_seconds=str(cpu), wall_seconds=str(wall), CPU_room=str(1800-cpu),
                wall_room=str(3600-wall), separate_review_CPU_seconds=str(review_process["child_CPU_seconds"]),
                separate_review_wall_seconds=str(review_process["wall_seconds"]))

def evaluate(sources):
    doc = sources["RESULT.public.json"]
    stats = sources["STATISTICS.public.json"]
    summary = sources["ROOT_TERMINAL_SUMMARY.public.json"]
    review = sources["independent_statistics_review/REVIEW.public.json"]
    budget = sources["PRE_FROZEN_BUDGET.public.json"]
    raw = sources["independent_raw_review/RESULT.public.json"]
    process = sources["PROCESS_COST.public.json"]
    review_process = sources["independent_statistics_review/PROCESS_COST.public.json"]
    fees = sources["AUXILIARY_COST.public.json"]
    resources = process_check(doc, summary, budget, review, raw, process, review_process)
    plan = budget["fixed_sample_proposal"]
    check(plan["coordinates"] == stats["family_size"] == summary["family_size"] == 10 and
          stats["count"] == N and stats["complete"] and not stats["pass_latching"] and
          stats["final_endpoint_only"] and not stats["production_eligible"] and not
          stats["auxiliary_compute_priced_in_original_J"], "ten final coordinates only")
    check(plan["OOD"] == N and plan["IID"] == 0 and plan["entropy_bytes"] == 16*N and
          plan["four_proposals"] == list(MODELS) and plan["laws"] == list(LAWS) and
          plan["only_final_endpoint"] and not plan["early_success_or_futility_stopping"],
          "predeclared design")
    check(plan["mean_bets"] == MENUS["mean"] and plan["tail_bets"] == MENUS["tail"] and
          Q(plan["mean_target"]) == Q(plan["coordinate_alpha"]) == BETA and
          Q(plan["tail_target"]) == 2*TAU, "predeclared menus")
    ledger = budget["error_ledger"]
    old, charge = Q(ledger["old_exact_upper"]), BETA*plan["coordinates"]
    combined = old+charge
    check(old == Q(review["previous_ledger_upper"]) and charge == Q(ledger["new_family_alpha"]) and
          all(Q(a["family_alpha"]) == charge for a in (plan, stats, summary, review)), "ledger inputs")
    check(combined == Q(ledger["total_exact_upper"]) == Q(summary["total_error_upper"]) ==
          Q(review["combined_ledger_upper"]) < Q(1, 20) and
          Q(ledger["remaining_to_005"]) == Q(1, 20)-combined, "ledger sum")
    check(0 < old and charge == Q("1/1000"), "family cost")
    coords = list(product((*MODELS, "tail"), LAWS))
    records = index(stats["coordinates"], ("coordinate", "law"), coords)
    others = index(review["coordinate_summary"], ("coordinate", "law"), coords)
    arms = index(summary["rows"], ("proposal", "law"), product(MODELS, LAWS))
    quality = index(stats["quality"], ("proposal",), product(MODELS))
    check(quality == index(summary["quality_passes"], ("proposal",), product(MODELS)), "summary rules")
    costs = index(fees["rows"], ("label",), product(MODELS))
    check(fees["observed_n"] == N and fees["observed_root_SUBMIT_count"] == SUBMIT and
          fees["sources"]["models"] == doc["models"], "cost identities")
    folds, passes = {}, {}
    for key, c in records.items():
        name, law = key
        label = name+"/"+law
        folds[label] = mixture(c)
        econ = others[key]
        check(c["mixture_lower"] == econ["evidence_lower"] and c["empirical_mean"] == econ["mean_exact"]
              and c["passed"] == econ["passed"], "independent statistical record")
        passes[key] = Decimal(c["mixture_lower"]) >= CUT
        if name == "tail":
            tail = summary["tail"][law]
            check(tail["mixture_evalue_lower"] == c["mixture_lower"] and
                  tail["parent_OOD_root_tail_exact"] == c["empirical_mean"] and
                  0 <= Q(c["empirical_mean"]) <= Q(SUBMIT, N) and
                  tail["population_tail_test_passed"] == passes[key], "shared parent")
    approved = []
    tails, gains, extra = {}, {}, {}
    parent = {law: Q(records["tail", law]["empirical_mean"]) for law in LAWS}
    for model in MODELS:
        q, cost = quality[model,], costs[model,]
        ok = all(passes[key, law] for key in (model, "tail") for law in LAWS)
        if ok:
            approved.append(model)
        check(ok == q["conditional_model_quality_pass"] ==
              q["cohort_non_degradation_and_pooled_strict_improvement"] ==
              cost["registered_beta_lower_applicable"], "both laws and both tails")
        def lower(v):
            return dict(J=str(v), calls="0", mean=str(v), risk="0") if ok else None
        check(q["OOD_improvement_lower"] == lower(BETA) and
              q["pooled_improvement_lower"] == lower(BETA/2), "quality lower terms")
        ns = doc["Actor_counts"][model+"_predict_CPU_ns"]
        use = Q(ns, 10**9*N)
        check(cost["complete_child_predict_returns"] == SUBMIT and
              Q(cost["child_predict_CPU_per_OOD_world_exact"]) == use and
              Q(cost["whole_child_predict_CPU_seconds"]) == N*use, "conditional compute denominator")
        check(cost["conditional_beta_break_even_exact"] == (str(BETA/use) if ok else None),
              "registered compute quotient")
        extra[model] = str(use)
        for law in LAWS:
            item = arms[model, law]
            c = records[model, law]
            label = model+"/"+law
            check(item["conditional_model_quality_pass"] == ok and
                  item["registered_OOD_lower"] == lower(BETA) and
                  item["registered_equal_mixture_lower"] == lower(BETA/2) and
                  item["mixture_evalue_lower"] == c["mixture_lower"], "row decision")
            g = Q(c["empirical_mean"])
            counts = item["sign_counts"]
            check(counts == q["sign_counts"][law] and sum(counts.values()) == N and
                  min(counts.values()) >= 0 and counts["positive"]+counts["negative"] ==
                  raw["side_changes"][model] <= SUBMIT, "signs versus changed sides")
            check(-2*counts["negative"] <= g*N <= 2*counts["positive"] and
                  Q(q["empirical_OOD_mean"][law]) == g, "necessary mean range")
            child = parent[law]-g/2
            check(Q(1, 10) < parent[law] <= Q(SUBMIT, N) and Q(1, 10) < child <= Q(SUBMIT, N)
                  and child == Q(item["candidate_OOD_root_tail_exact"]) ==
                  Q(raw["empirical_child_root_tail_means"][law][model]), "child root mass")
            check(Q(item["OOD_mean_delta_exact"]) == Q(item["empirical_OOD_J_delta_exact"]) == g and
                  Q(item["equal_mixture_mean_delta_exact"]) ==
                  Q(item["empirical_equal_mixture_J_delta_exact"]) == g/2 and
                  Q(item["calls_delta_exact"]) == Q(item["empirical_OOD_and_equal_mixture_risk_delta_exact"])
                  == 0, "empirical identities")
            rate = cost["empirical_gain_break_even"][law]
            check(Q(rate["gain_exact"]) == g and
                  rate["break_even_exact"] == (str(g/use) if g > 0 else None),
                  "empirical compute quotient")
            tails[label], gains[label] = str(child), str(g)
    check(len(approved) == doc["conditional_model_passes"] == 3 and
          approved == review["conditional_graph_passes"] and
          [m for m in MODELS if m not in approved] == review["failed_graphs"], "final arm set")
    return dict(scope="terminal_public_aggregates_only", passing=approved,
                coordinate_checks=folds, family_charge=str(charge), combined=str(combined),
                room=str(Q(1, 20)-combined), resources=resources,
                exact_empirical_gains=gains, child_root_fractions=tails,
                additional_child_CPU_seconds_per_OOD_world=extra)


if __name__ == "__main__":
    print(json.dumps(evaluate(load(Path(sys.argv[1]))), indent=2, sort_keys=True))
