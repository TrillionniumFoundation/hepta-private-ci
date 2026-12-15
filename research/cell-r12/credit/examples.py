"""Small counterexamples isolate the mathematical assumptions; no empirical claim."""
from fractions import Fraction as F
from itertools import product

from bound import centered
from protocol import digest
from retention import equivalent, fork_task, preserve


def two_step(program):
    """First action changes the future state. Only the chosen transition is returned."""
    first = program("start")
    state = "right" if first else "left"
    second = program(state)
    reward = int(state == "right")
    return [("start", first, 0), (state, second, reward)]


def delayed_counterexample():
    # Both full programs have reward 1. Baseline-arm receipts arrive later.
    arms = (0, 1, 1, 0, 1, 0, 0, 1)
    visible = [centered(a, F(1), F(0), F(1)) for a in arms if a]
    conservative = [centered(a, F(1), F(0), F(1)) if a else F(-1) for a in arms]
    return dict(true_difference=0, complete_case_mean=sum(visible)/len(visible),
                all_dispatched_mean=sum(conservative)/len(arms))


def finite_programs():
    # These programs encode the same one-bit memory with different state names.
    # Events are observations and receipts, action/query/operation cost is output.
    alphabet = ("ask", "positive", "negative", "wait")
    def left(state, event):
        if event == "ask":
            return (state, "query", 1), state
        return (None, "none", 1), (1 if event == "positive" else 0 if event == "negative" else state)
    def renamed(state, event):
        out, after = left(1-state, event)
        return out, 1-after
    def wrong(state, event):
        if event == "negative":
            return (None, "none", 1), state
        return left(state, event)
    good = equivalent(0, 1, alphabet, left, renamed)
    bad = equivalent(0, 0, alphabet, left, wrong)
    return good, bad


def old_task_examples():
    ancestor = dict(schema=1, engine="frozen interpreter", environment="closed loop",
                    rng_rule="private environment and policy streams", resource_rule="per external task",
                    tasks={"old":dict(weights=[1, 2], rule="update only on paid receipt"),
                           "new":dict(weights=[0, 0], rule="single step")})
    child = fork_task(ancestor, "new", dict(weights=[2, 3], rule="eligibility trace"))
    good = preserve(ancestor, child, ("old",))
    child["tasks"]["new"]["weights"][0] += 1
    assert ancestor["tasks"]["new"]["weights"] == [0, 0]
    shared_changed = fork_task(ancestor, "new", child["tasks"]["new"])
    shared_changed["engine"] = "new shared feature normalization"
    bad = preserve(ancestor, shared_changed, ("old",))
    return good, bad


def run():
    parent = lambda state: 0
    child = lambda state: int(state == "start")
    a, b = two_step(parent), two_step(child)
    assert sum(t[2] for t in b)-sum(t[2] for t in a) == 1
    # Immediate reward at the sole action disagreement is zero under both arms.
    assert a[0][2] == b[0][2] == 0
    assert child("right") == parent("right") == 0
    delayed = delayed_counterexample()
    good, bad = finite_programs()
    old, changed = old_task_examples()
    assert good["equal"] is True and bad["equal"] is False
    assert old["old"]["equal"] and not changed["old"]["equal"]
    return dict(closed_loop=dict(parent=a, child=b, full_difference=1, one_step_difference=0),
                delay_selection=delayed, equivalent_programs=good,
                non_equivalence=bad, frozen_task=old, shared_mutation=changed)


if __name__ == "__main__":
    print(run())
