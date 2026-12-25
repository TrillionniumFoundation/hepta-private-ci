"""One predeclared exact finite qualification; imports execute no experiment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from coupled import PARAMETERS, PLAN, PROFILES, Q, R, binomial, level_atoms, metadata
from direct_reference import expectation, true_gradient

SOURCES = ("THEORY_ZH.md", "PROTOCOL.md", "coupled.py", "direct_reference.py", "qualify.py")


def wire(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def encoded(value):
    return json.dumps(wire(value), sort_keys=True, allow_nan=False) + "\n"


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class Records:
    def __init__(self, output):
        self.streams = {kind: (output / (kind + ".jsonl")).open("x")
                        for kind in ("cases", "atoms", "checks")}
        self.counts = dict.fromkeys(self.streams, 0)
        self.keys, self.deadline = set(), time.monotonic() + 60

    def add(self, kind, value):
        if time.monotonic() > self.deadline:
            raise TimeoutError("Fixed scientific 60-second bound")
        if self.counts[kind] >= PLAN[kind]:
            raise ValueError("Output would exceed the fixed plan")
        self.streams[kind].write(encoded(value))
        self.streams[kind].flush()
        self.counts[kind] += 1

    def check(self, case, name, actual, expected, relation="eq"):
        key = case, name
        if key in self.keys:
            raise ValueError("Duplicate check")
        self.keys.add(key)
        passed = wire(actual) == wire(expected) if relation == "eq" else actual <= expected
        self.add("checks", dict(case=case, check=name, actual=actual, expected=expected,
                                relation=relation, passed=passed))
        if not passed:
            raise AssertionError(case + ": " + name)

    def close(self):
        for stream in self.streams.values():
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()


def mean(rows, key, power=1):
    return sum((row["probability"] * row[key] ** power for row in rows), Q(0))


def families(log):
    saved = {}
    for name in PROFILES:
        for p in PARAMETERS:
            meta, target = metadata(name, p), true_gradient(name, p)
            levels, level_stats, caps = [], [], []
            for level in range(5):
                case = f"{name}:{p}:level:{level}"
                rows = list(level_atoms(name, p, level))
                levels.append(rows)
                for row in rows:
                    log.add("atoms", dict(case=case, **row))
                direct = expectation(name, p, level)
                prior = Q(0) if level == 0 else expectation(name, p, level - 1)
                delta_mean, delta_second = mean(rows, "delta"), mean(rows, "delta", 2)
                bound = (meta["base_second_bound"] if level == 0 else
                         Q(3, 4) * meta["M"] ** 2 * meta["m4"] / (1 << (2 * level)))
                log.check(case, "mass", sum((r["probability"] for r in rows), Q(0)), Q(1))
                log.check(case, "mean_Z", mean(rows, "mean_z"), meta["mean_z"])
                log.check(case, "mean_G", mean(rows, "mean_g"), Q(1))
                log.check(case, "expected_difference", delta_mean, direct - prior)
                log.check(case, "second_moment_bound", delta_second, bound, "le")
                log.check(case, "gradient_bias_bound", abs(mean(rows, "fine") - target),
                          meta["M"] * meta["m2"] / (2 << level), "le")
                record = dict(case=case, kind="level", profile=name, p=p, level=level,
                              atoms=len(rows), metadata=meta, direct_reference=direct,
                              true_gradient=target, delta_mean=delta_mean,
                              delta_second_moment=delta_second, second_moment_bound=bound)
                level_stats.append(record)
                log.add("cases", record)
            infinite_second_bound = (meta["base_second_bound"] + Q(3, 4) * meta["M"] ** 2
                                     * meta["m4"] / (4 * R - 1)) / (1 - R)
            for cap in range(5):
                case, weights = f"{name}:{p}:cap:{cap}", [(1 - R) * R ** l for l in range(cap + 1)]
                tail = R ** (cap + 1)
                weighted = sum((weights[l] * row["probability"] * row["delta"] / weights[l]
                                for l in range(cap + 1) for row in levels[l]), Q(0))
                second = sum((weights[l] * row["probability"] * (row["delta"] / weights[l]) ** 2
                              for l in range(cap + 1) for row in levels[l]), Q(0))
                cost = sum((weights[l] * (1 << l) for l in range(cap + 1)), Q(0))
                direct = expectation(name, p, cap)
                log.check(case, "head_plus_tail_mass", sum(weights, Q(0)) + tail, Q(1))
                log.check(case, "weighted_mean", weighted, direct)
                log.check(case, "bias_bound", abs(weighted - target),
                          meta["M"] * meta["m2"] / (2 << cap), "le")
                log.check(case, "expected_inner_cost", cost, (1 - R) * (1 - (2 * R) ** (cap + 1)) / (1 - 2 * R))
                log.check(case, "second_moment_bound", second, infinite_second_bound, "le")
                record = dict(case=case, kind="cap", profile=name, p=p, cap=cap,
                              level_probabilities=weights, tail_probability=tail, tail_output=Q(0),
                              direct_reference=direct, true_gradient=target, mean=weighted,
                              bias=weighted - target, second_moment=second,
                              second_moment_bound=infinite_second_bound, expected_inner_calls=cost,
                              maximum_inner_calls=1 << cap, reused_atom_cases=[s["case"] for s in level_stats[:cap + 1]])
                caps.append(record)
                log.add("cases", record)
            saved[name, p] = dict(levels=levels, statistics=level_stats, caps=caps)
    return saved


def counterexamples(log, saved):
    family = saved["quadratic", Q(1, 2)]
    case = "counterexample:plugin_gradient"
    pair = [family["statistics"][0]["direct_reference"], true_gradient("quadratic", Q(1, 2))]
    log.check(case, "exact_values", pair, [Q(2), Q(1)])
    log.check(case, "nonzero_bias", pair[0] != pair[1], True)
    log.add("cases", dict(case=case, kind="counterexample", plugin=pair[0], target=pair[1]))
    case = "counterexample:missing_level_weight"
    wrong = sum(((1 - R) * R ** l * mean(family["levels"][l], "delta") for l in range(3)), Q(0))
    correct = family["caps"][2]["mean"]
    log.check(case, "exact_values", [wrong, correct], [Q(2275, 2048), Q(5, 4)])
    log.check(case, "nonzero_error", wrong != correct, True)
    log.add("cases", dict(case=case, kind="counterexample", wrong=wrong, proper_capped=correct,
                          infinite_target=Q(1), cap=2))
    case = "counterexample:renormalized_old_denominator"
    head = 1 - R ** 2
    wrong = sum((((1 - R) * R ** l / head) * row["probability"]
                 * row["delta"] / ((1 - R) * R ** l)
                 for l in range(2) for row in family["levels"][l]), Q(0))
    correct = family["caps"][1]["mean"]
    log.check(case, "exact_values", [wrong, correct], [Q(96, 55), Q(3, 2)])
    log.check(case, "nonzero_error", wrong != correct, True)
    log.add("cases", dict(case=case, kind="counterexample", wrong=wrong, proper_capped=correct,
                          infinite_target=Q(1), cap=1, original_head_mass=head))
    case, rows = "counterexample:uncoupled_linear_variance", []
    for i in range(5):
        for j in range(5):
            a, b = Q(i, 4), Q(j, 4)
            row = dict(case=case, kind="uncoupled_linear", fine_count=i, coarse_count=j,
                       fine_draws=4, coarse_draws=4, probability=binomial(4, i, Q(1, 2))
                       * binomial(4, j, Q(1, 2)), delta=a - b,
                       coupled_linear_delta=(a + b) / 2 - (a / 2 + b / 2))
            rows.append(row)
            log.add("atoms", row)
    log.check(case, "mass", sum((r["probability"] for r in rows), Q(0)), Q(1))
    log.check(case, "mean_correction", mean(rows, "delta"), Q(0))
    log.check(case, "second_moment", mean(rows, "delta", 2), Q(1, 8))
    log.check(case, "same_sample_linear_identity", mean(rows, "coupled_linear_delta", 2), Q(0))
    log.add("cases", dict(case=case, kind="counterexample", atoms=25, fine_draws=4,
                          coarse_draws=4, independent_mean=mean(rows, "delta"),
                          independent_second=mean(rows, "delta", 2), coupled_linear_second=Q(0),
                          scope="coupled comparison is a same-sample linear identity; no RNG"))


def save_json(path, value):
    with path.open("x") as stream:
        stream.write(encoded(value))
        stream.flush()
        os.fsync(stream.fileno())


def save_manifest(output, complete):
    files = {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()}
    save_json(output / "MANIFEST.json", dict(output_complete=complete, files=files))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == HERE or HERE in output.parents or output in HERE.parents:
        raise ValueError("Output must be separate from the scientific sources")
    output.mkdir(parents=True, exist_ok=False)
    log, before = None, None
    try:
        freeze_path = HERE / "SOURCE_FREEZE.json"
        if identity(freeze_path)["sha256"] != args.freeze_sha256:
            raise ValueError("Exact prepublished source freeze")
        frozen = json.loads(freeze_path.read_bytes())
        before = {n: identity(HERE / n) for n in SOURCES}
        if before != frozen["sources"] or frozen["plan"] != PLAN:
            raise ValueError("Unchanged scientific sources and plan")
        if len(args.publication) != 40 or any(c not in "0123456789abcdef" for c in args.publication):
            raise ValueError("Fixed publication identity required")
        log = Records(output)
        saved = families(log)
        counterexamples(log, saved)
        if log.counts != {k: PLAN[k] for k in ("cases", "atoms", "checks")}:
            raise AssertionError("Exact frozen output counts")
        after = {n: identity(HERE / n) for n in SOURCES}
        if before != after or identity(freeze_path)["sha256"] != args.freeze_sha256:
            raise ValueError("Source identity changed during qualification")
        log.close()
        save_json(output / "RESULT.json", dict(schema="hepta.nonlinear-critic-mlmc.finite.v1",
                  passed=True, publication=args.publication, source_freeze_sha256=args.freeze_sha256,
                  plan=PLAN, observed_counts=log.counts, identity_before=before, identity_after=after,
                  infinite_distribution_executed=False, infinite_claims="analytic proof only"))
        save_manifest(output, True)
        print(encoded(dict(passed=True, counts=log.counts)), end="")
        return 0
    except BaseException:
        error, close_errors = traceback.format_exc(), []
        if log is not None:
            for stream in log.streams.values():
                if not stream.closed:
                    try:
                        stream.flush()
                        stream.close()
                    except BaseException:
                        close_errors.append(traceback.format_exc())
        save_json(output / "FAILURE.json", dict(passed=False, error=error, close_errors=close_errors,
                  counts=log.counts if log is not None else None, identity_before=before,
                  publication=args.publication, source_freeze_sha256=args.freeze_sha256))
        save_manifest(output, False)
        print(encoded(dict(passed=False, counts=log.counts if log is not None else None)), end="")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
