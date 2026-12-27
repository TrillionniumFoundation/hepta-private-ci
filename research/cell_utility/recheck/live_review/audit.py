"""Independent aggregate audit. Unknown feedback remains unknown."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location("local_projection", Path(__file__).with_name("projection.py"))
proj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proj)
require = proj.require


def infer(owners, acts, receipts, steps):
    """The only inputs here are the menu, observed proposals and explicit answers."""
    require(set(acts) == set(receipts) and set(steps) <= set(acts), "source scope")
    require(all(type(b) is bool for b in [*receipts.values(), *steps.values()]) and
            all(type(a) is int and 0 <= a < len(owners) for a in acts.values()),
            "confirmed evidence only")
    valid = [a for a, d in enumerate(owners)
             if all((a == acts[k]) == done for k, done in receipts.items()) and
             all((d == owners[acts[k]]) == ok for k, ok in steps.items())]
    require(bool(valid), "inconsistent feedback")
    possible = {owners[a] for a in valid}
    status = {}
    for k, a in acts.items():
        d = owners[a]
        status[k] = False if d not in possible else True if len(possible) == 1 else None
    return possible, status


def final_questions(owners, acts, receipts):
    possible, status = infer(owners, acts, receipts, {})
    # Enumerate distinct unknown proposed domains in source order.
    q = list(dict.fromkeys(owners[acts[k]] for k in acts if status[k] is None))
    other = bool(possible - set(q))
    outcomes = len(q) + int(other)
    return q, min(len(q), outcomes-1), (outcomes-1).bit_length()


def prefix_questions(owners, actions, receipts, acknowledge):
    """Earliest legal time: the host has just received a separate terminal verdict."""
    seen, bits, direct = {}, {}, {}
    for k, a in actions.items():
        seen[k], bits[k] = a, receipts[k]
        _, support = infer(owners, seen, bits, direct)
        if support[k] is None:
            direct[k] = acknowledge(k, owners[a])
    return direct


def restrict(d, keys):
    return {k: v for k, v in d.items() if k in keys}


def supported(status):
    return {k for k, ok in status.items() if ok is True}


def summarize(rows, owners):
    keys = proj.KEYS
    totals, depth = Counter(), Counter()
    states = {mask: Counter() for mask in range(8)}
    masks, targets = [[], []], [[], []]
    for actions, label in rows:
        # Independent benchmark adjudicator. Never passed into infer or final_questions.
        d = owners[label]
        receipts = {k: a == label for k, a in actions.items()}
        correct = {k for k, a in actions.items() if owners[a] == d}
        positive = {k for k, v in receipts.items() if v}
        possible, terminal = infer(owners, actions, receipts, {})
        require(d in possible, "missing world")
        q, atom, grouped = final_questions(owners, actions, receipts)
        require(not q or atom == len(q), "no outside domain")
        depth[atom] += 1
        totals["offline_atomic_worst"] += atom
        totals["offline_grouped_worst"] += grouped
        totals["offline_source_order_questions"] += q.index(d)+1 if d in q else len(q)
        totals["unresolved_route_events"] += sum(v is None for v in terminal.values())
        totals["resolved_negative_route_events"] += sum(v is False for v in terminal.values())
        totals["positive_route_events_from_terminal"] += len(supported(terminal))
        totals["terminal_successes"] += len(positive)
        totals["benchmark_route_events"] += len(correct)
        totals["no_success_but_true_step_rows"] += bool(correct and not positive)
        totals["full_reply_rows"] += bool(positive)
        totals["route_rows"] += bool(correct)
        totals["possible_route_rows_from_terminal"] += bool(positive or q)
        totals["inferred_sibling_route_events"] += len(supported(terminal)-positive)
        independent = 0
        plan = {}
        for k in actions:
            _, solo = infer(owners, {k: actions[k]}, {k: receipts[k]}, {})
            independent += solo[k] is None
            totals["separable_questions_"+k] += solo[k] is None
            if k == "m" and solo[k] is None:
                plan[k] = owners[actions[k]] == d
        totals["separable_questions_all_withdrawals"] += independent
        step = prefix_questions(owners, actions, receipts, lambda k, proposed: proposed == d)
        totals["online_questions"] += len(step)
        plan.update({k: v for k, v in step.items() if k != "m"})
        totals["planned_q_s_m_questions"] += len(plan)
        for k in keys:
            totals["online_questions_"+k] += k in step
        _, joint = infer(owners, actions, receipts, step)
        require(None not in joint.values() and supported(joint) == correct, "stream agreement")
        for j, (live, answer) in enumerate(((correct, d), (positive, label))):
            masks[j].append(sum(1 << keys.index(k) for k in live))
            targets[j].append(answer if live else -1)
        for mask, row in states.items():
            remaining = {k for j, k in enumerate(keys) if mask & (1 << j)}
            a = restrict(actions, remaining)
            bits = restrict(receipts, remaining)
            extras = restrict(step, remaining)
            _, t = infer(owners, a, bits, {})
            _, now = infer(owners, a, bits, extras)
            oracle = correct & remaining
            if mask in (7, 5, 4, 0):
                _, scheduled = infer(owners, a, bits, restrict(plan, remaining))
                require(None not in scheduled.values() and supported(scheduled) == oracle,
                        "planned withdrawal path")
                row["planned_retained_routes"] += bool(supported(scheduled))
            require(supported(t) <= supported(now) <= oracle, "soundness")
            before = supported(terminal) & remaining
            row["full_rows"] += bool(positive & remaining)
            row["benchmark_routes"] += bool(oracle)
            row["terminal_routes"] += bool(supported(t))
            row["terminal_stale_support_events"] += len(before - supported(t))
            row["terminal_stale_rows"] += bool(before and not supported(t))
            row["online_retained_routes"] += bool(supported(now))
            row["online_missing_support_events"] += len(oracle - supported(now))
            row["online_missing_routes"] += bool(oracle and not supported(now))
            row["online_unresolved_route_events"] += sum(v is None for v in now.values())
    return {"questions": dict(totals), "atomic_depth_histogram": dict(sorted(depth.items())),
            "survivors": {"".join(k for i, k in enumerate(keys) if mask & 1 << i) or "-":
                          dict(t) for mask, t in states.items()},
            "benchmark_ledger_digests": [proj.digest([b, v]) for b, v in zip(masks, targets)]}


def check_receipts(record, source, guesses, truth, owners, batches, prior):
    previous_route, previous_leaf = prior
    require(record["source"] == 1 << proj.KEYS.index(source) and
            len(record["order"]) == len(truth), "receipt binding")
    for t, batch in enumerate(batches):
        require(sorted(record["order"][4*t:4*t+4]) == sorted(batch), "receipt batch")
    leaf = {i for i, a in enumerate(guesses) if a == truth[i]}
    route = {i for i, a in enumerate(guesses) if owners[a] == owners[truth[i]]}
    require(record["status"] == {"complete": len(leaf), "prefix": len(route-leaf),
                                 "reject": len(guesses)-len(route)} and
            record["edits"] == [len(route-previous_route), len(leaf-previous_leaf)], "receipt")
    return previous_route | route, previous_leaf | leaf


def main(path):
    read = proj.reader(path)
    panel, cache = read("massive_panel.json"), read("massive_cached.json")
    owners = panel["owners"]
    groups = proj.menus(owners)
    require(len(groups) == 18 and len(owners) == 60, "menu")
    batches, truth = proj.assignment(panel)
    guesses, prefix = {}, {}
    prior = set(), set()
    union = [set(), set(), set()]
    before = {}
    for j, k in enumerate(proj.KEYS):
        before[k] = {"previously_executed": len(truth) if j else 0,
                     "previous_route_support": len(prior[0]),
                     "previous_leaf_support": len(prior[1])}
        meta = read("massive_%s.json" % k)
        require(meta["key"] == k and meta["panel"] == cache["panel"], "teacher binding")
        x, detail, guesses[k] = proj.reconstruct(read, meta, groups)
        prior = check_receipts(cache["results"][j], k, guesses[k], truth, owners, batches, prior)
        prefix[k], bounds = proj.timing(x, detail, groups, owners, truth, guesses[k], batches)
        for target, subset in zip(union, bounds):
            target.update(subset)
    rows = [({k: guesses[k][i] for k in proj.KEYS}, label) for i, label in enumerate(truth)]
    result = summarize(rows, owners)
    require(result["benchmark_ledger_digests"] == cache["states"], "source/target ledger")
    result["earlier_wave_same_row"] = before
    result["prior_rounds_only"] = prefix
    result["prior_rounds_only_union"] = {"routes": len(union[0]),
                                        "complete_interval": [len(s) for s in union[1:]]}
    result["dataset"] = {"rows": len(truth), "invocations": 3*len(truth), "batches": len(batches),
                         "commit": proj.PIN, "new_SDK_or_model_calls": 0}
    return result


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), sort_keys=True, indent=2))
