"""No official test split accessed. Only synthetic changes and a fixed training subdivision."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from ..telemetry.corpus import METHODS
from ..alerts.data import matched
from .online import MODES, TRAINED, run
from .pipe import reader
from .teaching import HERE, lessons, load


def now():
    return perf_counter_ns(), process_time_ns()


def spent(t):
    r, c = now()
    return dict(wall_ns=r-t[0], parent_cpu_ns=c-t[1])


def reversal(sender, tasks, name, parts):
    flipped = run(tasks, name, parts["rows"], parts["prior"], flip=True)
    assert sender[0] == flipped[0] and sender[4:] == flipped[4:]
    pos = 0
    for task in tasks:
        for trial in task:
            for group in trial:
                end = pos+len(group)
                assert sender[3][pos:end] == flipped[3][pos:end][::-1]
                pos = end
    assert pos == len(sender[3])


def evaluate(key, training, stream, codes, reader):
    reader.setup(stream)
    table = {}
    for matched_volume, names in ((False, MODES), (True, TRAINED)):
        result = {}
        for name in names:
            teaching = lessons(training, codes, key, name, matched_volume)
            assert teaching["mode"] == name
            sender = run(stream, name, teaching["rows"], teaching["prior"])
            assert sender[0]["bits"] <= sender[0]["ceiling"]
            row = dict(**sender[0], teaching=teaching["events"])
            row["wire"] = reader.deliver(stream, name, teaching, sender)
            if name in ("KT", "KTLL"):
                row["arithmetic"] = reader.arithmetic(stream, name, teaching)
            else:
                reversal(sender, stream, name, teaching)
            result[name] = row
        if not matched_volume:
            assert {k: v for k, v in result["unknown"].items() if k != "wire"} == {
                k: v for k, v in result["D"].items() if k != "wire"}
        else:
            assert len({x["teaching"] for x in result.values()}) == 1
        table["equal" if matched_volume else "main"] = result
    return table


def switch(key, training, dev, codes):
    other = matched(key)
    assert key != other and codes[key] == codes[other]
    stream = dev[key][:18]+dev[other][18:]
    out = {}
    for name in ("D", "late", "count", "static"):
        teaching = lessons(training, codes, key, name)
        row = run(stream, name, teaching["rows"])
        reversal(row, stream, name, teaching)
        out[name] = dict(total=row[0])
        for stage, a, b in (("pre", 0, 18), ("first", 18, 19), ("early", 18, 22), ("tail", 22, 37)):
            acc = Counter()
            for x in row[-1][a:b]:
                acc.update(x)
            out[name][stage] = dict(acc)
    return out


def synthetic():
    out = []
    for warm in (1, 8, 64):
        for parallel in (1, 4):
            for new in (1, 4):
                # Four separate trials per task keep the same method in the same initial context.
                sequence = [2]*warm+[new]*24
                stream = tuple(tuple((((2, y),)*parallel,) for y in labels)
                               for labels in (sequence[i:i+4] for i in range(0, len(sequence), 4)))
                for name in ("D", "late", "count"):
                    row = run(stream, name)
                    ok = [row[3][i:i+parallel] == bytes([new])*parallel
                          for i in range(warm*parallel, len(sequence)*parallel, parallel)]
                    errors = [i for i, good in enumerate(ok) if not good]
                    delay = max(errors)+1 if errors else 0
                    out.append(dict(warm=warm, parallel=parallel, symbol=new, rule=name,
                                    wrong=len(errors)*parallel, stable_after=delay if delay < 24 else None))
    return out


def study(repo, stage):
    assert stage in ("lock", "dev")
    begin = now()
    training, dev, codes, lock = load(repo)
    timing = dict(teaching=spent(begin))
    if stage == "lock":
        return lock, timing
    assert lock == json.loads((HERE/"lock.json").read_text())
    results = {}
    start = now()
    with reader(METHODS) as pipe:
        for key in training:
            results[key] = evaluate(key, training, dev[key], codes, pipe)
            results[key]["switch"] = switch(key, training, dev, codes)
    timing["evaluation"] = spent(start)
    timing["total"] = spent(begin)
    return dict(targets=results, synthetic=synthetic()), timing


if __name__ == "__main__":
    out, runtime = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(out, indent=2, sort_keys=True))
    print(json.dumps(runtime, indent=2, sort_keys=True), file=sys.stderr)
