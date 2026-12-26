"""Fixed selected observations. No calls to the public simulator during warm timing."""
from statistics import median

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check
from ..direct_flight_audit.bitset import SHARED
from .kernel import FREEZE, ROWS, WORD, Native, apply, make_events, packed, reference

REPEATS = 11
METHODS = ("python_objects", "python_bytes", "c_each", "hia_each", "c_batch", "hia_batch")


def frames_for(engine):
    records = [(slots, events) for slots, _, events, _, _ in engine.history]
    frames = [f for slots, events in records for f in (FREEZE.pack(0, *slots), make_events(events))]
    sequence = b"".join(WORD.pack(len(b))+b for b in frames)
    return records, frames, sequence


def warm(engine, calls, reverse):
    before = packed(engine.initial)
    _, choices, _, state, _ = engine.history[-1]
    target = packed(state)+packed(c & SHARED for c in choices)
    t = tick()
    records, frames, sequence = frames_for(engine)
    prepare = elapsed(t)
    samples = {k: [] for k in METHODS}
    loop = tuple(reversed(METHODS)) if reverse else METHODS
    for rep in range(REPEATS):
        for name in loop[rep % len(loop):]+loop[:rep % len(loop)]:
            key, style = name.split("_")
            if key == "python":
                rows = list(engine.initial)
            else:
                native = Native(calls[key], before)
            t = tick()
            if style == "batch":
                native.batch(calls["repeat"], sequence)
            elif style == "each":
                native.replay(frames)
            elif style == "objects":
                for slots, events in records:
                    rows[ROWS:] = [rows[j] for j in slots]
                    apply(rows, events)
            else:
                for frame in frames:
                    check(reference(rows, frame) == 0, "packed Python")
            samples[name].append(elapsed(t))
            check((packed(rows) if key == "python" else native.buf.raw) == target, "warm final state")
    report = dict(frames=len(frames), records=sum(len(v) for _, v in records),
                  max_records=max(len(v) for _, v in records), frame_bytes=sum(map(len, frames)),
                  sequence_bytes=len(sequence), repeats=REPEATS)
    return report, dict(samples=samples, prepare=prepare,
                        median={k: [median(row[i] for row in v) for i in (0, 1)] for k, v in samples.items()})
