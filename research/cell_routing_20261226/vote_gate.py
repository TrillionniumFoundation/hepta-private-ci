"""Actual short-circuit committee inference in HIA and C++ over identical bounded packets."""
from collections import defaultdict
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from count_gate import kernel
from head_profile import B
from match_eval import load, vote
from native_residual import PINS
from prefix import HERE, require
from retail_pointer import reference, split
from scale import evaluations


def pack(w, x, early):
    count, width, dim = x.shape
    require(dim == 64 and x.dtype == np.uint8 and x.max() <= 1, "features")
    require(w.shape[1] == 65 and np.abs(w).max() <= B, "weights")
    return bytes([len(w), width, count, early]) + (w+B).astype("<u4").tobytes() + x.tobytes()


def reference_rows(w, x, early):
    output = []
    for case in x:
        z = w[:, :-1] @ case.T+w[:, -1:]
        votes = z.argmax(axis=1)
        choice, stop = vote(votes, len(case))
        output.extend([choice, stop if early else len(votes)])
    return bytes(output)


def args(data, capacity, expected):
    guard = b"voting-guard"
    original = [data, bytes([211])*capacity, b"unused"]
    memory = [ct.create_string_buffer(guard+r+guard) for r in original]
    params = [p for b,r in zip(memory,original,strict=True) for p in
              (ct.addressof(b)+len(guard), len(r))]
    def verify():
        for i, block in enumerate(memory):
            state = original[i]
            if i == 1:
                state = expected+state[len(expected):]
            require(block.raw == guard+state+guard+b"\0", "output or boundary")
    return params, verify


def check(fn, data, expected, room=None):
    call, verify = args(data, len(expected)+7 if room is None else room, expected)
    require(fn(*call) == int(not expected), "return status")
    verify()


def controls(native):
    rng = np.random.default_rng(528992)
    valid = 0
    for width in range(2, 6):
        for m in (1, 2, 9, 18, 81):
            w = rng.integers(-B, B+1, (m, 65), dtype=np.int64)
            x = rng.integers(2, size=(5, width, 64), dtype=np.uint8)
            x[1] = 0
            x[2, 1:] = x[2, :1]
            w[0] = -B
            w[-1] = B
            for e in range(2):
                expected = reference_rows(w, x, e)
                for fn in native:
                    check(fn, pack(w, x, e), expected)
                valid += 1
    x = np.zeros((255,5,64), dtype=np.uint8)
    w = np.zeros((81,65), dtype=np.int64)
    raw = pack(w, x, 1)
    for fn in native:
        check(fn, raw, bytes([0,41])*255)
    bad = [b"", raw[:3], raw[:-1], raw+b"\0", raw[:-1]+b"\x02",
           raw[:4]+b"\xff"*4+raw[8:]]
    for i,j in [(0,0), (0,82), (1,1), (1,6), (2,0), (3,2)]:
        bad.append(raw[:i]+bytes([j])+raw[i+1:])
    for fn in native:
        for b in bad:
            check(fn, b, b"", 512)
        check(fn, raw, b"", 509)
    return dict(accepted=valid+1, refused=len(bad)+1)


def group(tau, retail, folder):
    orders, _, owners, goals = reference(retail)
    test = evaluations(tau, orders, owners, goals)
    packets = defaultdict(list)
    for fold, m in enumerate(load(folder)):
        _, held = split(owners, fold)
        rows = defaultdict(list)
        for u in held:
            for _, seen in test[u]:
                for c in seen:
                    rows[len(c.products)].append(c.x[:, :-1])
        for name, w in (("external", m["pairs"][m["external"]]),
                        ("singles", m["singles"]), ("dense", m["pairs"])):
            for width in sorted(rows):
                x = np.stack(rows[width])
                packets[name].append((w, x))
    return packets


def measure(native, frames, name, expected_calls):
    calls = {}
    stats = {}
    for early in (0,1):
        batch = []
        used = 0
        total = 0
        digest = sha256()
        for w, x in frames:
            data = pack(w,x,early)
            expected = reference_rows(w,x,early)
            digest.update(expected[::2])
            used += sum(expected[1::2])
            total += len(x)
            for fn in native:
                check(fn, data, expected)
            batch.append(args(data, len(expected), expected))
        require(total == 482 and used == (expected_calls if early else total*len(frames[0][0])),
                "panel coverage")
        calls[early] = batch
        stats[early] = dict(readouts=used, choices=digest.hexdigest(), batches=len(frames))
    require(stats[0]["choices"] == stats[1]["choices"], "early differs")
    timings = defaultdict(list)
    variants = [(idx, e) for idx in (0,1) for e in (0,1)]
    for repeat in range(-2, 12):
        for offset in range(4):
            idx, e = variants[(repeat+offset)%4]
            fn = native[idx]
            status = 0
            start = perf_counter_ns()
            for params, verify in calls[e]:
                status |= fn(*params)
            elapsed = perf_counter_ns()-start
            require(status == 0, "timing status")
            for _, verify in calls[e]:
                verify()
            if repeat >= 0:
                timings[idx, e].append(elapsed)
    for idx, label in enumerate(("hia", "cpp")):
        for e in (0,1):
            seq = timings[idx, e]
            stats[e][label] = dict(median_ns=median(seq), samples=seq)
    return stats


def main(tau, retail, models, chain, upstream, boot, checkout):
    probe = checkout/"hia_residual_probe.py"
    require(sha256(probe.read_bytes()).hexdigest() == PINS[probe.name], "probe")
    sys.path.insert(0, str(checkout))
    import hia_residual_probe as compiler
    _, exe, _ = compiler.pinned_source(chain,upstream,boot/"native-compiler")
    src = (HERE/"vote.hepta").read_bytes()
    report = dict(code={f: sha256((HERE/f).read_bytes()).hexdigest() for f in
                        ("vote.hepta", "vote_reference.cc", "vote_gate.py", "match_results.json")})
    expected = json.loads((HERE/"match_results.json").read_text())["evaluated_if_short"]
    with TemporaryDirectory() as t:
        lib, report["build"] = compiler.build_kernel(src,exe,Path(t))
        ref = Path(t)/"voting.so"
        subprocess.run(["g++", "-O3", "-std=c++17", "-shared", "-fPIC", "-Wall", "-Wextra",
                        "-Werror", str(HERE/"vote_reference.cc"), "-o", str(ref)], check=True)
        report["cpp"] = sha256(ref.read_bytes()).hexdigest()
        native = [kernel(lib,"f0"), kernel(ref,"vote_reference")]
        report["controls"] = controls(native)
        for name, frames in group(tau, retail, models).items():
            report[name] = measure(native, frames, name, expected[name])
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
