"""Chronological updater transplant with cold replay and an independent arithmetic path."""
from collections import Counter
import csv
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from check_trace import H, link

Q = 1 << 24
NAMES = (
    "monthly-airline-passengers", "monthly-car-sales", "monthly-mean-temp",
    "monthly-robberies", "monthly-sunspots", "monthly-writing-paper-sales",
    "monthly_champagne_sales", "daily-min-temperatures", "daily-total-female-births",
    "yearly-water-usage",
)
RULES = [(tau, margin) for tau in (1, 3, 7, 31, 127) for margin in (0, Q//256, Q//64, Q//16)]
BASE = RULES.index((7, 0))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def clip(z):
    return min(4*Q, max(-4*Q, z))


def source(folder, name):
    raw = (folder/(name+".csv")).read_bytes()
    rows = list(csv.reader(raw.decode().splitlines()))
    check(len(rows) > 60 and all(len(row) == 2 for row in rows), "shape")
    values = [Fraction(row[-1]) for row in rows[1:]]
    a, b = len(values)*2//5, len(values)*7//10
    lag = 12 if name.startswith("monthly") else 7 if name.startswith("daily") else 1
    lo, hi = min(values[:a]), max(values[:a])
    scaled = [((z-lo)*2*Q+(hi-lo))//(2*(hi-lo)) for z in values]
    return scaled, lag, a, b, sha256(raw).hexdigest()


class Step:
    def __init__(self, path=None):
        self.api = link(path) if path else None
        self.calls = Counter()

    def __call__(self, x, y, tau, purpose):
        self.calls[purpose] += 1
        if self.api:
            result = self.api(x+H, y+H, tau, 1)-H
            check(min(x, y) <= result <= max(x, y), "temporal output")
            return result
        signed = x*tau+y
        return (1 if signed >= 0 else -1)*(abs(signed)//(tau+1))


def panel(values, lag, step):
    # No forecasting function receives a future window. Update only after output.
    history = []
    trace = []
    for value in values:
        if len(history) >= lag+1:
            row = [history[-1], history[-lag],
                   clip(history[-lag]+history[-1]-history[-lag-1]), *trace]
            yield row, value
        history.append(value)
        trace = [step(x, value, tau, "signal") for x, tau in
                 zip(trace, (1, 3, 7, 31))] if trace else [value]*4


def choose(xs):
    return min(range(len(xs)), key=xs.__getitem__)


def best(rows):
    return choose([sum(abs(seq[j]-y) for seq, y in rows) for j in range(7)])


def track(rows, initial, rule, step):
    tau, margin = RULES[rule]
    active = initial
    loss = None
    cost, switches = 0, 0
    actions = bytearray()
    for preds, y in rows:
        actions.append(active)
        cost += abs(preds[active]-y)
        now = [abs(p-y) for p in preds]
        loss = now if loss is None else [
            step(x, v, tau, "loss") for x, v in zip(loss, now, strict=True)]
        challenger = choose(loss)
        if loss[challenger]+margin < loss[active]:
            active = challenger
            switches += 1
    # Count updates issued, including a terminal change without a later use.
    return [cost, switches, sha256(actions).hexdigest()]


def prepare(folder, step):
    first = {}
    for name in NAMES:
        series, lag, a, b, source_hash = source(folder, name)
        prefix = list(panel(list(map(clip, series[:b])), lag, step))
        a_rows, b_rows = prefix[:a-lag-1], prefix[a-lag-1:]
        check(len(b_rows) == b-a, "split")
        p0 = best(a_rows)
        outcomes = [track(b_rows, p0, r, step) for r in range(len(RULES))]
        first[name] = dict(rows=len(series), split=[a, b], lag=lag, file=source_hash,
                           p0=p0, p1=best(b_rows), b=outcomes, local=choose([r[0] for r in outcomes]))
    for name in NAMES:
        other = [first[n] for n in NAMES if n != name]
        scores = [sum(Fraction(s["b"][j][0], s["split"][1]-s["split"][0]) for s in other)
                  for j in range(len(RULES))]
        first[name]["transfer"] = choose(scores)
    return first


def lock(folder, lib, path):
    step = Step(lib)
    choices = prepare(folder, step)
    raw = encode(dict(choices=choices, calls=dict(step.calls), library=sha256(lib.read_bytes()).hexdigest()))
    with path.open("xb") as f:
        f.write(raw)
    print(json.dumps(dict(pin=sha256(raw).hexdigest(), calls=step.calls,
                          sources={name: [r["file"], r["rows"], r["lag"], r["split"],
                                          r["p0"], r["p1"], r["local"], r["transfer"]]
                                   for name, r in choices.items()}), sort_keys=True, indent=2))


def consume(folder, name, choice, step):
    series, lag, a, b, source_hash = source(folder, name)
    check(choice["file"] == source_hash, name)
    rows = list(panel(list(map(clip, series)), lag, step))[b-lag-1:]
    check(len(rows) == len(series)-b, "C rows")
    errors = {k: Fraction(0) for k in ("fixed0", "fixed1", "last", "season", "average", "oracle")}
    for pred, y in rows:
        for label, j in (("fixed0", choice["p0"]), ("fixed1", choice["p1"]),
                         ("last", 0), ("season", 1)):
            errors[label] += abs(pred[j]-y)
        errors["average"] += abs(Fraction(sum(pred), 7)-y)
        errors["oracle"] += min(abs(x-y) for x in pred)
    logs = {}
    for i in range(2):
        for j, rule in enumerate((BASE, choice["transfer"])):
            key = f"p{i}i{j}"
            logs[key] = track(rows, choice[f"p{i}"], rule, step)
            errors[key] = logs[key][0]
    logs["local"] = track(rows, choice["p0"], choice["local"], step)
    errors["local"] = logs["local"][0]
    return errors, logs, len(rows), sum(clip(x) != x for x in series)


def report(folder, lib, path, pin):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == pin, "selection lock")
    locked = json.loads(raw)
    check(sha256(lib.read_bytes()).hexdigest() == locked["library"], "library")
    reference = Step()
    check(prepare(folder, reference) == locked["choices"] and
          dict(reference.calls) == locked["calls"], "B selection")
    native = Step(lib)
    by_source, avg, winners = {}, Counter(), []
    for name in NAMES:
        c = locked["choices"][name]
        result = consume(folder, name, c, native)
        check(result == consume(folder, name, c, reference), "C actions")
        errors, logs, n, clipped = result
        mae = {k: Fraction(v, n*Q) for k, v in errors.items()}
        controls = ("fixed0", "fixed1", "last", "season", "average", "local")
        if all(mae[f"p{i}i1"] < min(mae[r] for r in (*controls, f"p{i}i0")) for i in range(2)):
            winners.append(name)
        mae["delta0"] = mae["p0i1"]-mae["p0i0"]
        mae["delta1"] = mae["p1i1"]-mae["p1i0"]
        mae["interaction"] = mae["delta1"]-mae["delta0"]
        avg.update(mae)
        by_source[name] = dict(c_rows=n, clipped=clipped, parents=[c["p0"], c["p1"]],
                               transfer=RULES[c["transfer"]], local=RULES[c["local"]],
                               traces=logs, mae={k: round(float(v), 9) for k, v in mae.items()})
    print(json.dumps(dict(pin=pin, calls=dict(native.calls), by_source=by_source,
                          pass_sources=winners, all_pass=len(winners) == len(NAMES),
                          mean={k: round(float(v/len(NAMES)), 9) for k, v in avg.items()}),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        lock(*map(Path, sys.argv[2:]))
    elif sys.argv[1] == "report":
        report(*map(Path, sys.argv[2:5]), sys.argv[5])
    else:
        raise SystemExit("freeze or report")
