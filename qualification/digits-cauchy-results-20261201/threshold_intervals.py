"""Exact post-hoc integer comparator analysis over existing logged predictions."""
Q = 1 << 24
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1

def intervals(rows):
    events = {}
    old_regressions = new_correct = old_correct = 0
    for row in rows:
        actual, parent, child, margin = (row[key] for key in ("actual", "parent", "child", "margin"))
        pc, cc = int(parent == actual), int(child == actual)
        old = actual < 5
        bad = int(old and pc and not cc)
        old_regressions += bad
        old_correct += cc * old
        new_correct += cc * (not old)
        group = events.setdefault(margin, [0, 0, 0])
        group[0] -= bad
        group[1] += (pc - cc) * (not old)
        group[2] += (pc - cc) * old
    result = []
    lower = None
    for margin, change in sorted(events.items()):
        result.append(dict(lower=lower, upper=margin - 1, old_regressions=old_regressions,
                           new_correct=new_correct, old_correct=old_correct))
        old_regressions += change[0]
        new_correct += change[1]
        old_correct += change[2]
        lower = margin
    result.append(dict(lower=lower, upper=None, old_regressions=old_regressions,
                       new_correct=new_correct, old_correct=old_correct))
    return result

def inside(value, row):
    return (row["lower"] is None or row["lower"] <= value) and (row["upper"] is None or value <= row["upper"])

def intersects(row, lower, upper):
    lo = lower if row["lower"] is None else max(lower, row["lower"])
    hi = upper if row["upper"] is None else min(upper, row["upper"])
    return lo <= hi

def joined_ranges(rows):
    result = []
    for row in rows:
        current = dict(lower=row["lower"], upper=row["upper"])
        if result and result[-1]["upper"] is not None and current["lower"] == result[-1]["upper"] + 1:
            result[-1]["upper"] = current["upper"]
        else:
            result.append(current)
    return result

def summarize(rows, required_new=48):
    ranges = intervals(rows)
    bad = [dict(index=row["index"], margin=row["margin"], actual=row["actual"],
                parent=row["parent"], child=row["child"])
           for row in rows if row["actual"] < 5 and row["parent"] == row["actual"] and row["child"] != row["actual"]]
    lower = max((row["margin"] for row in bad), default=None)
    zero = [row for row in ranges if row["old_regressions"] == 0]
    best = max(row["new_correct"] for row in zero)
    feasible = [row for row in zero if row["new_correct"] >= required_new]
    passing_new = [row for row in ranges if row["new_correct"] >= required_new]
    return dict(retention_threshold_lower_bound=lower, harmful_old_rows=bad,
                maximum_new_correct_at_zero_old_regressions=best,
                intervals_achieving_that_maximum=joined_ranges([row for row in zero if row["new_correct"] == best]),
                feasible_intervals=joined_ranges(feasible), any_integer_feasible=bool(feasible),
                any_i64_feasible=any(intersects(row, I64_MIN, I64_MAX) for row in feasible),
                any_original_range_feasible=any(intersects(row, -Q, Q) for row in feasible),
                minimum_old_regressions_when_new_reaches_gate=min((row["old_regressions"] for row in passing_new), default=None),
                maximum_new_correct_without_retention=max(row["new_correct"] for row in ranges),
                interval_count=len(ranges)), ranges

def oracle(rows):
    old = [row for row in rows if row["actual"] < 5]
    new = [row for row in rows if row["actual"] >= 5]
    correct = lambda row: row["actual"] in (row["parent"], row["child"])
    return dict(parent_old_correct=sum(row["parent"] == row["actual"] for row in old),
                parent_new_correct=sum(row["parent"] == row["actual"] for row in new),
                child_old_correct=sum(row["child"] == row["actual"] for row in old),
                child_new_correct=sum(row["child"] == row["actual"] for row in new),
                oracle_old_correct=sum(map(correct, old)), oracle_new_correct=sum(map(correct, new)),
                both_wrong_new_indices=[row["index"] for row in new if not correct(row)],
                label_aware_posthoc=True, deployable_router=False)

def arithmetic_controls():
    cases = [
        [dict(index=0, actual=0, parent=0, child=5, margin=3),
         dict(index=1, actual=5, parent=0, child=5, margin=4)],
        [dict(index=0, actual=0, parent=0, child=5, margin=3),
         dict(index=1, actual=5, parent=0, child=5, margin=3)],
        [dict(index=0, actual=0, parent=0, child=5, margin=-2),
         dict(index=1, actual=5, parent=5, child=6, margin=0),
         dict(index=2, actual=6, parent=0, child=6, margin=0)],
        [dict(index=0, actual=5, parent=5, child=6, margin=-1)],
    ]
    comparisons = 0
    for rows in cases:
        actual = intervals(rows)
        for threshold in range(-5, 7):
            selected = [row for row in actual if inside(threshold, row)]
            if len(selected) != 1:
                raise ValueError("interval coverage")
            predictions = [(row, row["child"] if row["margin"] > threshold else row["parent"]) for row in rows]
            expected = dict(old_regressions=sum(row["actual"] < 5 and row["parent"] == row["actual"] and prediction != row["actual"] for row, prediction in predictions),
                            new_correct=sum(row["actual"] >= 5 and prediction == row["actual"] for row, prediction in predictions),
                            old_correct=sum(row["actual"] < 5 and prediction == row["actual"] for row, prediction in predictions))
            if any(selected[0][key] != value for key, value in expected.items()):
                raise ValueError("integer/tie transition")
            comparisons += 1
    if summarize(cases[0], 1)[0]["feasible_intervals"] != [dict(lower=3, upper=3)]:
        raise ValueError("single integer window")
    if summarize(cases[1], 1)[0]["any_integer_feasible"]:
        raise ValueError("equal-margin conflict")
    return dict(engineered_cases=4, direct_integer_comparisons=comparisons, strict_ties_verified=True)
