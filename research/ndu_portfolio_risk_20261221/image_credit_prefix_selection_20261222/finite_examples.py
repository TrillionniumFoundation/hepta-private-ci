"""Exact finite gradient-vector examples; not a neural model or a training run."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time

PLAN = {"cases": 46, "checks": 260, "partial_cases": 27, "block_cases": 9,
        "negative_cases": 6, "reservation_cases": 4, "model_calls": 0}


def encode(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def dump(path, value):
    with path.open("x") as handle:
        json.dump(encode(value), handle, sort_keys=True, separators=(",", ":"))
        handle.write("\n")


def bernoulli(p):
    return ((0, 1-p), (1, p))


def expectation(atoms, field):
    return sum((row["mass"]*row[field] for row in atoms), F(0))


def variance(atoms, field):
    mean = expectation(atoms, field)
    return sum((row["mass"]*(row[field]-mean)**2 for row in atoms), F(0))


class Records:
    def __init__(self, stream):
        self.stream, self.cases, self.checks, self.names = stream, 0, 0, set()

    def check(self, name, actual, expected):
        if name in self.names:
            raise AssertionError("duplicate check: "+name)
        self.names.add(name)
        self.checks += 1
        if actual != expected:
            raise AssertionError((name, actual, expected))

    def case(self, kind, payload):
        self.cases += 1
        self.stream.write(json.dumps(encode(dict(index=self.cases, kind=kind, **payload)),
                                     sort_keys=True, separators=(",", ":"))+"\n")
        self.stream.flush()


def partial(records):
    for p, b, rho in itertools.product((F(1, 4), F(1, 2), F(3, 4)), (-1, 0, 1),
                                      (F(0), F(1, 2), F(1))):
        atoms = []
        for (y, py), (gate, pg) in itertools.product(bernoulli(p), bernoulli(rho)):
            old, expanded = (b+1)*F(y), b*F(y)+p
            atoms.append(dict(y=y, gate=gate, mass=py*pg, old=old,
                              new=expanded if gate else old))
        label = f"partial.{p}.{b}.{rho}."
        expected = -rho*(1+2*b)*p*(1-p)
        records.check(label+"mass", sum(row["mass"] for row in atoms), 1)
        records.check(label+"old_mean", expectation(atoms, "old"), (b+1)*p)
        records.check(label+"new_mean", expectation(atoms, "new"), (b+1)*p)
        second = sum(row["mass"]*(row["new"]**2-row["old"]**2) for row in atoms)
        records.check(label+"second_difference", second, expected)
        records.check(label+"centered_difference", variance(atoms, "new")-variance(atoms, "old"), expected)
        records.case("partial", dict(p=p, b=b, rho=rho, atoms=atoms, second_difference=second))


def blocks(records):
    for p, rho in itertools.product((F(1, 4), F(1, 2), F(3, 4)), (F(0), F(1, 2), F(1))):
        atoms = []
        for (y1, p1), (y2, p2), (gate, pg) in itertools.product(
                bernoulli(p), bernoulli(p), bernoulli(rho)):
            other, old = F(y1-y2), F(y1+2*y2)
            atoms.append(dict(y1=y1, y2=y2, gate=gate, mass=p1*p2*pg,
                              other=other, old=old, new=3*p if gate else old))
        label = f"block.{p}.{rho}."
        records.check(label+"mass", sum(row["mass"] for row in atoms), 1)
        records.check(label+"old_mean", (expectation(atoms, "other"), expectation(atoms, "old")), (0, 3*p))
        records.check(label+"new_mean", (expectation(atoms, "other"), expectation(atoms, "new")), (0, 3*p))
        difference = sum(row["mass"]*(2*row["other"]**2+3*row["new"]**2
                                     -2*row["other"]**2-3*row["old"]**2) for row in atoms)
        records.check(label+"trace_difference", difference, -15*rho*p*(1-p))
        records.check(label+"nonincrease", difference <= 0, True)
        records.case("block", dict(p=p, rho=rho, metric_diagonal=(2, 3), atoms=atoms, difference=difference))


def negatives(records):
    half = F(1, 2)
    budget = sum(py*(half if y == 0 else F(y)) for y, py in bernoulli(half))
    row_leak = sum(p1*p2*(half if y1 == 0 else F(y1+y2, 2))
                   for (y1, p1), (y2, p2) in itertools.product(bernoulli(half), repeat=2))
    missing = sum(pg*gate*half for gate, pg in bernoulli(half))
    partial_atoms = [dict(mass=py, old=F(1), new=F(3, 2)-y) for y, py in bernoulli(half)]
    partial_variance = variance(partial_atoms, "new")-variance(partial_atoms, "old")
    # Rank-one PSD metric W gives squared norm (first-second)^2.
    cross_metric = sum(py*(F(y)-half)**2 for y, py in bernoulli(half))
    w = half
    differentiated_gate = sum(py*((1-2*w)*y+w+1) for y, py in bernoulli(half))
    cases = [("suffix_budget_leak", budget, F(3, 4), half),
             ("row_suffix_leak", row_leak, F(5, 8), half),
             ("missing_fallback", missing, F(1, 4), half),
             ("partial_variance_increase", partial_variance, F(1, 4), F(0)),
             ("cross_block_psd_increase", cross_metric, F(1, 4), F(0)),
             ("differentiate_gate", differentiated_gate, F(3, 2), half)]
    for name, actual, expected, reference in cases:
        records.check(name+".exact", actual, expected)
        records.check(name+".different", actual != reference, True)
        records.case("negative", dict(name=name, actual=actual, reference=reference,
                                      negative_result_expected=True))


def reservations(records):
    for first, second in itertools.product((0, 1), repeat=2):
        # Two public rows with one and three T prefixes, after TEXT is paid.
        selected_cost = 4928*(first+second)+288*(first+3*second)
        label = f"reserve.{first}{second}."
        records.check(label+"cost", selected_cost, 5216*first+5792*second)
        maximum = 4*(288+4928)
        routes = []
        for bits in itertools.product((0, 1), repeat=4):
            actual_suffix = 4*288+4928*sum(bits)
            records.check(label+"suffix."+"".join(map(str, bits)),
                          actual_suffix+selected_cost <= maximum+selected_cost, True)
            routes.append(dict(image_actions=bits, suffix_cost=actual_suffix))
        records.case("reservation", dict(selected=(first, second), public_group_sizes=(1, 3),
                                          reserved_suffix=maximum, extra_cost=selected_cost, routes=routes))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    with (args.output/"cases.jsonl").open("x") as stream:
        records = Records(stream)
        try:
            partial(records)
            blocks(records)
            negatives(records)
            reservations(records)
            if (records.cases, records.checks) != (PLAN["cases"], PLAN["checks"]):
                raise AssertionError(("plan", records.cases, records.checks))
            dump(args.output/"RESULT.json", dict(passed=True, plan=PLAN, cases=records.cases,
                 checks=records.checks, elapsed_ns=time.perf_counter_ns()-started,
                 scope="finite abstract gradient integrands only; no neural or covariance measurement"))
        except BaseException as error:
            dump(args.output/"FAILED.json", dict(passed=False, error_type=type(error).__name__,
                 message=str(error), cases=records.cases, checks=records.checks))
            raise
    manifest = {path.name: dict(bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for path in sorted(args.output.iterdir())}
    dump(args.output/"MANIFEST.json", manifest)


if __name__ == "__main__":
    main()
