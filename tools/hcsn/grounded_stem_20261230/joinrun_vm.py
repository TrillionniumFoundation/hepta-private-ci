"""Two HIA V9 operations over a pair of unsigned-byte counts, with i64 scores."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hia_draft as d

GRAPH = "9d9961150ccbd39742bd3884d233f11703fc6cbc7243472f3b99ed4871e82ee8"


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _function(update):
    names = ["s", "f", "label", "credit"] if update else ["s", "f"]
    params = [d._typed(x) for x in names]
    g = d._Builder("g")
    checks = [g.range_ok(x, 255 if j < 2 else 1) for j, x in enumerate(names)]
    if update:
        # Positives increment s. A missing credit is a no-op, even at the ceiling.
        selected = g.mux(g.eq("label", g.k(1)), "s", "f")
        checks.append(g.either(g.eq("credit", g.k(0)), g.emit("compare.lt", selected, g.k(255))))
    condition = g.all(*checks)
    entry = dict(id="entry", params=params, ops=g.ops, term={
        "op": "branch", "cond": condition, "then": dict(target="ok", args=names),
        "else": dict(target="bad", args=[])})
    v = d._Builder("v")
    if update:
        args = ["a", "b", "positive", "take"]
        flag = v.eq("positive", v.k(1))
        ds = v.mux(flag, "take", v.k(0))
        df = v.mux(flag, v.k(0), "take")
        values = [v.add("a", ds), v.add("b", df)]
    else:
        args = ["a", "b"]
        values = [v.add("a", v.k(1)), v.add(v.add("a", "b"), v.k(2))]
    ok = dict(id="ok", params=[d._typed(x) for x in args], ops=v.ops, term=dict(op="ret", values=values))
    bad = dict(id="bad", params=[], ops=[], term=dict(op="trap", code="bounds"))
    return dict(name="update" if update else "score", params=params, returns=["i64", "i64"],
                effects=["trap"], entry="entry", blocks=[entry, ok, bad])


def graph():
    return dict(schema="hepta.hia.program.v9", module="joinrun",
                exports=["score", "update"], functions=[_function(False), _function(True)])


def canonical():
    data = json.dumps(graph(), sort_keys=True, separators=(",", ":")).encode("ascii")
    _need(sha256(data).hexdigest() == GRAPH, "unexpected graph")
    return data


def build():
    """Return update(s,f,label,credit), score(s,f), and their shared live report.

    label 1 credits s and label 0 credits f. credit 0 inhibits both writes.
    Out-of-range i64 operands and attempted counter overflow raise HIAProgramTrap.
    The score is a numerator/denominator pair in i64 and is never narrowed to u8.
    """
    from meta_physical import VM, SOURCE
    from hepta.hia_program_runtime import HIAProgramTrap
    raw = canonical()
    program = VM.verify_program(raw)
    _need(program.canonical_bytes == raw, "canonical program")
    SOURCE.check()
    trace = sha256()
    log = dict(program=program.sha256, source=GRAPH, bytes=len(raw), calls=0, good=0, denied=0,
               bounds=0, invalid_type=0, steps=0, trap_steps=0, peak_steps=0,
               update=0, score=0, trace=trace.hexdigest())

    def record(name, args, outcome, steps):
        trace.update(json.dumps([name, args, outcome, steps], separators=(",", ":")).encode("ascii")+b"\n")
        log["trace"] = trace.hexdigest()
        log[name] += 1
        log["calls"] += 1
        log["steps"] += steps
        log["peak_steps"] = max(log["peak_steps"], steps)

    def execute(name, args):
        if not all(type(x) is int and -(1 << 63) <= x < 1 << 63 for x in args):
            log["invalid_type"] += 1
            log["denied"] += 1
            raise ValueError("expected four or two signed i64 integers")
        try:
            r = VM.execute_program(program, name, args, max_steps=128)
        except HIAProgramTrap as exc:
            _need(exc.code == "bounds" and exc.report["program_sha256"] == program.sha256, "trap report")
            steps = exc.report["steps"]
            record(name, args, "bounds", steps)
            log["denied"] += 1
            log["bounds"] += 1
            log["trap_steps"] += steps
            raise
        _need(r["status"] == "returned" and r["function"] == name and r["word_bits"] == 64 and
              r["claims"]["finite_core_execution"] is True and r["program_sha256"] == program.sha256,
              "execution report")
        values = list(r["values"])
        _need(len(values) == 2 and all(type(x) is int for x in values), "return")
        if name == "update":
            _need(all(0 <= x <= 255 for x in values), "counter")
        else:
            _need(1 <= values[0] <= 256 and values[0] < values[1] <= 512, "probability")
        record(name, args, values, r["steps"])
        log["good"] += 1
        return values

    def update(s, f, label, credit):
        return execute("update", [s, f, label, credit])

    def score(s, f):
        return execute("score", [s, f])

    return update, score, log


if __name__ == "__main__":
    _need(sys.argv[1:] == ["--emit"], "use --emit")
    sys.stdout.buffer.write(canonical())
