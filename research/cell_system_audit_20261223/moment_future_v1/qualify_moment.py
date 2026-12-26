"""Exact full-belief contrasts and declared counterexamples; no D/E input."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    Belief, BudgetExceeded, COST, Edge, Hidden, Memory, Model, plan as full_plan,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import (
    MomentBelief, TagMoments, from_belief, plan,
)

REFERENCE = HERE.parent / "finite_future_v1"
REFERENCE_SHA = "4ccfb2d27bdc598f668f8b8e34ed3b2d1a8ea62f8f11acec097189e4ad6837fb"


def posterior(entries):
    return Belief(tuple(sorted((Hidden(tag, memory), weight)
                               for tag, memory, weight in entries)))


def fixtures():
    two_tag_model = Model((
        Edge(0, 0, 0, -1, 0, F(1, 2)), Edge(0, 1, 1, 1, 1, F(1, 3)),
        Edge(0, 1, 2, 0, 0, F(1, 6)), Edge(1, 0, 1, -1, 1, F(1, 4)),
        Edge(1, 1, 0, 1, 0, F(1, 2)), Edge(1, 0, 2, 0, 0, F(1, 4)),
    ), 2)
    mixed = posterior((
        (0, Memory(2, -1, True), F(1, 5)), (0, Memory(), F(2, 5)),
        (1, Memory(-2, 1, True), F(1, 5)), (1, Memory(), F(1, 5)),
    ))
    yield "conditional_presence", two_tag_model, mixed, Memory(1, -1, True), 2
    passive = Model((
        Edge(0, 0, 0, -1, 0, F(1, 2)), Edge(0, 0, 1, 1, 1, F(1, 3)),
        Edge(0, 0, 2, 0, 0, F(1, 6)),
    ), 2)
    correlated = posterior((
        (0, Memory(-1, -1, True), F(1, 2)), (0, Memory(1, 1, True), F(1, 2)),
    ))
    anticorrelated = posterior((
        (0, Memory(-1, 1, True), F(1, 2)), (0, Memory(1, -1, True), F(1, 2)),
    ))
    three_point = posterior((
        (0, Memory(-2, -2, True), F(1, 8)),
        (0, Memory(0, 0, True), F(3, 4)),
        (0, Memory(2, 2, True), F(1, 8)),
    ))
    for name, belief in (("correlated", correlated), ("anticorrelated", anticorrelated),
                         ("three_point", three_point)):
        yield name, passive, belief, Memory(1, -1, True), 0
    tag_model = Model((Edge(0, 0, 2, 0, 0, F(1)), Edge(1, 1, 0, 0, 0, F(1))), 2)
    tag_a = posterior(((0, Memory(1, 1, True), F(1, 2)), (1, Memory(), F(1, 2))))
    tag_b = posterior(((0, Memory(), F(1, 2)), (1, Memory(1, 1, True), F(1, 2))))
    yield "tag_association_a", tag_model, tag_a, Memory(1, 1, True), 1
    yield "tag_association_b", tag_model, tag_b, Memory(1, 1, True), 1


def aggregate(moment_belief):
    return tuple(sum((row.values[index] for row in moment_belief.rows), F(0))
                 for index in range(7))


def run():
    cases = list(fixtures())
    records, outputs, collapsed = [], {}, {}
    expected_original = repr(cases)

    def compare(name, model, full, actual, payload, horizon, cost=COST, discount=F(1)):
        moments = from_belief(full, model.payload_scale)
        before = repr((model, full, moments, actual))
        expected = full_plan(model, full, actual, payload, future_steps=horizon,
                             discount=discount, cost=cost)
        measured = plan(model, moments, actual, payload, future_steps=horizon,
                        discount=discount, cost=cost)
        if measured.costs != expected.costs or measured.action != expected.action:
            raise AssertionError((name, horizon, measured, expected))
        if before != repr((model, full, moments, actual)):
            raise AssertionError("planning mutated input")
        counters = dict(measured.counters)
        if (counters["peak_tag_rows"] > 8
                or counters["peak_live_moment_scalars"] != 7 * counters["peak_live_tag_rows"]
                or counters["peak_checked_scalar_bits"] > 4096):
            raise AssertionError("reported logical bounds")
        records.append(dict(case=name, future_steps=horizon, cost=str(cost),
                            discount=str(discount), action=measured.action,
                            exact_costs=[str(value) for value in measured.costs],
                            initial_hidden_atoms=len(full.mass), initial_tag_rows=len(moments.rows),
                            full_counters=dict(expected.counters), moment_counters=counters))
        return measured, moments

    for name, model, full, actual, payload in cases:
        for horizon in (0, 1, 2):
            measured, moments = compare(name, model, full, actual, payload, horizon)
            outputs[name, horizon] = measured
            collapsed[name] = moments
    pair_rows = []
    for first, second in (("correlated", "anticorrelated"), ("correlated", "three_point")):
        if collapsed[first] != collapsed[second]:
            raise AssertionError("complete beliefs must have the same conditional moments")
        for horizon in (0, 1, 2):
            if outputs[first, horizon].costs != outputs[second, horizon].costs:
                raise AssertionError("same conditional moments, different finite value")
            pair_rows.append(dict(first=first, second=second, future_steps=horizon))
    # Coefficients are exact finite contrasts, not optimized against a trace.
    name, model, full, actual, payload = cases[0]
    for cost, discount in ((F(0), F(1)), (COST, F(0)), (COST, F(1, 2)), (F(1, 10), F(1))):
        compare(name, model, full, actual, payload, 2, cost=cost, discount=discount)

    if aggregate(collapsed["tag_association_a"]) != aggregate(collapsed["tag_association_b"]):
        raise AssertionError("global-moment counterexample construction")
    if outputs["tag_association_a", 1].costs == outputs["tag_association_b", 1].costs:
        raise AssertionError("hidden-tag association must affect finite value")
    tag_counterexample = dict(
        global_moments=[str(x) for x in aggregate(collapsed["tag_association_a"])],
        a_h1_costs=[str(x) for x in outputs["tag_association_a", 1].costs],
        b_h1_costs=[str(x) for x in outputs["tag_association_b", 1].costs],
        scope="Global seven moments are insufficient; the planner retains them per tag.",
    )
    # An explicitly OUTSIDE-assumptions observation: it reads ideal Memory.
    by_name = {row[0]: row for row in cases}
    zero_probabilities = []
    for name in ("correlated", "three_point"):
        hidden = by_name[name][2]
        zero_probabilities.append(sum((p for s, p in hidden.mass if s.ideal.first == 0), F(0)))
    if zero_probabilities != [F(0), F(3, 4)]:
        raise AssertionError("memory-dependent observation counterexample")
    memory_counterexample = dict(
        same_conditional_moments=True, observation="1{ideal.first == 0}",
        a_probability=str(zero_probabilities[0]), b_probability=str(zero_probabilities[1]),
        scope="Outside the assumption that the external kernel ignores ideal Memory.",
    )

    name, model, full, actual, payload = cases[0]
    moments = collapsed[name]
    row = TagMoments(0, (F(1), F(1), F(0), F(1), F(1), F(0), F(1)))
    simple = Model((Edge(0, 0, 0, 0, 0, F(1)),), 2)
    wide = MomentBelief(2, (TagMoments(
        0, (F(1), F(1), F(1, 1 << 4095), F(1), F(1), F(0), F(1))
    ),))
    invalid = [
        ("float_scalar", lambda: TagMoments(0, (1.0,) + row.values[1:])),
        ("paired_validity", lambda: MomentBelief(2, (TagMoments(
            0, (F(1), F(1), F(0), F(1), F(0), F(0), F(0))),))),
        ("invalid_zero_values", lambda: MomentBelief(2, (TagMoments(
            0, (F(1), F(0), F(1), F(1), F(0), F(0), F(0))),))),
        ("integer_moment_hull", lambda: MomentBelief(2, (TagMoments(
            0, (F(1), F(1), F(1, 2), F(1, 4), F(1), F(0), F(1))),))),
        ("normalization", lambda: MomentBelief(2, (TagMoments(0, (F(1, 2),) * 7),))),
        ("input_bit_bound", lambda: TagMoments(0, (F(1, 1 << 4096),) + row.values[1:])),
        ("scale_contract", lambda: plan(Model((Edge(0, 0, 0, 0, 0, F(1)),), 1),
                                         MomentBelief(2, (row,)), Memory(), 0)),
        ("missing_tag_kernel", lambda: plan(simple, moments, actual, payload)),
        ("horizon", lambda: plan(model, moments, actual, payload, future_steps=3)),
        ("payload", lambda: plan(model, moments, actual, 3)),
        ("discount", lambda: plan(model, moments, actual, payload, discount=F(2))),
        ("node_budget", lambda: plan(model, moments, actual, payload, future_steps=2, max_nodes=1)),
        ("work_budget", lambda: plan(model, moments, actual, payload, max_work=1)),
        ("computed_bits_budget", lambda: plan(simple, wide, Memory(1, 1, True), 0)),
    ]
    rejected = []
    before = repr((moments, wide, cases))
    for label, operation in invalid:
        try:
            operation()
        except ValueError as error:
            if label.endswith("_budget") and not isinstance(error, BudgetExceeded):
                raise AssertionError("explicit budget exception required") from error
            rejected.append(label)
        else:
            raise AssertionError("expected rejection: " + label)
    if before != repr((moments, wide, cases)) or expected_original != repr(cases):
        raise AssertionError("qualification or rejection mutated inputs")
    return dict(status="PASS", cases=records, exact_action_cost_comparisons=3 * len(records),
                equal_moment_pairs=pair_rows, tag_association_counterexample=tag_counterexample,
                memory_emission_counterexample=memory_counterexample, rejected_cases=rejected,
                input_mutations=0,
                resource_scope="Logical moment rows/scalars and checked bits; not RSS, matched CPU cost or hard wall time.")


def identities():
    paths = [(name, HERE / name) for name in (
        "moment_future.py", "qualify_moment.py", "PROTOCOL.json", "THEORY_ZH.md"
    )]
    paths += [("reference/" + name, REFERENCE / name) for name in ("finite_future.py", "PROTOCOL.json")]
    return {name: dict(bytes=path.stat().st_size,
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for name, path in paths}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise ValueError("fresh qualification output required")
    sources = identities()
    if sources["reference/finite_future.py"]["sha256"] != REFERENCE_SHA:
        raise ValueError("fixed full-belief reference identity changed")
    report = dict(status="RUNNING", schema="hepta.moment-future.qualification.v1",
                  sources=sources, training_reads=0, D_reads=0, new_D_runs=0,
                  scientific_E_runs=0, native_calls=0)
    started = time.perf_counter()
    try:
        report.update(run())
        if identities() != sources:
            raise RuntimeError("source changed during qualification")
    except BaseException:
        report.update(status="FAIL", error=traceback.format_exc())
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter() - started
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
