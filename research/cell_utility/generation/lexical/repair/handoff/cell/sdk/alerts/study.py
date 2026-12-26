"""Compare the complete held archive replay to synthetic local monitor IPC, including every prefix."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from ..telemetry import corpus
from .data import HERE, load, prepare, totals
from .ipc import receiver
from .policy import Monitor, ARMS, match_config

ALTERNATE = ("either", "role", "feedback", "open", "LL", "LAB", "LP")
SAME3 = ("LL", "LA", "LAB", "LBA")
SAME4 = (*SAME3, "P", "LP")


def now():
    return perf_counter_ns(), process_time_ns()


def elapsed(start):
    r, c = now()
    return dict(wall_ns=r-start[0], host_cpu_ns=c-start[1])


def exercise(name, code, stream, teachers, step, pipe=None):
    config = (int(match_config(code)) if name == "role" and match_config(code) is not None
              else code if name in ("P", "LP") else 255)
    model = Monitor(name, step, match_config(config), totals(teachers))
    if pipe is not None:
        pipe.begin(name, config, teachers)
    for task in stream:
        for trial in task:
            model.open()
            if pipe is not None:
                pipe.new_trial()
            for batch in trial:
                methods = tuple(m for m, _ in batch)
                choice = model.propose(methods)
                if pipe is not None:
                    assert pipe.request(methods) == choice
                feedback = tuple(y == 0 for _, y in batch)
                if pipe is not None:
                    pipe.feedback(feedback)
                model.update(feedback)
    assert model.pending is None
    report = dict(counts=model.count)
    if pipe is not None:
        report["wire"] = pipe.end(model.count)
    return report


def panel(owner, stream, training, codes, pipe):
    parts = {k: prepare(owner, training, codes, k) for k in ARMS}
    code = codes[owner]
    main = {k: exercise(k, code, stream, parts[k], 16, pipe) for k in ARMS}
    assert main["fallback"]["counts"] == main["feedback"]["counts"]
    other = {}
    for key, step, rows in (("unlimited", 0, stream), ("tight", 32, stream), ("wide", 8, stream),
                            ("reverse", 16, tuple(reversed(stream)))):
        other[key] = {k: exercise(k, code, rows, parts[k], step)["counts"] for k in ALTERNATE}
    for n, names in ((3, SAME3), (4, SAME4)):
        matched = {}
        for name in names:
            sources = prepare(owner, training, codes, name, n)
            row = exercise(name, code, stream, sources, 16, pipe)
            row.update(rows=sum(totals(sources)[::2]))
            matched[name] = row
        assert len(set(r["rows"] for r in matched.values())) == 1
        other["matched"+str(n)] = matched
    return dict(main=main, controls=other)


def study(repo, phase):
    assert phase in ("train", "test")
    start = now()
    training, codes, lock = load(repo)
    timing = dict(train=elapsed(start))
    if phase == "train":
        return lock, timing
    assert json.loads((HERE/"lock.json").read_text()) == lock
    t = now()
    targets, audit = corpus.load(repo, False)
    known = json.loads((HERE.parent/"telemetry"/"results.json").read_text())["audit"]
    assert audit == known
    timing["projection"] = elapsed(t)
    t = now()
    with receiver() as pipe:
        pipe.setup(corpus.METHODS)
        results = {key: panel(key, rows, training, codes, pipe) for key, rows in targets.items()}
        output = dict(schema=pipe.schema, targets=results)
    timing.update(replay=elapsed(t), total=elapsed(start))
    return output, timing


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, indent=2, sort_keys=True))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
