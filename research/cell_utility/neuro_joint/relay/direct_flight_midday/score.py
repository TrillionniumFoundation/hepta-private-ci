"""Offline counterfactuals. All deployed rules have already committed their periods."""
from itertools import combinations, product
from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_period.rollout import deploy
from ..direct_flight_stream.state import DAYS
from .half import ORDER, State, half
from .selection import FIELDS, PAIRS

PAIRED = tuple(product(ORDER, repeat=2))
BILL = 4860000+COMMON
RESULTS = ("cheap", "wire", "net", "raw_harm", "harm", "worst_640000")
DIAG = ("prefix_pairs", "same_table", "different_history_same_table", "suffix_checks",
        "changed_actions", "changed_success", "changed_upload", "changed_download",
        "changed_end", "abs_upload_difference", "max_upload_difference",
        "resets", "reset_upload_change", "reset_extra_bytes", "max_reset_extra",
        "terminal_mismatches", "changed_reset_action", "changed_reset_terminal")


def group_wins(src, tasks, actions):
    wins = [0]*64
    for q, a in zip(tasks, actions, strict=True):
        wins[src.roster[q.origin, q.dest]//2] += src.truth[q][a]
    return wins


def point(src, tasks, pair):
    a, b = pair
    wins = group_wins(src, tasks, a.actions+b.actions)
    return [sum(wins), a.up+b.up, a.down+b.down, a.exchanges+b.exchanges]


def utility(record):
    cheap, up, down, n = record
    return cheap*10000-up-down-70*n


def extrema(days):
    def maximum(keys):
        return max(sum(utility(day[k]) for day in days) for k in keys)-BILL

    all_best = fixed_first = 0
    fixed_first_order = [i for i, p in enumerate(PAIRED) if p[0] == 4]
    for day in days:
        values = [utility(item) for item in day]
        all_best += max(values)
        fixed_first += max(values[k] for k in fixed_first_order)
    return dict(unrestricted=all_best-BILL, first_four=fixed_first-BILL,
                best_pair=maximum(range(len(PAIRED))),
                diagonal=maximum(i for i, p in enumerate(PAIRED) if p[0] == p[1]))


def compare_suffix(before, after, suffix, diag, truth):
    diag["prefix_pairs"] += 1
    if before.end.published != after.end.published:
        return
    diag["same_table"] += 1
    diag["different_history_same_table"] += before.end.history != after.end.history
    for k in ORDER:
        a = suffix[before.end, k]
        b = suffix[after.end, k]
        diag["suffix_checks"] += 1
        diag["changed_actions"] += a.actions != b.actions
        diag["changed_success"] += any(y[u] != y[v] for y, u, v in zip(truth, a.actions, b.actions, strict=True))
        diag["changed_upload"] += a.up != b.up
        diag["changed_download"] += a.down != b.down
        diag["changed_end"] += a.end.published != b.end.published
        gap = abs(a.up-b.up)
        diag["abs_upload_difference"] += gap
        diag["max_upload_difference"] = max(diag["max_upload_difference"], gap)
        check(a.actions == b.actions and a.down == b.down and a.end.published == b.end.published,
              "publication equivalence")


def audit(src, tasks, batches, morning, reverse, diag):
    first = {a: half(src, State(morning, morning), batches[:24], a, reverse) for a in ORDER}
    suffix, cleared = {}, {}
    for pre in first.values():
        for b in ORDER:
            if (pre.end, b) not in suffix:
                suffix[pre.end, b] = half(src, pre.end, batches[24:], b, reverse)
                cleared[pre.end, b] = half(src, pre.end, batches[24:], b, reverse, True)
    truth = [src.truth[q] for q in tasks[192:]]
    for u, v in combinations(ORDER, 2):
        compare_suffix(first[u], first[v], suffix, diag, truth)
    terminal = suffix[first[4].end, 4].end.published
    points, actual = [], []
    for a, b in PAIRED:
        pre = first[a]
        post, cold = suffix[pre.end, b], cleared[pre.end, b]
        if a == b:
            original = deploy(src, (morning,)*8, batches, a, reverse)
            check(original.actions == pre.actions+post.actions
                  and original.end == (post.end.published,)*8
                  and original.wire == pre.wire+post.wire and original.scans == pre.scans+post.scans
                  and original.count == pre.feasible+post.feasible, "two halves")
        diag["terminal_mismatches"] += post.end.published != terminal
        diag["resets"] += 1
        extra = cold.up-post.up
        diag["reset_upload_change"] += extra != 0
        diag["reset_extra_bytes"] += extra
        diag["max_reset_extra"] = max(diag["max_reset_extra"], extra)
        diag["changed_reset_action"] += post.actions != cold.actions
        diag["changed_reset_terminal"] += post.end.published != cold.end.published
        check(post.actions == cold.actions and post.down == cold.down and cold.end == post.end
              and cold.scans == post.scans and cold.feasible == post.feasible, "reset equivalence")
        points.append(point(src, tasks, (pre, post)))
        hits = sum(src.truth[q][a] for q, a in zip(tasks, pre.actions+post.actions, strict=True))
        actual.append(hits*10000-pre.wire-post.wire)
    check(actual == list(map(utility, points)), "independent match")
    return first, suffix, terminal, points, max(actual), max(v for v, p in zip(actual, PAIRED) if p[0] == 4)


def assignment(src, seed, reverse, record, reference):
    tasks, batches = inputs(src, seed)
    diag = dict.fromkeys(DIAG, 0)
    days, receipts = [], []
    morning = src.initial
    personal = (morning,)*8
    baseline = [0]*64
    best = after_four = -BILL
    segments = 0
    for qs, bs in zip(tasks, batches, strict=True):
        first, suffix, terminal, points, upper, fixed = audit(src, qs, bs, morning, reverse, diag)
        private = deploy(src, personal, bs, 0, reverse)
        personal = private.end
        baseline = [u+v for u, v in zip(baseline, group_wins(src, qs, private.actions), strict=True)]
        receipts.append((morning, first, suffix))
        days.append(points)
        segments += len(first)+2*len(suffix)
        morning = terminal
        best += upper
        after_four += fixed
    check(10000*sum(baseline)-BILL == reference["controls"]["private"], "private replay")
    ceiling = None
    if not diag["terminal_mismatches"]:
        ceiling = extrema(days)
        check(ceiling["unrestricted"] == best and ceiling["first_four"] == after_four,
              "full-period maximum")
    deployed, additional = {}, 0
    for name, raw in record.items():
        row = dict(zip(FIELDS, raw, strict=True))
        a = PAIRS[name][0] if name in PAIRS else 4
        x, trace = src.initial, []
        wins = [0]*64
        scans, feasible, wire = src.setup["scans"], 0, COMMON
        for i, b in enumerate(row["suffix"]):
            start, first, suffix = receipts[i]
            if start == x:
                pre = first[a]
                post = suffix[pre.end, b]
            else:
                check(ceiling is None, "unreachable morning")
                pre = half(src, State(x, x), batches[i][:24], a, reverse)
                post = half(src, pre.end, batches[i][24:], b, reverse)
                additional += 2
            check((x ^ pre.end.published).bit_count() == row["changes"][i], "midpoint drift")
            hit = group_wins(src, tasks[i], pre.actions+post.actions)
            wins = [u+v for u, v in zip(wins, hit, strict=True)]
            trace.extend([pre.trace, post.trace])
            scans += pre.scans+post.scans
            feasible += pre.feasible+post.feasible
            wire += pre.wire+post.wire
            x = post.end.published
        check(row["trace"] == digest(trace) and (scans, feasible, wire) ==
              (row["scans"], row["feasible"], row["wire"]), "actual deployment")
        gains = [a-b for a, b in zip(wins, baseline, strict=True)]
        net = [640000*v-wire+COMMON for v in gains]
        deployed[name] = [sum(wins), wire, sum(wins)*10000-4860000-wire,
                          sum(v < 0 for v in gains), sum(v < 0 for v in net), min(net)]
    controls = {k: reference["controls"][k] for k in ("private", "verified_live", "own_live")}
    controls.update(implicit=reference["policies"]["primary"][2], daily_oracle=reference["oracle"])
    check(deployed["k4_4"][2] == reference["controls"]["k4"], "K4 anchor")
    return dict(seed=seed, diagnostics=diag, ceilings=ceiling, daily=days, policies=deployed,
                controls=controls, segments=segments, extra_segments=additional)


def evaluate(src, records, reference, reverse, times):
    t = tick()
    rows = []
    for seed, obs, old in zip(SEEDS, records["panels"], reference["rows"], strict=True):
        check(old["seed"] == seed, "placement")
        rows.append(assignment(src, seed, reverse, obs, old))
    deltas = []
    for row in rows:
        main = row["policies"]["fresh"][2]
        options = {k: v[2] for k, v in row["policies"].items()} | row["controls"] | (row["ceilings"] or {})
        deltas.append({k: main-v for k, v in options.items()})
    summary = {}
    for k in sorted(set.intersection(*(set(v) for v in deltas))):
        vals = [v[k] for v in deltas[1:]]
        summary[k] = dict(original=deltas[0][k], mean=sum(vals)/16, minimum=min(vals),
                          maximum=max(vals), wins=sum(v > 0 for v in vals), ties=vals.count(0))
    passed = (all(summary[f"k4_{k}"]["mean"] > 0 for k in ORDER)
              and summary["delayed"]["mean"] > 0 and summary["private"]["minimum"] >= 0)
    times["audit"] = elapsed(t)
    return dict(rows=rows, pairs=list(map(list, PAIRED)), fields=list(RESULTS), summary=summary,
                passed=passed, diagonal_replays=17*12*6, private_replays=17*12)
