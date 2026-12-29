"""Independent finite checks of constant-drive subdivision invariance.

All frames still advance their own sequence, identity, and predecessor.
The reference to oracle.py is pinned before use. No network or model calls.
"""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import groupby, product
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory
from typing import NamedTuple
import json
import runpy
import subprocess
import sys


def require(ok, message):
    if not ok:
        raise ValueError(message)


ROOT = Path(__file__).resolve().parent
ORACLE = ROOT / "oracle.py"
if not ORACLE.is_file():
    ORACLE = ROOT.parent / "work380" / "oracle.py"
ORACLE_ID = "2d21b50bb50ea760045a464dd732fe6460603322cf56bffbd746354c5a2e7133"
require(sha256(ORACLE.read_bytes()).hexdigest() == ORACLE_ID, "P380 oracle")
p380 = runpy.run_path(str(ORACLE))
coefficient = lru_cache(maxsize=8192)(p380["coef"])
advance = p380["advance"]
even = p380["even"]
S, UNIT, Q = 1 << 102, 1 << 48, 1 << 24
H = 8 * Q
MAX_TIME = (1 << 64) - 1
LIMIT = 8192
MAGIC = b"HTE5\x01"
DOMAIN = b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"
HEADER = Struct(">5s" + "32s"*8 + "QQQ")
ROW = Struct(">10sQii")
PAIR = Struct(">ii")
ZERO = bytes(32)


def h(b):
    return sha256(b).digest()


MODEL, NORMALIZATION, WEIGHTS, SCOPE, OBJECTIVE, BODY, NDU = map(
    h, (b"head", b"normalizer", b"weights", b"scope", b"objective", b"body", b"ndu"))


class Row(NamedTuple):
    anchor: int
    start: int
    drive: int
    prediction: int


class Checkpoint(NamedTuple):
    sequence: int
    time: int
    rows: tuple
    digest: bytes
    wire: bytes


def size(width):
    return HEADER.size + ROW.size * width + 32


def evaluate(rate, row, end):
    dt = end - row.start
    if dt == 0:
        return row.anchor
    return advance(row.anchor, row.drive, coefficient(rate, dt))


class Kernel:
    def __init__(self, rates):
        self.rates = tuple(rates)
        self.width = len(self.rates)
        require(1 <= self.width <= 256 and size(self.width) <= LIMIT, "checkpoint capacity")
        require(all(type(r) is int and 0 <= r < 1 << 128 for r in self.rates), "rate domain")
        self.identity = h(DOMAIN + MODEL + NORMALIZATION + WEIGHTS
                          + (1).to_bytes(8, "big") + self.width.to_bytes(8, "big")
                          + b"".join(r.to_bytes(16, "big") for r in self.rates))

    def numeric(self, state):
        values = tuple(evaluate(r, row, state.time) for r, row in zip(self.rates, state.rows))
        projected = tuple(even(x, UNIT) for x in values)
        activity = sum(y > 0 for y in projected)*1_000_000 // self.width
        error = sum(abs(v-row.prediction) for v, row in zip(projected, state.rows)) // self.width
        return values, projected, activity, error

    def restore(self, wire, expected):
        require(len(wire) == size(self.width), "wire size")
        require(h(wire[:-32]) == wire[-32:] == expected, "external checkpoint identity")
        (magic, cfg, weights, parent, scope, objective, body, ndu, event,
         sequence, time, width) = HEADER.unpack_from(wire)
        require((magic, cfg, weights, scope, objective, body) ==
                (MAGIC, self.identity, WEIGHTS, SCOPE, OBJECTIVE, BODY), "configuration")
        require(width == self.width and 1 <= sequence <= time and ndu != ZERO and event != ZERO,
                "time and frame")
        require((sequence == 1) == (parent == ZERO), "initial state")
        rows = []
        for buf, start, drive, prediction in ROW.iter_unpack(wire[HEADER.size:-32]):
            anchor = int.from_bytes(buf, "big", signed=True)
            require(abs(drive) <= H and abs(prediction) <= H and abs(anchor) <= H*UNIT, "domain")
            require(1 <= start <= time, "anchor time")
            if sequence == 1:
                require(start == time and anchor == drive*UNIT, "genesis")
            else:
                require(start < time, "positive run length")
            rows.append(Row(anchor, start, drive, prediction))
        return Checkpoint(sequence, time, tuple(rows), expected, wire)

    def step(self, old, t, drive, prediction=None):
        require(1 <= t <= MAX_TIME and (old is None or old.time < t), "monotonic time")
        if prediction is None:
            prediction = (0,) * self.width
        require(len(drive) == len(prediction) == self.width, "frame width")
        require(all(abs(d) <= H and abs(p) <= H for d, p in zip(drive, prediction)), "frame")
        if old is not None:
            require(old.wire[5:37] == self.identity and len(old.rows) == self.width, "prior configuration")
        seq = 1 if old is None else old.sequence + 1
        parent = ZERO if old is None else old.digest
        event = h(t.to_bytes(8, "big") + b"".join(PAIR.pack(d, p) for d, p in zip(drive, prediction)))
        buf = bytearray(HEADER.pack(MAGIC, self.identity, WEIGHTS, parent, SCOPE, OBJECTIVE,
                                    BODY, NDU, event, seq, t, self.width))
        for i, (r, d, p) in enumerate(zip(self.rates, drive, prediction)):
            if old is None:
                x, begin = d*UNIT, t
            else:
                row = old.rows[i]
                if row.drive == d:
                    x, begin = row.anchor, row.start
                else:
                    x, begin = evaluate(r, row, old.time), old.time
            buf.extend(ROW.pack(x.to_bytes(10, "big", signed=True), begin, d, p))
        digest = h(buf)
        return self.restore(bytes(buf) + digest, digest)


def by_groups(rate, initial, actions):
    # Independent maximal-run oracle over the underlying fine timeline.
    # Evaluate each maximal run once using a nearest-even rational quotient.
    value = initial * UNIT
    for drive, same in groupby(actions, key=lambda a: a[0]):
        duration = sum(dt for _, dt in same)
        a = coefficient(rate, duration)
        target = drive * UNIT
        value = round(Fraction(target*(S-a) + value*a, S))
    return value


def partitions():
    # Two independently changing coordinates. Elapsed times are not uniform.
    durations = (1, 1, 2, 3, 5, 8)
    times = [1]
    for dt in durations:
        times.append(times[-1] + dt)
    kernel = Kernel([220152716199, S // 7])
    options = tuple(product((-Q, Q), (-H, H)))
    start = kernel.step(None, times[0], (0, 0))
    count = Counter()
    histogram = Counter()
    transcript = sha256()
    for fine in product(options, repeat=len(durations)):
        count["fine_histories"] += 1
        expected = {}
        for stop in range(1, 7):
            actions = [list(zip((pair[i] for pair in fine[:stop]), durations[:stop])) for i in (0, 1)]
            inner = tuple(by_groups(r, 0, entries) for r, entries in zip(kernel.rates, actions))
            shown = tuple(round(Fraction(x, UNIT)) for x in inner)
            expected[stop] = (inner, shown)
        # A cut is mandatory whenever either coordinate changes.
        mandatory = sum(1 << i for i in range(5) if fine[i] != fine[i+1])
        ids = set()
        ends = set()
        sequences = set()
        for mask in range(32):
            if mask & mandatory != mandatory:
                continue
            count["partitions"] += 1
            state = start
            for stop in range(1, 7):
                if stop < 6 and not mask & (1 << (stop-1)):
                    continue
                frame = fine[stop-1]
                # The same physical endpoint uses the same prediction under any cut set.
                prediction = (stop, -stop)
                state = kernel.step(state, times[stop], frame, prediction)
                actual = kernel.numeric(state)
                inner, shown = expected[stop]
                require(actual[:2] == (inner, shown), "coordinate maximal-run value")
                require(actual[2] == sum(u > 0 for u in shown)*500000, "activity")
                require(actual[3] == sum(abs(u-p) for u, p in zip(shown, prediction))//2,
                        "prediction at the same observation")
                rebuilt = kernel.restore(state.wire, state.digest)
                require(rebuilt == state, "cold state")
                state = rebuilt
                count["checked_post_initial_endpoints"] += 1
            require(state.sequence == 2 + mask.bit_count(), "every executed event counted")
            histogram[state.sequence] += 1
            sequences.add(state.sequence)
            ids.add(state.digest)
            ends.add(state.rows)
            transcript.update(state.digest)
        options_for_history = 1 << (5 - mandatory.bit_count())
        require(len(ends) == 1 and len(ids) == options_for_history,
                "same numerical rows, separate histories")
        count["distinct_terminal_records_within_histories"] += len(ids)
        count["multiple_partitions"] += int(len(ids) > 1)
        count["equal_sequence_different_history"] += int(len(ids) > len(sequences))
    n = len(options)
    require(count["fine_histories"] == n**6 and count["partitions"] == n*(n+1)**5,
            "count by next frame choice")
    require(count["checked_post_initial_endpoints"] == n*(n+1)**5 + 5*n*n*(n+1)**4,
            "one endpoint per partition plus all retained cuts")
    return dict(count, terminal_sequence_histogram=dict(histogram),
                final_record_stream_sha256=transcript.hexdigest())


RATES = (0, 1, 220152716199, S // 7, S, 64*S+1)
TIMES = (1, 2, 3, 1001)
DRIVES = ((-H, 0, 0, 0, Q, H), (H, Q, Q, -Q, -Q, -H),
          (-H, -Q, Q, Q, -Q, H), (H, -Q, Q, -Q, Q, H))


def resume(source, digest):
    # A fresh interpreter receives the independently retained identity.
    k = Kernel(RATES)
    old = k.restore(Path(source).read_bytes(), bytes.fromhex(digest))
    require(old.sequence == 3 and old.time == TIMES[2], "reopen point")
    return k.step(old, TIMES[3], DRIVES[3]).wire


def changes():
    k = Kernel(RATES)
    state = None
    hidden = []
    for j, (time, drives) in enumerate(zip(TIMES, DRIVES)):
        state = k.step(state, time, drives)
        x = k.numeric(state)[0]
        for i, rate in enumerate(RATES):
            actions = [(DRIVES[u][i], TIMES[u]-TIMES[u-1]) for u in range(1, j+1)]
            require(x[i] == by_groups(rate, DRIVES[0][i], actions), "mixed run")
        hidden.append(x)
        if j == 2:
            prior = state
    require(tuple(row.start for row in state.rows) == (3, 2, 1, 3, 3, 2), "coordinate times")
    require(hidden[1][2] == 205 and hidden[2][2] == 410 and hidden[3][2] == 205033,
            "slow coordinate across fast switches")
    require(all(frame[0] == -H*UNIT for frame in hidden), "zero rate")
    with TemporaryDirectory() as folder:
        source = Path(folder) / "checkpoint.bin"
        with source.open("xb") as f:
            f.write(prior.wire)
        child = subprocess.run([sys.executable, "-ISBO", str(Path(__file__).resolve()),
                                "--resume", str(source), prior.digest.hex()],
                               capture_output=True, check=True, timeout=20)
        require(child.stdout == state.wire and not child.stderr, "cold child continuation")
    full = Kernel(RATES + ((1 << 128)-1,)*250)
    all_drives = [drives + ((H if i % 2 else -H),)*250 for i, drives in enumerate(DRIVES)]
    all_drives.append((Q,)*256)
    full_times = TIMES + (MAX_TIME,)
    live = None
    for j, (t, d) in enumerate(zip(full_times, all_drives)):
        live = full.step(live, t, d)
        live = full.restore(live.wire, live.digest)
        numeric = full.numeric(live)[0]
        if j < 4:
            require(numeric[:6] == hidden[j], "common head")
        if j == 3:
            require(live.rows[:6] == state.rows, "common anchor times")
        require(numeric[6:] == (d[6]*UNIT,)*250, "rapid coordinates")
        for i, rate in enumerate(RATES):
            actions = [(all_drives[u][i], full_times[u]-full_times[u-1]) for u in range(1, j+1)]
            require(numeric[i] == by_groups(rate, DRIVES[0][i], actions), "wide independent groups")
    return dict(rates=RATES, times=TIMES, drives=DRIVES, hidden=hidden,
                final_anchor_times=[r.start for r in state.rows],
                child_reopened_sequence=prior.sequence, byte_identical_continuation=True,
                final_record_size_B=len(state.wire), final_record_digest=state.digest.hex(),
                full_width_extension=dict(width=256, end_time=live.time,
                                          frames=live.sequence, final_six=numeric[:6],
                                          tail_value=numeric[6], checked_values=5*256))


def examples():
    # A positive, fixed Q102 rate puts an ordinary two-tick response at
    # the edge of a Q24 half-bin under intermediate rounding.
    edge = 75557864851814521066847
    k = Kernel((1, 220152716199, edge))
    drive = (Q,)*3
    start = k.step(None, 1, (0,)*3)
    first = k.step(start, 2, drive)
    split = k.step(first, 3, drive)
    once = k.step(start, 3, drive)
    x = k.numeric(first)[0]
    require(x[:2] == (0, 205), "different slow modes")
    require(k.numeric(split) == k.numeric(once), "two samples")
    folded = advance(x[2], Q, coefficient(edge, 1))
    direct = k.numeric(once)[0][2]
    require((folded, direct) == (UNIT//2, UNIT//2+1) and
            (even(folded, UNIT), even(direct, UNIT)) == (0, 1), "projection witness")
    hold = 1 << 29
    for elapsed in (1, hold, hold+1):
        require(coefficient(1, elapsed) == S-elapsed, "tiny retention")
    left = k.step(split, 1+hold, drive)
    right = k.step(left, 2+hold, drive)
    require((k.numeric(left)[0][0], k.numeric(right)[0][0]) == (0, 1), "cumulative tiny rate")
    require(k.numeric(right) == k.numeric(k.step(start, 2+hold, drive)), "tiny rate split")
    naive = 0
    cur = start
    for t in range(2, 1002):
        naive = advance(naive, Q, coefficient(k.rates[1], 1))
        cur = k.step(cur, t, drive)
    actual = k.numeric(cur)
    require(actual == k.numeric(k.step(start, 1001, drive)), "1000 steps")
    require((naive, actual[0][1]) == (205000, 205033), "slow mode integers")
    return dict(drive=Q, initial=0,
                unit_rate=dict(first_hidden=0, elapsed_us=[hold, hold+1], hidden=[0, 1]),
                slow=dict(rate=k.rates[1], first_hidden=x[1], steps_us=1000,
                          folded_hidden=naive, anchored_hidden=actual[0][1],
                          shown=actual[1][1]),
                projection_example=dict(rate=edge, elapsed_us=2,
                    folded_hidden=folded, direct_and_anchored_hidden=direct,
                    folded_q24=even(folded, UNIT), direct_and_anchored_q24=even(direct, UNIT)))


def grid():
    _, _, rates = p380["source_data"]()
    kernel = Kernel(rates)
    width = len(rates)
    initial = kernel.step(None, 1, (0,)*width)
    drives = (Q,)*width
    table = []
    transcript = sha256()
    for elapsed in p380["GRID"]:
        n = min(elapsed, 1000)
        dt = elapsed // n
        require(dt*n == elapsed, "elapsed")
        direct = kernel.step(initial, 1+elapsed, drives)
        previous = initial
        for i in range(1, n+1):
            previous = kernel.step(previous, 1+i*dt, drives)
            # Check the continuing run metadata, not just the last output.
            require(previous.rows == direct.rows, "grid run metadata")
        final = kernel.numeric(previous)
        require(final == kernel.numeric(direct), "151 endpoint")
        require((direct.digest == previous.digest) == (n == 1), "event accounting")
        count = Counter()
        for r, y, q in zip(rates, final[0], final[1]):
            require(y == by_groups(r, 0, [(Q, elapsed)]), "independent endpoint")
            b = coefficient(r, dt)
            z = 0
            for _ in range(n):
                z = advance(z, Q, b)
            count["changed_hidden"] += int(y != z)
            count["changed_shown"] += int(q != even(z, UNIT))
            count["max_hidden_gap"] = max(count["max_hidden_gap"], abs(y-z))
            transcript.update(y.to_bytes(10, "big", signed=True))
        table.append(dict(elapsed_us=elapsed, frames_after_start=n, folded_vs_single=dict(count)))
    old = [row["folded_vs_single"] for row in table]
    total = (sum(c["changed_hidden"] for c in old), sum(c["changed_shown"] for c in old),
             max(c["max_hidden_gap"] for c in old))
    require(total == (893, 0, 497), "prior repeated-step baseline")
    return dict(source_sha256=p380["SOURCE"], width=width, grid=table,
                repeated_coordinate_intervals=width*sum(r["frames_after_start"] for r in table),
                endpoint_coordinates=width*len(table), anchored_hidden_differences=0,
                anchored_shown_differences=0, folded_hidden_differences=total[0],
                folded_shown_differences=total[1], folded_peak_gap=total[2],
                endpoint_hidden_i80be_sha256=transcript.hexdigest())


def budget():
    require((HEADER.size, ROW.size, size(0)) == (285, 26, 317), "layout")
    fixed = size(0)
    info = []
    for w in (151, 256):
        row = dict(width=w, HTE4_bytes=fixed+40*w, HTE5_bytes=size(w),
                   HTE5_remaining=LIMIT-size(w), rate_table_external_bytes=16*w,
                   checkpoint_and_raw_rates_bytes=size(w)+16*w)
        info.append(row)
        k = Kernel(((0, 1, S, (1 << 128)-1)*64)[:w])
        first = tuple(H if i % 3 else -H for i in range(w))
        next_drives = tuple(-x for x in first)
        state = k.step(None, 1, first)
        mid = k.step(state, 3, next_drives)
        end = k.step(k.restore(mid.wire, mid.digest), MAX_TIME, next_drives)
        direct = k.step(state, MAX_TIME, next_drives)
        require(end.rows == direct.rows and k.numeric(end) == k.numeric(direct)
                and end.digest != direct.digest and len(end.wire) == size(w), "wide state")
        row["checked_end_us"] = MAX_TIME
        row["observed_wire_bytes"] = len(end.wire)
    return dict(limit=LIMIT, fixed_bytes=fixed, row_bytes=ROW.size,
                byte_only_cap=(LIMIT-fixed)//ROW.size, implementation_cap=256,
                HTE4_byte_only_cap=(LIMIT-fixed)//40,
                including_raw_rate_table_cap=(LIMIT-fixed)//(ROW.size+16), widths=info)


def main():
    eps, report = p380["global_bound"](102)
    require(Fraction(1, 2)+(1 << 76)*eps < Fraction(500013, 1000000), "per run error")
    return dict(oracle_sha256=ORACLE_ID, subdivision=partitions(), changes=changes(),
                examples=examples(), grid=grid(), budget=budget(),
                encoded_rate_single_run_bound=report)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--resume"] and len(sys.argv) == 4:
        sys.stdout.buffer.write(resume(*sys.argv[2:]))
    else:
        require(len(sys.argv) == 1, "no arguments")
        print(json.dumps(main(), sort_keys=True, indent=2))
