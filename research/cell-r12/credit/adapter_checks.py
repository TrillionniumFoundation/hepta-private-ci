"""Schema and aggregation checks using declared artificial fixtures only."""
import base64
import copy
import gzip
import json
from dataclasses import replace
from fractions import Fraction as F

from analyze import CONTROLS, MARGIN, NAMES, STRATA, build_books, combine, costs_for, forecast
from bound import lower_gain, variance_gain
from protocol import Book, Manifest, Receipt, digest
from review_study import development_bill


def must_fail(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("unbound observation was accepted")


def packed(data):
    return base64.b85encode(gzip.compress(json.dumps(data, sort_keys=True, separators=(",", ":")).encode(), mtime=0)).decode()


def fixture():
    task, replicate = "CartPole-v1", 0
    conditions = {}
    for name in ("adaptive",)+CONTROLS:
        fake = {"fixture_only": True, "task": task, "condition": name}
        conditions[name] = {"snapshot_digest": digest(fake), "snapshot": packed(fake)}
    selection = dict(profile="registered", task=task, replicate=replicate, conditions=conditions,
                     selection_records=[dict(condition="adaptive", adopted="fixture", winner=0, selection_means=[.3]),
                                        dict(condition="fixed_author", adopted="fixture", winner=0, selection_means=[.1])])
    dispatches, rows = {}, []
    for j, control in enumerate(CONTROLS):
        for i in range(512):
            key = f"{task}/{replicate}/{control}/{i}"
            arm = (i+j) % 2
            dispatches[key] = dict(episode_id=key, comparison=control, coin=arm, seed=j*1024+i)
            if i == 0:
                chosen = "adaptive" if arm else control
                counts = dict.fromkeys(NAMES, 0)
                counts["env_steps"] = 125
                rows.append(dict(**dispatches[key], propensity=.5, snapshot_digest=conditions[chosen]["snapshot_digest"],
                                 steps=125, reward_01=.25, op_counts=counts,
                                 trajectory_digest=digest([key, "fixture trajectory"]),
                                 final_state_digest=digest([key, "fixture terminal state"])))
    audit = dict(task=task, replicate=replicate, n_per_comparison=512, rows=rows, dispatch_plan=dispatches)
    return selection, audit


def aggregation():
    books = []
    for j in range(4):
        c = costs_for("CartPole-v1", "metered")
        m = Manifest(*(digest([j, k]) for k in range(6)), costs=c, task="CartPole-v1", generation=1,
                     strata=STRATA, reward_prediction=F(j+1, 5), gain_prediction=F(j-2, 10), margin=MARGIN)
        book = Book(m)
        for i in range(3):
            t, _ = book.issue(str(i), (j+i) % 2)
            if i != j % 3:
                book.receive(Receipt(t.sha, t.program, t.initial_state, F(j+i, 6), (125, 1000, 2000, 1000, 1000, 0),
                                     digest([j, i, "t"]), digest([j, i, "s"])))
        books.append(book)
    row = combine(books)
    alpha = F(1, 8800)
    c = books[0].manifest.costs
    hsum, ksum, sq, pending = F(0), F(0), F(0), []
    residual_cap = max(b.manifest.estimator_range+abs(b.manifest.gain_prediction) for b in books)
    # Independent explicit interleaving traverses each issued unit.
    for i in range(3):
        for b in books:
            m, t = b.manifest, b.tickets[i]
            hsum += b.values[i]
            if i in b.utilities:
                g = 2*(2*t.arm-1)*(b.utilities[i]-m.center)
                ksum += g
                sq += (g-m.gain_prediction)**2
            else:
                endpoints = [2*(2*t.arm-1)*(u-m.center) for u in (c.low, c.high)]
                pending.append((1, min(endpoints), max(endpoints), m.gain_prediction))
    const = lower_gain(12, hsum, c.width, alpha)
    var = variance_gain(ksum, sq, pending, F(0), residual_cap, alpha)
    assert row["mean_lower"] == max(const, var)/12
    assert row["constant_lower"] == const/12 and row["variance_lower"] == var/12
    assert row["observed"] == 8 and row["missing"] == 4
    must_fail(lambda: combine(books[:3]))
    return dict(programs=4, compared_terms=12, unresolved=4)



def root_cost_checks():
    conditions = {}
    for i, name in enumerate(("adaptive",)+CONTROLS):
        root = {} if name == "handwritten" else {"env_steps": 100, "value_madds": 1000}
        own = 0 if name == "handwritten" else i+1
        conditions[name] = dict(cost={"env_steps": root.get("env_steps", 0)+own,
                                      "value_madds": root.get("value_madds", 0)},
                                root_cost_included=root)
    s = dict(task="CartPole-v1", conditions=conditions,
             root_cost={"env_steps": 100, "value_madds": 1000},
             physical_root_cost={"env_steps": 300, "value_madds": 3000})
    bill = development_bill(s, "metered")
    own = sum(i+1 for i, name in enumerate(("adaptive",)+CONTROLS) if name != "handwritten")
    assert bill["actual_operation_counts"] == dict(env_steps=300+own, feature_coordinates=0,
        value_madds=3000, trace_coordinates=0, weight_coordinates=0, birth_distance_coordinates=0)
    assert bill["actual_shared_root_total"] == F(300+own, 10000)+F(3000, 10**8)
    old = copy.deepcopy(s)
    old.pop("physical_root_cost")
    before = development_bill(old, "metered")
    assert bill["actual_shared_root_total"]-before["actual_shared_root_total"] == F(200, 10000)+F(2000, 10**8)
    bad = copy.deepcopy(s)
    bad["conditions"]["adaptive"].pop("root_cost_included")
    must_fail(lambda: development_bill(bad, "metered"))
    return dict(physical_roots=3, included_logical_roots=11,
                extra_actual_env_steps_retained=200, extra_actual_value_madds_retained=2000)

def run():
    s, a = fixture()
    assert forecast(s, "fixed_author") == (F(1, 5), F(1, 5), "sealed development means")
    assert forecast(s, "handwritten") == (F(1, 2), F(0), "fixed fallback")
    books = build_books(s, a, digest("fixture engine"))
    assert len(books) == 22
    for b, _ in books.values():
        report = b.report()
        assert report["n"] == 512 and report["observed"] == 1 and report["missing"] == 511
        assert report["mean_lower"] < 0 and b.manifest.margin == F(1, 100)
    malformed = []
    bad = copy.deepcopy(a)
    bad["rows"][0]["coin"] ^= 1
    malformed.append(bad)
    bad = copy.deepcopy(a)
    bad["rows"][0]["seed"] += 1
    malformed.append(bad)
    bad = copy.deepcopy(a)
    bad["rows"][0]["snapshot_digest"] = digest("wrong state")
    malformed.append(bad)
    bad = copy.deepcopy(a)
    bad["rows"][0]["reward_01"] = 1.
    malformed.append(bad)
    bad = copy.deepcopy(a)
    bad["rows"][0]["op_counts"]["weight_coordinates"] = 10**10
    malformed.append(bad)
    bad = copy.deepcopy(a)
    bad["rows"].append(copy.deepcopy(bad["rows"][0]))
    malformed.append(bad)
    bad = copy.deepcopy(a)
    bad["n_per_comparison"] = 511
    malformed.append(bad)
    bad = copy.deepcopy(a)
    bad["dispatch_plan"].pop(next(iter(bad["dispatch_plan"])))
    malformed.append(bad)
    for invalid in malformed:
        must_fail(lambda: build_books(s, invalid, digest("fixture engine")))
    return dict(fixture_not_an_experiment=True, partial_comparisons=len(books),
                declined_schema_changes=len(malformed), aggregation=aggregation(), roots=root_cost_checks())


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
