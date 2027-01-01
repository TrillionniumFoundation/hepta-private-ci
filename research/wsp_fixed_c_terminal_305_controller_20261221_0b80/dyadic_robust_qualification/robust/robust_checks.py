"""One fixed synthetic qualification of robust-law mathematics, without models."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import signal
import time
from fractions import Fraction as F


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def need(condition, label):
    if not condition:
        raise AssertionError(label)


def canonical(items):
    answer = {}
    for loss, mass in items:
        need(isinstance(loss, F) and isinstance(mass, F) and mass >= 0, "PMF_DOMAIN")
        answer[loss] = answer.get(loss, F(0)) + mass
    answer = {loss: mass for loss, mass in answer.items() if mass}
    need(answer and sum(answer.values(), F(0)) == 1, "PMF_UNIT_MASS")
    return answer


def terminal_law(mu, retention, correct, fees):
    items = []
    for mass, x, q, fee in zip(mu, retention, correct, fees, strict=True):
        need(0 <= x <= 1 and 0 <= q <= 1 and mass >= 0, "TERMINAL_DOMAIN")
        items.extend(((fee - 1, mass * x * q),
                      (fee + 1, mass * x * (1 - q)),
                      (fee, mass * (1 - x))))
    return canonical(items)


def expected_loss(pmf):
    return sum((loss * mass for loss, mass in pmf.items()), F(0))


def hinge(pmf, eta):
    return sum((mass * max(F(0), loss - eta) for loss, mass in pmf.items()), F(0))


def tail_fill(pmf, tau):
    """Reference 1: fill exactly tau from descending losses, splitting an atom."""
    need(isinstance(tau, F) and 0 < tau <= 1, "TAIL_DOMAIN")
    remaining, integral = tau, F(0)
    for loss in sorted(pmf, reverse=True):
        taken = min(remaining, pmf[loss])
        integral += loss * taken
        remaining -= taken
        if not remaining:
            break
    need(remaining == 0, "COMPLETE_TAIL_MASS")
    return integral / tau


def threshold_minimum(pmf, tau):
    """Reference 2: single-law finite-support hinge minimum, no tail sorting."""
    return min(eta + hinge(pmf, eta) / tau for eta in pmf)


def tv(first, second):
    support = set(first) | set(second)
    return sum((abs(first.get(loss, F(0)) - second.get(loss, F(0)))
                for loss in support), F(0)) / 2


def run(fixtures):
    need(fixtures["schema"] == "hepta.fixed-c.robust-law.synthetic-fixtures.v1", "FIXTURE_SCHEMA")
    fees = tuple(map(F, fixtures["terminal_fees"]))
    masses = tuple(map(F, fixtures["terminal_one_masses"]))
    grid = tuple(map(F, fixtures["retention_grid"]))
    lower = tuple(map(F, fixtures["lower_correctness"]))
    taus = tuple(map(F, fixtures["tail_masses"]))
    need(len(fees) == len(lower) == 2 and len(masses) == 3 and len(grid) == 3, "FIXED_AXES")
    need(fixtures["correctness_choices"] == "lower, (lower+1)/2, 1 independently at both terminals", "CHOICE_RULE")
    retentions = tuple(itertools.product(grid, repeat=2))
    correctness = tuple(itertools.product(*[(q, (q + 1) / 2, F(1)) for q in lower]))
    trace = hashlib.sha256()
    counts = {"lower_law_comparisons": 0, "weak_dominance_pairs": 0,
              "TV_distribution_pairs": 0, "rounding_pairs": 0,
              "mixture_laws": 0, "tail_fill_calls": 0,
              "hinge_reference_calls": 0, "pointwise_hinge_comparisons": 0,
              "Actor": 0, "DP": 0, "LP": 0, "random_draws": 0,
              "actual_worlds_read": 0, "provider_calls": 0}
    checks = {"lower": [], "dominance": [], "TV": [], "rounding": [], "mixture": []}

    def risk(pmf, tau, label):
        value = tail_fill(pmf, tau)
        counts["tail_fill_calls"] += 1
        other = threshold_minimum(pmf, tau)
        counts["hinge_reference_calls"] += 1
        need(value == other, "INDEPENDENT_EXACT_TAIL_REFERENCE")
        trace.update(encoded({"label": label, "tau": str(tau), "risk": str(value),
            "pmf": [[str(loss), str(pmf[loss])] for loss in sorted(pmf)]}))
        return value

    # 27 lower distributions (cached within each fixed mass/retention pair),
    # plus 243 comparators; all four fixed tau values: 1080 tail calls.
    for mi, mass in enumerate(masses):
        mu = (mass, 1 - mass)
        for xi, x in enumerate(retentions):
            worst = terminal_law(mu, x, lower, fees)
            worst_risk = [risk(worst, tau, ["lower_base", mi, xi, ti])
                          for ti, tau in enumerate(taus)]
            for qi, q in enumerate(correctness):
                actual = terminal_law(mu, x, q, fees)
                need(expected_loss(actual) <= expected_loss(worst), "LOWER_LAW_MEAN_ORDER")
                for ti, tau in enumerate(taus):
                    need(risk(actual, tau, ["lower_compare", mi, xi, qi, ti]) <= worst_risk[ti],
                         "LOWER_LAW_CVAR_ORDER")
                for eta in set(worst) | set(actual):
                    need(hinge(actual, eta) <= hinge(worst, eta), "LOWER_LAW_HINGE_ORDER")
                    counts["pointwise_hinge_comparisons"] += 1
                counts["lower_law_comparisons"] += 1
                checks["lower"].append([mi, xi, qi, True])

    weak_q = tuple(map(F, fixtures["weak_dominance_lower_probabilities"]))
    weak_x = tuple(map(F, fixtures["weak_dominance_first_retentions"]))
    other_q = F(fixtures["weak_dominance_other_correctness"])
    # 81 pairs, two distributions and four tail fractions: 648 tail calls.
    for mi, mass in enumerate(masses):
        for qi, q in enumerate(weak_q):
            need(0 <= q <= F(1, 2), "WEAK_DOMINANCE_DOMAIN")
            for xi, x1 in enumerate(weak_x):
                for yi, x2 in enumerate(grid):
                    before = terminal_law((mass, 1 - mass), (x1, x2), (q, other_q), fees)
                    stopped = terminal_law((mass, 1 - mass), (F(0), x2), (q, other_q), fees)
                    need(expected_loss(stopped) <= expected_loss(before), "STOP_MEAN_DOMINANCE")
                    for ti, tau in enumerate(taus):
                        rb = risk(before, tau, ["dominance_before", mi, qi, xi, yi, ti])
                        rs = risk(stopped, tau, ["dominance_stop", mi, qi, xi, yi, ti])
                        need(rs <= rb, "STOP_CVAR_DOMINANCE")
                    for eta in set(before) | set(stopped):
                        need(hinge(stopped, eta) <= hinge(before, eta), "STOP_HINGE_DOMINANCE")
                        counts["pointwise_hinge_comparisons"] += 1
                    counts["weak_dominance_pairs"] += 1
                    checks["dominance"].append([mi, qi, xi, yi, True])

    atoms = tuple(map(F, fixtures["TV_atoms"]))
    denominator = fixtures["TV_mass_denominator"]
    need(type(denominator) is int and denominator == 4 and len(atoms) == 3, "TV_FIXED_DOMAIN")
    pmfs = [canonical(zip(atoms, (F(i, 4), F(j, 4), F(4 - i - j, 4)), strict=True))
            for i in range(5) for j in range(5 - i)]
    need(len(pmfs) == 15, "TV_PMF_COUNT")
    span = max(atoms) - min(atoms)
    # 15 distributions, risks cached over their 225 ordered pairs: 60 tail calls.
    risk_cache = [[risk(pmf, tau, ["TV", pi, ti]) for ti, tau in enumerate(taus)]
                  for pi, pmf in enumerate(pmfs)]
    for pi, first in enumerate(pmfs):
        for pj, second in enumerate(pmfs):
            epsilon = tv(first, second)
            need(abs(expected_loss(first) - expected_loss(second)) <= span * epsilon, "TV_MEAN_BOUND")
            for ti, tau in enumerate(taus):
                need(abs(risk_cache[pi][ti] - risk_cache[pj][ti]) <= min(span, span * epsilon / tau),
                     "TV_CVAR_BOUND")
            counts["TV_distribution_pairs"] += 1
            checks["TV"].append([pi, pj, str(epsilon), True])

    rounding_q = tuple(map(F, fixtures["rounding_correctness"]))
    # 3 masses times 9 original and 9 candidate controls; no new tail calls.
    for mi, mass in enumerate(masses):
        mu = (mass, 1 - mass)
        for xi, x in enumerate(retentions):
            for yi, y in enumerate(retentions):
                first, second = terminal_law(mu, x, rounding_q, fees), terminal_law(mu, y, rounding_q, fees)
                epsilon = sum((m * abs(a - b) for m, a, b in zip(mu, x, y, strict=True)), F(0))
                distance = tv(first, second)
                need(distance <= epsilon, "ROUNDING_COUPLING_TV")
                counts["rounding_pairs"] += 1
                checks["rounding"].append([mi, xi, yi, str(distance), str(epsilon), True])

    support = tuple(map(F, fixtures["mixture_atoms"]))
    p1 = canonical(zip(support, map(F, fixtures["mixture_P1"]), strict=True))
    p2 = canonical(zip(support, map(F, fixtures["mixture_P2"]), strict=True))
    tau = F(1, 2)
    for index, raw_t in enumerate(fixtures["mixture_weights"]):
        t = F(raw_t)
        pmf = canonical((loss, t * p1.get(loss, F(0)) + (1 - t) * p2.get(loss, F(0))) for loss in support)
        value = risk(pmf, tau, ["mixture", index])
        formula = 1 + t / 2 if t <= F(2, 3) else 2 - t
        need(value == formula, "EXACT_MIXTURE_PIECES")
        counts["mixture_laws"] += 1
        checks["mixture"].append([str(t), str(value), True])
    thresholds = tuple(map(F, fixtures["common_thresholds"]))
    common = [(eta, max(eta + hinge(p1, eta) / tau, eta + hinge(p2, eta) / tau)) for eta in thresholds]
    atom_only = [(eta, max(eta + hinge(p1, eta) / tau, eta + hinge(p2, eta) / tau)) for eta in support]
    best_eta, best_bound = min(common, key=lambda pair: (pair[1], pair[0]))
    mixture_max = max(F(row[1]) for row in checks["mixture"])
    mixture_argmax = [row[0] for row in checks["mixture"] if F(row[1]) == mixture_max]
    expected = fixtures["expected"]
    for key in ("lower_law_comparisons", "weak_dominance_pairs", "TV_distribution_pairs",
                "rounding_pairs", "mixture_laws", "tail_fill_calls"):
        need(counts[key] == expected[key], "FIXED_WORK_COUNT_" + key)
    need(counts["hinge_reference_calls"] == counts["tail_fill_calls"], "EVERY_TAIL_INDEPENDENTLY_CHECKED")
    need(mixture_max == F(expected["worst_mixture_CVaR"]) == best_bound and
         mixture_argmax == [expected["worst_mixture_weight"]] and
         best_eta == F(expected["best_common_threshold"]) and
         min(value for _, value in atom_only) == F(expected["best_atom_only_bound"]), "ROBUST_MIXTURE_EXPECTATIONS")
    return {"counts": counts, "all_case_checks": checks, "tail_trace_sha256": trace.hexdigest(),
            "common_threshold_values": [[str(eta), str(value)] for eta, value in common],
            "atom_only_values": [[str(eta), str(value)] for eta, value in atom_only],
            "exact_tail_reference_equal_for_every_call": True}


def main():
    wall = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 10, 64 << 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    signal.alarm(8)
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    protocol_raw = (root / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_raw)
    for name, expected in protocol["inputs"].items():
        path = root / name
        need(not path.is_symlink() and pin(path.read_bytes()) == expected, "FROZEN_SOURCE_IDENTITY")
    output = root / "run_once"
    output.mkdir(mode=0o700)
    written = 0

    def save(name, value):
        nonlocal written
        raw = encoded(value)
        need(len(raw) <= 64 << 10 and written + len(raw) <= 128 << 10, "OUTPUT_CAP")
        with (output / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        written += len(raw)

    save("START.json", {"event": protocol["event"], "protocol": pin(protocol_raw),
                        "pid": os.getpid(), "one_attempt": True})
    result = run(json.loads((root / "FIXTURES.json").read_bytes()))
    for name, expected in protocol["inputs"].items():
        need(pin((root / name).read_bytes()) == expected, "POST_EVENT_IDENTITY")
    result.update(schema="hepta.fixed-c.robust-law.synthetic-result.v1", status="PASS_SYNTHETIC_ONLY",
                  protocol=pin(protocol_raw), cpu_seconds_before_result=time.process_time(),
                  wall_seconds_before_result=time.monotonic() - wall,
                  maxrss_kib_before_result=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0),
                  actual_305_candidates_read_or_changed=False,
                  uniform_random_source_qualified=False, production_NDU_qualified=False)
    save("RESULT.json", result)
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({"status": result["status"], "counts": result["counts"],
                      "post_fsync_cpu_seconds": time.process_time(),
                      "post_fsync_wall_seconds": time.monotonic() - wall,
                      "written_file_bytes": written}, sort_keys=True), flush=True)
    signal.alarm(0)


if __name__ == "__main__":
    main()
