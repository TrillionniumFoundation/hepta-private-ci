"""One frozen exact qualification; all fixtures and objective values retained."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from exact_count_history import integral, replay
from mixture_fit import EvidenceRow, derivative, fit
from path_evidence import evidence as path_evidence


def serial(value):
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(v) for v in value]
    return value


def identities(protocol):
    return {name: {"bytes": (ROOT/name).stat().st_size,
                   "sha256": sha256((ROOT/name).read_bytes()).hexdigest()}
            for name in protocol["inputs"]}


def count_evidence(history):
    state = replay(history, 5)
    t, ht = state.cursor, max(0, state.cursor-1)
    low, high = Fraction(), Fraction()
    for _, switches, correct, coefficient in state.rows:
        p = integral(correct, t-correct, True)
        h = integral(switches, ht-switches, False)
        hx = integral(switches+1, ht-switches, False)
        low += Fraction(coefficient, 2)*p*(2*h-4*hx)
        high += Fraction(coefficient, 2)*p*4*hx
    return low, high


def independent_product(rows, word, scale):
    result = Fraction(1)
    for row in rows:
        observation = (Fraction(scale-word, scale)*row.low
                       +Fraction(word, scale)*row.high)
        for _ in range(row.multiplicity):
            result *= observation
    return result


def brute_case(rows, bits, incumbent, label):
    scale = 1 << bits
    grid = [(word, independent_product(rows, word, scale))
            for word in range(scale//4, 3*scale//4+1)]
    best = max(value for _, value in grid)
    expected = min((word for word, value in grid if value == best),
                   key=lambda word: (abs(word-incumbent), word))
    actual = fit(rows, incumbent, bits)
    if actual["word"] != expected or actual["likelihood"] != best:
        raise AssertionError("complete exact-grid optimum: "+label)
    if len(actual["sign_queries"]) > bits+1:
        raise AssertionError("bounded monotone search")
    return {"label": label, "bits": bits, "incumbent": incumbent,
            "actual": actual, "expected": expected, "grid": grid,
            "rows": [(row.low, row.high, row.multiplicity) for row in rows]}


def main(protocol):
    start = time.perf_counter()
    cpu_start = time.process_time()
    before = identities(protocol)
    if before != protocol["inputs"]:
        raise ValueError("frozen source identity")
    evidence_rows, catalog, paths = [], {}, 0
    for t in range(6):
        for history in product((-1, 1), repeat=t):
            actual = count_evidence(history)
            expected, used = path_evidence(history)
            if actual != expected or any(not 0 < x <= 1 for x in actual):
                raise AssertionError("independent continuous component evidence")
            paths += used
            catalog[history] = actual
            evidence_rows.append({"history": history, "count_reference": actual,
                                  "independent_path_integral": expected, "hidden_paths": used})
    datasets = {}
    for data in protocol["datasets"]:
        rows = tuple(EvidenceRow(*catalog[tuple(history)], count)
                     for history, count in data["rows"])
        datasets[data["id"]] = rows
    small, total_grid = [], 0
    for bits in protocol["small_grid_bits"]:
        for label, rows in datasets.items():
            item = brute_case(rows, bits, (1 << bits)//2, label)
            total_grid += len(item["grid"])
            small.append(item)
    tie_rows = (EvidenceRow(Fraction(1, 3), Fraction(2, 3), 1),
                EvidenceRow(Fraction(31, 48), Fraction(5, 16), 1))
    for incumbent, expected in ((6, 7), (9, 8)):
        item = brute_case(tie_rows, 4, incumbent, "exact_tie")
        if item["actual"]["word"] != expected:
            raise AssertionError("equal likelihood must prefer nearer incumbent")
        total_grid += len(item["grid"])
        small.append(item)
    q24 = []
    scale = 1 << 24
    for label, root in (("interior_half", Fraction(1, 2)),
                        ("interior_off_grid", Fraction(137, 235))):
        rows = datasets[label]
        actual = fit(rows, scale//2)
        lower = (root*scale).numerator//(root*scale).denominator
        adjacent = sorted(set((lower, lower if root*scale == lower else lower+1)))
        values = [(word, independent_product(rows, word, scale)) for word in adjacent]
        expected = min((word for word, value in values if value == max(v for _, v in values)),
                       key=lambda word: (abs(word-scale//2), word))
        if actual["word"] != expected or derivative(rows, root) != 0:
            raise AssertionError("closed-form stationary point and Q24 neighbors")
        if len(actual["sign_queries"]) > 25:
            raise AssertionError("Q24 search query limit")
        q24.append({"label": label, "actual": actual, "analytic_root": root,
                    "exact_neighbor_objectives": values, "expected": expected})
    for label, incumbent, expected in (("low_boundary", scale//2, scale//4),
                                        ("high_boundary", scale//2, 3*scale//4),
                                        ("flat", scale//4+17, scale//4+17)):
        actual = fit(datasets[label], incumbent)
        if actual["word"] != expected:
            raise AssertionError("Q24 boundary or uninformative preservation")
        q24.append({"label": label, "actual": actual, "incumbent": incumbent,
                    "expected": expected})
    a, b = catalog[(-1, -1, -1)], catalog[(-1, -1, -1, 1)]
    if a != (Fraction(29, 144), Fraction(23, 144)) or b != (Fraction(89, 1440), Fraction(94, 1440)):
        raise AssertionError("closed-form conditional-loss counterexample")
    mixture = Fraction(1, 2)
    za, zb = a[0]+mixture*(a[1]-a[0]), b[0]+mixture*(b[1]-b[0])
    conditional_curvature = -((a[1]-a[0])/za)**2+((b[1]-b[0])/zb)**2
    whole_curvature = ((b[1]-b[0])/zb)**2
    if conditional_curvature != Fraction(-284501, 5659641) or whole_curvature <= 0:
        raise AssertionError("conditional curvature differs from complete episode")
    mixture = Fraction(2, 3)
    first, second = 1/(11-mixture), 1/(11-mixture)**2
    logit_curvature = mixture**2*(1-mixture)**2*second+mixture*(1-mixture)*(1-2*mixture)*first
    if logit_curvature != Fraction(-58, 8649):
        raise AssertionError("convexity cannot transfer to logit coordinates")
    prefix_actual = fit(datasets["overlap_objective_counterexample"], scale//2)
    full_actual = fit((EvidenceRow(*catalog[(-1, -1, -1, 1)], 1),), scale//2)
    if prefix_actual["word"] != scale//4 or full_actual["word"] != 3*scale//4:
        raise AssertionError("prefix double-counting reverses chosen boundary")
    invalid = [
        ((), 8, 4),
        ((EvidenceRow(Fraction(), Fraction(1, 2), 1),), 8, 4),
        ((EvidenceRow(Fraction(1, 2), Fraction(2), 1),), 8, 4),
        ((EvidenceRow(0.5, Fraction(1, 2), 1),), 8, 4),
        ((EvidenceRow(Fraction(1, 2), Fraction(1, 2), True),), 8, 4),
        ((EvidenceRow(Fraction(1, 2), Fraction(1, 2), -1),), 8, 4),
        ((EvidenceRow(Fraction(1, 2), Fraction(1, 2), 257),), 8, 4),
        (datasets["flat"], 8, True),
        (datasets["flat"], 8, 25),
        (datasets["flat"], 0, 4),
    ]
    rejected = []
    for index, args in enumerate(invalid):
        try:
            fit(*args)
        except ValueError as error:
            rejected.append({"case": index, "error": str(error)})
        else:
            raise AssertionError("invalid reference input accepted")
    after = identities(protocol)
    counts = {"histories": len(evidence_rows), "component_evidence_checks": 2*len(evidence_rows),
              "hidden_paths_including_seed": paths, "small_grid_fits": len(small),
              "exhaustive_grid_objectives": total_grid, "q24_closed_form_or_boundary_fits": len(q24),
              "rejected_inputs": len(rejected), "doublecount_boundary_fits": 2,
              "curvature_counterexamples": 2, "new_observations": 0,
              "HIA_or_native_calls": 0, "owner_adoptions": 0}
    if counts != protocol["expected_counts"] or before != after:
        raise AssertionError("frozen counts or final source identity")
    result = {"schema": "hepta.hazard-prior.exact-grid-fit.r0", "status": "passed",
              "scope": "fixed algebraic fixtures; no empirical training set or task-gain claim",
              "counts": counts, "evidence_rows": evidence_rows, "small_grid_fits": small,
              "q24_fits": q24, "conditional_nll_curvature": conditional_curvature,
              "complete_episode_nll_curvature": whole_curvature,
              "complete_episode_logit_curvature": logit_curvature,
              "prefix_objective_fit": prefix_actual, "complete_episode_objective_fit": full_actual,
              "rejections": rejected, "inputs_before": before, "inputs_after": after,
              "cpu_seconds": time.process_time()-cpu_start, "wall_seconds": time.perf_counter()-start}
    with (ROOT/"RESULT_R0.json").open("x") as f:
        json.dump(serial(result), f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"status": "passed", "counts": counts}, sort_keys=True), flush=True)


if __name__ == "__main__":
    protocol_path = ROOT/"PROTOCOL_R0.json"
    protocol = json.loads(protocol_path.read_text())
    with (ROOT/"ATTEMPT_R0.json").open("x") as f:
        json.dump({"protocol_sha256": sha256(protocol_path.read_bytes()).hexdigest(),
                   "automatic_retry": False, "start_unix_seconds": time.time()}, f)
    try:
        main(protocol)
    except BaseException as error:
        with (ROOT/"FAILURE_R0.json").open("x") as f:
            json.dump({"type": type(error).__name__, "error": str(error),
                       "traceback": traceback.format_exc()}, f, indent=2)
        raise
