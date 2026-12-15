"""Apply R12 credit to the plasticity agent's actually executed episode records.

No unexecuted arm is run by this script. Development forecasts are frozen from
selection records; the same formulas and resource prices apply to every control.
"""
import argparse
import base64
import gzip
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

from bound import alpha_for, lower_gain, variance_gain
from protocol import Book, Costs, Manifest, Receipt, digest

NAMES = ("env_steps", "feature_coordinates", "value_madds", "trace_coordinates",
         "weight_coordinates", "birth_distance_coordinates")
TASKS = {"CartPole-v1": (4, 2, 500), "MountainCar-v0": (2, 3, 200)}
STRATA = 220
MARGIN = F(1, 100)
CONTROLS = ("fixed_author", "direct_search", "fixed_dictionary", "handwritten",
            "no_perception", "no_memory", "no_specialist", "no_differentiation",
            "no_author", "no_margin", "no_learning")


def unpack(value):
    return json.loads(gzip.decompress(base64.b85decode(value)))


def costs_for(task, profile):
    d, actions, horizon = TASKS[task]
    caps = (horizon, 2*horizon*d*72, 2*horizon*actions*577,
            horizon*(actions+1)*577, horizon*actions*577, 0)
    prices = tuple(F(0) for _ in NAMES) if profile == "free" else (F(1, 10000),)+(F(1, 10**8),)*5
    if profile not in ("free", "metered"):
        raise ValueError("unknown predeclared cost profile")
    return Costs(NAMES, caps, prices)


def forecast(selection, control):
    means = {}
    for row in selection["selection_records"]:
        if "adopted" in row:
            means[row["condition"]] = F(str(row["selection_means"][row["winner"]]))
    if "adaptive" not in means or control not in means:
        return F(1, 2), F(0), "fixed fallback"
    a, b = means[control], means["adaptive"]
    if not 0 <= a <= 1 or not 0 <= b <= 1:
        raise ValueError("invalid development return forecast")
    return (a+b)/2, b-a, "sealed development means"


def read_json(path):
    raw = path.read_bytes()
    raw = gzip.decompress(raw) if path.suffix == ".gz" else raw
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def validate(selection, audit):
    if selection["profile"] != "registered":
        raise ValueError("expected presealed registered snapshots")
    if (selection["task"], selection["replicate"]) != (audit["task"], audit["replicate"]):
        raise ValueError("audit/selection task mismatch")
    if set(selection["conditions"]) != set(CONTROLS) | {"adaptive"}:
        raise ValueError("registered comparison set changed")
    states = {}
    for name, entry in selection["conditions"].items():
        state = unpack(entry["snapshot"])
        if digest(state) != entry["snapshot_digest"]:
            raise ValueError("sealed state digest does not match its bytes")
        states[name] = state
    return states


def build_books(selection, audit, engine, delivery="all"):
    """Replay all declared dispatches. Return delays are analysis-only perturbations."""
    states = validate(selection, audit)
    task, replicate = selection["task"], selection["replicate"]
    n = audit["n_per_comparison"]
    if type(n) is not int or n != 512:
        raise ValueError("unregistered episode count")
    dispatches = audit.get("dispatch_plan")
    if not isinstance(dispatches, dict):
        raise ValueError("the frozen randomization plan is required")
    rows = {}
    for row in audit["rows"]:
        key = row["episode_id"]
        if key in rows:
            raise ValueError("duplicate terminal episode identity")
        rows[key] = row
    books = {}
    for control in selection["conditions"]:
        if control == "adaptive":
            continue
        pred, gain, forecast_source = forecast(selection, control)
        for profile in ("free", "metered"):
            m = Manifest(parent=digest(states[control]), child=digest(states["adaptive"]),
                         parent_state=digest(states[control]), child_state=digest(states["adaptive"]),
                         engine=engine, environment=digest([engine, task, TASKS[task]]),
                         costs=costs_for(task, profile), task=task, generation=1, strata=STRATA,
                         reward_prediction=pred, gain_prediction=gain, margin=MARGIN)
            book = Book(m)
            for i in range(n):
                key = f"{task}/{replicate}/{control}/{i}"
                row = rows.get(key)
                planned = dispatches.get(key)
                if planned is None:
                    raise ValueError("dispatch identity absent from frozen plan")
                if row is not None and any(row[field] != planned[field] for field in ("coin", "seed", "comparison")):
                    raise ValueError("terminal record changed the planned coin, seed or comparator")
                if row is None:
                    # The explicit presealed plan supplies assignments for omitted
                    # outcomes. A bare outcome file cannot invent their coin bits.
                    plan = planned
                    if plan is None:
                        raise ValueError("missing outcome also lacks its presealed dispatch")
                    arm = plan["coin"]
                else:
                    arm = row["coin"]
                    if row["comparison"] != control or row["propensity"] != .5:
                        raise ValueError("assignment disagrees with this comparison")
                    chosen = "adaptive" if arm else control
                    if row["snapshot_digest"] != digest(states[chosen]):
                        raise ValueError("terminal outcome refers to another frozen program")
                ticket, fresh = book.issue(key, arm)
                assert fresh
                if row is None:
                    continue
                steps = row["steps"]
                if type(steps) is not int or not 1 <= steps <= TASKS[task][2]:
                    raise ValueError("invalid complete-episode horizon")
                reward = F(steps, 500) if task == "CartPole-v1" else F(200-steps, 199)
                if abs(float(reward)-row["reward_01"]) > 1e-14:
                    raise ValueError("episode reward differs from its declared scoring rule")
                if set(row["op_counts"]) != set(NAMES) or row["op_counts"]["env_steps"] != steps:
                    raise ValueError("resource counters are missing or inconsistent")
                usage = tuple(row["op_counts"][k] for k in NAMES)
                receipt = Receipt(ticket.sha, ticket.program, ticket.initial_state, reward, usage,
                                  row["trajectory_digest"], row["final_state_digest"])
                # This sensitivity treatment is fixed and deliberately depends
                # on observed utility. It can never remove a dispatch from n.
                if delivery == "all":
                    visible = True
                elif delivery == "drop_one_in_twenty":
                    visible = int(hashlib.sha256(key.encode()).hexdigest(), 16) % 20 != 0
                elif delivery == "positive_first":
                    visible = (2*arm-1)*(2*reward-1) >= 0
                else:
                    raise ValueError("unknown delivery treatment")
                if visible:
                    book.receive(receipt)
            book.close()
            books[(task, replicate, control, profile)] = (book, forecast_source)
    expected = {f"{task}/{replicate}/{control}/{i}" for control in selection["conditions"]
                if control != "adaptive" for i in range(n)}
    if set(dispatches) != expected:
        raise ValueError("randomization plan has an incorrect identity set")
    if not set(rows) <= expected:
        raise ValueError("unplanned episode identity in outcome file")
    return books


def summarize(book, forecast_source):
    report = book.report()
    return dict(report, accepted=report["mean_lower"] > book.manifest.margin,
                reward_prediction=book.manifest.reward_prediction,
                gain_prediction=book.manifest.gain_prediction, forecast_source=forecast_source,
                utility_low=book.manifest.costs.low, utility_high=book.manifest.costs.high)


def combine(books, rounds=None):
    """Equal amounts of each of the four preselected training replicates."""
    if len(books) != 4 or len({b.manifest.task for b in books}) != 1:
        raise ValueError("the registered aggregate has four programs in one task")
    counts = [len(b.tickets) for b in books]
    if len(set(counts)) != 1:
        raise ValueError("unequal assigned sample counts across replicates")
    k = counts[0] if rounds is None else rounds
    if type(k) is not int or not 1 <= k <= counts[0]:
        raise ValueError("aggregate only complete interleaved rounds")
    n = 4*k
    widths = {b.manifest.costs.width for b in books}
    if len(widths) != 1:
        raise ValueError("aggregate requires the frozen common resource caps and prices")
    width = next(iter(widths))
    total = sum((sum(b.values[:k], F(0)) for b in books), F(0))
    const = lower_gain(n, total, width, alpha_for(F(1, 20), 1, STRATA))
    known, squares, ranges, scales = F(0), F(0), [], []
    observed = 0
    for b in books:
        m = b.manifest
        scales.append(m.estimator_range+abs(m.gain_prediction))
        terms = [2*(2*b.tickets[i].arm-1)*(u-m.center) for i, u in b.utilities.items() if i < k]
        known += sum(terms, F(0))
        observed += len(terms)
        squares += sum(((v-m.gain_prediction)**2 for v in terms), F(0))
        pending = [sum(t.arm == a and i not in b.receipts for i, t in enumerate(b.tickets[:k])) for a in (0, 1)]
        ranges += [(pending[0], -2*(m.costs.high-m.center), -2*(m.costs.low-m.center), m.gain_prediction),
                   (pending[1], 2*(m.costs.low-m.center), 2*(m.costs.high-m.center), m.gain_prediction)]
    var = variance_gain(known, squares, ranges, F(0), max(scales), alpha_for(F(1, 20), 1, STRATA))
    bound = max(const, var)
    return dict(n=n, observed=observed, missing=n-observed, mean_lower=bound/n,
                constant_lower=const/n, variance_lower=var/n, accepted=bound/n > MARGIN,
                sum_lower=total, variance_estimate_sum=known, residual_squares=squares,
                alpha=alpha_for(F(1, 20), 1, STRATA), program_manifests=[b.manifest.sha for b in books])


def display(value):
    if isinstance(value, F):
        return float(value)
    if isinstance(value, dict):
        return {str(k): display(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [display(v) for v in value]
    return value



def load_triplet(selection_path, audit_path, plan_path):
    selection, s_sha = read_json(selection_path)
    audit, a_sha = read_json(audit_path)
    plan, p_sha = read_json(plan_path)
    if selection.get("phase") != "selection" or audit.get("phase") != "audit":
        raise ValueError("input artifacts have incorrect phases")
    if selection.get("sources") != audit.get("sources") or not selection.get("sources"):
        raise ValueError("selection and audit source manifests differ")
    if selection.get("numpy") != audit.get("numpy"):
        raise ValueError("selection and audit numerical engines differ")
    python_versions = audit.get("execution_python_versions", [audit["python"]])
    if (not isinstance(python_versions, list) or not python_versions
            or any(not isinstance(v, str) or not v for v in python_versions)
            or audit["python"] not in python_versions):
        raise ValueError("audit omitted an executed interpreter version")
    engine = digest(dict(sources=audit["sources"], python_versions=sorted(set(python_versions)),
                         numpy=audit["numpy"]))
    s, a = selection["result"], audit["result"]
    if a.get("selection_sha256") != s_sha:
        raise ValueError("audit is not bound to these exact sealed selection bytes")
    if a.get("plan_sha256") != p_sha or plan.get("selection_sha256") != s_sha:
        raise ValueError("audit is not bound to this exact randomization plan")
    if plan.get("schema") != "cell-r12-randomized-audit-1" or plan.get("n_per_comparison") != 512:
        raise ValueError("unexpected randomization plan schema or sample count")
    if len(plan["trials"]) != len({r["episode_id"] for r in plan["trials"]}):
        raise ValueError("duplicate randomization plan identity")
    if any(type(r["seed"]) is not int or not 0 <= r["seed"] < 2**64 for r in plan["trials"]):
        raise ValueError("invalid planned environment seed")
    if (plan["task"], plan["replicate"]) != (s["task"], s["replicate"]):
        raise ValueError("plan identity mismatch")
    a["dispatch_plan"] = {r["episode_id"]: r for r in plan["trials"]}
    metadata = dict(selection_sha256=s_sha, audit_sha256=a_sha, plan_sha256=p_sha,
                    engine=engine, sources=audit["sources"], python=audit["python"], numpy=audit["numpy"],
                    execution_python_versions=sorted(set(python_versions)),
                    execution_id=audit.get("execution_id"),
                    task=s["task"], replicate=s["replicate"], complete=audit.get("complete", False))
    return s, a, metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--delivery", choices=("all", "drop_one_in_twenty", "positive_first"), default="all")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    s, a, metadata = load_triplet(args.selection, args.audit, args.plan)
    books = build_books(s, a, metadata["engine"], args.delivery)
    result = dict(metadata, delivery=args.delivery,
                  comparisons={"/".join(map(str, key)): summarize(b, src) for key, (b, src) in books.items()})
    args.output.write_text(json.dumps(display(result), sort_keys=True, indent=2)+"\n")
    print("analyzed", len(books), "registered comparisons")
