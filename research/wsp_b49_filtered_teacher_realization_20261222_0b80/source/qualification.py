"""Small, independent, in-memory qualification for terminal-score intervals.

No actual payload, file, model, sigmoid, fit, or solver is accessed. The direct
argmax oracle below does not call the interval constructor to choose an action.
"""
from fractions import Fraction as F

from terminal_action_interval import (
    Interval, canonical_interval, intersect, teacher_interval,
)


def need(condition, message):
    if not condition:
        raise ValueError("qualification: " + message)


def oracle(q, mask, g):
    scores = tuple(q) + (-g, g)
    best = None
    for action, permitted in enumerate(mask):
        if permitted and (best is None or scores[action] > scores[best]):
            best = action
    need(best is not None, "oracle needs a legal action")
    return best


def contains(interval, g):
    if interval.empty:
        return False
    lower = g > interval.lower if interval.lower_open else g >= interval.lower
    upper = g < interval.upper if interval.upper_open else g <= interval.upper
    return lower and upper


def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise ValueError("qualification: invalid input was accepted")


def run(budget):
    """Return a small JSON summary; caller supplies the deadline callback."""
    all_legal = (True,) * 6
    fixtures = [
        ("zero_and_fixed_tie", (0, 0, F(-1, 4), F(-1, 2)), all_legal,
         [(-1, 4), (F(-1, 4), 4), (0, 0), (F(1, 4), 5), (1, 5)]),
        ("quarter_and_fixed_tie", (0, F(1, 4), F(1, 4), F(-1, 2)), all_legal,
         [(F(-1, 2), 4), (F(-1, 4), 1), (0, 1), (F(1, 4), 1), (F(1, 2), 5)]),
        ("unit_fixed_maximum", (0, 1, 0, -1), all_legal,
         [(-1, 1), (0, 1), (1, 1)]),
        ("superunit_fixed_maximum", (0, -1, F(3, 2), 0), all_legal,
         [(-1, 2), (0, 2), (1, 2)]),
        ("earlier_fixed_action_illegal", (0, F(1, 2), F(1, 2), F(1, 4)),
         (True, False, True, True, True, True),
         [(F(-3, 4), 4), (F(-1, 2), 2), (F(1, 2), 2), (F(3, 4), 5)]),
        ("terminal_tie_without_stop", (0, F(-1, 2), -1, F(-3, 4)),
         (False, True, True, True, True, True), [(-1, 4), (0, 4), (1, 5)]),
        ("only_positive_terminal_legal", (0, F(-1, 4), 0, 0),
         (False, True, False, False, False, True),
         [(F(-1, 2), 1), (F(-1, 4), 1), (0, 5), (1, 5)]),
        ("only_negative_terminal_legal", (0, 0, F(-1, 4), 0),
         (False, False, True, False, True, False),
         [(-1, 4), (0, 4), (F(1, 4), 2), (F(1, 2), 2)]),
    ]
    probes = membership_checks = interval_calls = 0
    for name, raw_q, mask, samples in fixtures:
        budget()
        q = tuple(F(value) for value in raw_q)
        intervals = {a: teacher_interval(q, mask, a) for a in range(6) if mask[a]}
        interval_calls += len(intervals)
        for raw_g, expected in samples:
            budget()
            g = F(raw_g)
            winner = oracle(q, mask, g)
            need(winner == expected, name + ": independently specified oracle answer")
            probes += 1
            for action, interval in intervals.items():
                need(contains(interval, g) == (action == winner),
                     name + ": interval membership disagrees with direct argmax")
                membership_checks += 1

    budget()
    zero = tuple(F(0) for _ in range(4))
    point = teacher_interval(zero, all_legal, 0)
    need(not point.empty and point.lower == point.upper == 0
         and not point.lower_open and not point.upper_open, "c=0 closed singleton")
    terminal_exclusions = 0
    for c in (F(1), F(3, 2)):
        q = (F(0), c, F(-1), F(0))
        for action in (4, 5):
            need(teacher_interval(q, all_legal, action).empty, "c>=1 terminal exclusion")
            terminal_exclusions += 1

    interval_tests = [
        (canonical_interval(F(-1), F(0)), canonical_interval(F(0), F(1)), False),
        (canonical_interval(F(-1), F(0), upper_open=True),
         canonical_interval(F(0), F(1)), True),
        (canonical_interval(F(-1), F(0)),
         canonical_interval(F(0), F(1), lower_open=True), True),
        (canonical_interval(F(-1), F(-1, 2)), canonical_interval(F(0), F(1)), True),
        (canonical_interval(F(0), F(0), lower_open=True),
         canonical_interval(F(-1), F(1)), True),
    ]
    for left, right, expected_empty in interval_tests:
        budget()
        result = intersect(left, right)
        reverse = intersect(right, left)
        need(result.empty == reverse.empty == expected_empty, "open/closed intersection")
        if not expected_empty:
            need(result.lower == result.upper == 0 and not result.lower_open
                 and not result.upper_open, "closed intersection preserves singleton")

    # A fixed score/mask gives one action for each g. Distinct feasible target
    # actions are therefore a two-member conflict; equal targets are compatible.
    q = (F(0), F(1, 4), F(1, 4), F(-1, 2))
    targets = {a: teacher_interval(q, all_legal, a) for a in (1, 4, 5)}
    for action, interval in targets.items():
        budget()
        need(not interval.empty, "pair witness needs nonempty individual intervals")
        need(intersect(interval, interval) == interval, "same-action group identity")
    for a, b in ((1, 4), (1, 5), (4, 5)):
        need(intersect(targets[a], targets[b]).empty, "different-action pair conflict")
    need(teacher_interval(q, all_legal, 2).empty, "later fixed-score tie loses")

    invalid = [
        lambda: teacher_interval(zero[:3], all_legal, 0),
        lambda: teacher_interval((F(1),) + zero[1:], all_legal, 0),
        lambda: teacher_interval((0,) + zero[1:], all_legal, 0),
        lambda: teacher_interval(zero, (0,) + all_legal[1:], 1),
        lambda: teacher_interval(zero, (False,) * 6, 0),
        lambda: teacher_interval(zero, all_legal, True),
        lambda: teacher_interval(zero, all_legal, 6),
        lambda: canonical_interval(F(0), F(1), lower_open=1),
    ]
    for fn in invalid:
        budget()
        rejects(fn)
    return dict(status="PASS", synthetic_only=True, fixture_count=len(fixtures),
                direct_argmax_probes=probes, membership_checks=membership_checks,
                fixture_interval_calls=interval_calls, closed_zero_singleton=True,
                c_at_least_one_terminal_exclusions=terminal_exclusions,
                open_closed_intersection_fixtures=len(interval_tests),
                different_target_pair_conflicts=3, same_target_group_checks=3,
                invalid_inputs_rejected=len(invalid), file_reads=0,
                actual_payload_reads=0, model_calls=0, solver_calls=0)
