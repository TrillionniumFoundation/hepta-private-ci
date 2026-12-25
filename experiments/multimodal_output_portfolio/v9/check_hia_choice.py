"""Compile the standalone HIA kernel and compare to exact choices and Rust MP1."""

import argparse
from collections import Counter
import ctypes
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

from hia_choice import BOUND, RESERVES, decide, select, source, step
from mp1 import Trace, digest
from hia_law import validate

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def build(backend, directory, report):
    """Build from the same 65 Git blobs as v7 and v8 in a fresh interpreter."""
    pins = HERE.parent / "v7/runtime/hia_blobs.json"
    if not pins.is_file():
        pins = HERE / "hia_blobs.json"
    files = json.loads(pins.read_bytes())
    require(not any(m == "hepta" or m.startswith("hepta.") for m in sys.modules),
            "use a fresh interpreter")
    for file, expected in files.items():
        require(not Path(file).is_absolute() and ".." not in Path(file).parts, "file name")
        raw = (backend / file).read_bytes()
        header = b"blob " + str(len(raw)).encode() + b"\0"
        require(hashlib.sha1(header + raw).hexdigest() == expected, file)
        target = directory / file
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(raw)
    sys.path.insert(0, str(directory))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import execute_program
    from hepta.hia_program_native import build_program_machine

    src = (HERE / "pair_choice.hia").read_bytes()
    require(src == source(), "generated source mismatch")
    program = assemble_program(src)
    path = directory / "pair_choice.so"
    info = build_program_machine(program, path, linker="ld")
    tags = info["claims"]
    require(info["exports"] == ["pair_choice"] and tags["direct_machine_code"]
            and not tags["fallback_used"] and tags["standalone_core_reverified"], "compiler")
    require(digest(path.read_bytes()) == info["artifact_sha256"], "artifact mismatch")
    report["compiler"] = {k: info[k] for k in ("target", "machine_text_bytes", "core_sha256",
                                               "artifact_sha256", "implementation_sha256")}
    report["compiler"].update(blobs=len(files), source_sha256=digest(src))
    fn = ctypes.CDLL(str(path)).pair_choice
    fn.argtypes = [ctypes.c_int64] * 12
    fn.restype = ctypes.c_int64
    report.update(machine=0, vm=0)

    def call(row, vm=False):
        require(len(row) == 12 and all(type(x) is int and -(1 << 63) <= x < 1 << 63
                                       for x in row), "12 i64 values required")
        result = fn(*row)
        report["machine"] += 1
        if vm:
            output = execute_program(program, "pair_choice", row)
            require(output["status"] == "returned" and output["values"] == [result], "VM")
            report["vm"] += 1
        return result

    return call


def stress(call):
    rng = random.Random(31738)
    counts = Counter()
    for j in range(4096):
        d = j % 3
        mask = rng.randrange(16) if d < 2 else 0
        row = [d, RESERVES[d], mask, rng.randint(-BOUND, BOUND)]
        for i in range(4):
            for _ in range(2):
                row.append(rng.randint(-BOUND, BOUND) if mask & (1 << i) else 0)
        if j % 2:
            row[rng.randrange(12)] = rng.choice([-(1 << 63), -BOUND - 1, 0, BOUND + 1,
                                                (1 << 63) - 1, -1, 15])
        result = call(row, j < 96)
        require(result == step(row), ("integer", j))
        counts["invalid" if result < 0 else "valid"] += 1
    return dict(counts)


def exact(stop, pairs):
    # Independent common-denominator dyadic oracle.
    terms = [[stop]] + [[*pair] if pair is not None else [] for pair in pairs]
    parts = [[x.as_integer_ratio() for x in row] for row in terms]
    den = max(d for row in parts for n, d in row)
    return max((i for i, row in enumerate(parts) if row),
               key=lambda i: sum(n * (den // d) for n, d in parts[i]))


def cases(rng, kind, mask):
    if kind == "ordinary":
        draw = lambda: rng.uniform(-4., 4.)
        stop = draw()
        pairs = [(draw(), draw()) for _ in range(4)]
    elif kind == "cancellation":
        stop = 1.
        pairs = [(1., rng.choice([-1., 1.]) * math.ldexp(1., -rng.randint(54, 1074)))
                 for _ in range(4)]
    elif kind == "extreme":
        draw = lambda: rng.choice([1., -1.]) * math.ldexp(1., rng.randint(-1074, 1023))
        stop = draw()
        pairs = [(draw(), draw()) for _ in range(4)]
    else:
        raise ValueError(kind)
    return stop, [p if mask & (1 << i) else None for i, p in enumerate(pairs)]


def compare(call):
    rng = random.Random(89310)
    report = {}
    for kind in ("ordinary", "cancellation", "extreme"):
        counts = Counter(cases=0, fallback=0, naive_disagrees=0)
        for j in range(4096):
            stop, pairs = cases(rng, kind, j % 16)
            expected = exact(stop, pairs)
            selected, fallback = decide(call, j % 2, RESERVES[j % 2], stop, pairs)
            require(selected == expected, ("dyadic", kind, j))
            naive = [stop] + [sum(p) if p else -math.inf for p in pairs]
            counts["cases"] += 1
            counts["fallback"] += fallback
            counts["naive_disagrees"] += naive.index(max(naive)) != expected
        report[kind] = dict(counts)
    return report


def sessions(call):
    rng = random.Random(51290)
    traces = []
    decisions, fallback = 0, 0
    for sid in range(1, 129):
        kind = ("ordinary", "cancellation", "extreme")[sid % 3]
        # Digests here are for deterministic test fixtures, not media.
        hashes = [digest(f"latent {sid} {m}".encode()) for m in range(4)]
        t = Trace(sid, sid % 8, digest(kind.encode()), hashes)
        for depth in range(3):
            stop, pairs = cases(rng, kind, rng.randrange(16) if depth < 2 else 0)
            action, used = select(call, t, stop, pairs)
            require(action == exact(stop, pairs), ("transport", sid, depth))
            fallback += used
            decisions += 1
            if not action:
                t.emitted([digest(f"output {v}".encode()) for v in hashes])
                break
            hashes[action-1] = digest(f"refine {hashes[action-1]}".encode())
            t.refined(hashes)
        traces.append(t)
    content = "".join(t.tsv() for t in traces)
    result = dict(sessions=len(traces), decisions=decisions, fallback=fallback,
                  tsv_sha256=digest(content.encode()), rows=len(content.splitlines()))
    return traces, content, result


def verify(traces, stdout):
    rows = stdout.splitlines()
    offset = 0
    for t in traces:
        n = len(t.tsv().splitlines())
        t.verify("\n".join(rows[offset:offset+n]))
        offset += n
    require(offset == len(rows), "extra owner response")


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", type=Path)
    parser.add_argument("--save-tsv", type=Path)
    parser.add_argument("--rust", type=Path)
    parser.add_argument("--responses", type=Path)
    args = parser.parse_args()
    report = {}
    with TemporaryDirectory() as temp:
        call = build(args.backend, Path(temp), report)
        report["integers"] = stress(call)
        report["decisions"] = compare(call)
        report["law"] = validate(call)
        report["varied_law"] = validate(call, vary=True)
        traces, tsv, report["mp1"] = sessions(call)
        if args.save_tsv:
            args.save_tsv.write_bytes(tsv.encode())
        if args.rust:
            reply = subprocess.run([args.rust.resolve()], input=tsv, capture_output=True,
                                   timeout=30, text=True, check=True).stdout
            verify(traces, reply)
            report["mp1"]["rust_sha256"] = digest(args.rust.read_bytes())
            report["mp1"]["reply_sha256"] = digest(reply.encode())
        if args.responses:
            reply = args.responses.read_bytes().decode("ascii")
            verify(traces, reply)
            report["mp1"]["reply_sha256"] = digest(reply.encode())
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
