"""Offline bit-packed HIA decisions, native driver comparisons and real C delivery."""
from ctypes import CDLL, c_uint64, c_void_p
import json
from pathlib import Path
import platform
import random
import subprocess
import sys
import time

import numpy as np

from circuit import HERE, digest, encode
from evaluate import MAX, require
from paid import gate, predict, provide, write
from replay import build, COMPILER, read, same

NAMES = ("c_scalar", "hia_scalar", "c_pack", "hia_pack", "c_cached", "hia_cached")
PIN = "59fd0d723b9812d47c1e70752078eb0540b38a3b70d93210bcccba77d9212216"


def pack(groups):
    require(1 <= len(groups) <= 12 and all(4 <= g <= 31 for g in groups), "group")
    return (len(groups)<<60)+sum(g << (5*i) for i, g in enumerate(groups))


def edges(batch, scalar):
    passes = 0
    rng = random.Random(121731)
    for n in range(1, 13):
        for mask in range(1<<n):
            groups = list(range(4, 4+n))
            for width in (1, 64):
                for limit in (0, width-1, width*(n//2), width*n-1, 131072):
                    left = limit
                    value = 0
                    for j, g in enumerate(groups):
                        amount = scalar(mask<<4, g, width, left)
                        ask = width if mask>>j & 1 else 0
                        require(amount == (ask if ask <= left else MAX), "scalar")
                        if amount == MAX:
                            value = MAX
                            break
                        if amount:
                            value |= 1<<j
                            left -= amount
                    require(batch(mask<<4, pack(groups), width, limit) == value, "all masks")
                    passes += 1
    for _ in range(20000):
        n = rng.randrange(1, 13)
        mask, width = rng.getrandbits(32), rng.randint(1, 64)
        left = limit = rng.randrange(0, width*(n+1))
        groups = [rng.randint(4, 31) for _ in range(n)]
        value = 0
        for j, g in enumerate(groups):
            if mask>>g & 1:
                if width > left:
                    value = MAX
                    break
                left -= width
                value |= 1<<j
        require(batch(mask, pack(groups), width, limit) == value, "aliased groups")
        passes += 1
    f = pack([4])
    faults = [(0, 0, 1, 1), (0, 13<<60, 1, 1), (0, MAX, 1, 1),
              (1<<32, f, 1, 1), (0, f, 0, 1), (0, f, 65, 1), (0, f, 1, 131073),
              (0, f+32, 1, 1), (0, f+(1<<59), 1, 1)]
    for n in range(1, 13):
        for pos in range(n):
            for g in range(4):
                bad = pack([31]*n)-((31-g)<<(pos*5))
                faults.append((1<<31, bad, 1, 0))
    for case in faults:
        require(batch(*case) == MAX, "rejection even when exhausted")
    return [passes, len(faults)]


def project(replay):
    source = replay/"native-input"/"queries"
    result = replay/"population"/"results.json"
    same(digest(source), read("bridge_lock.json")["queries"], "query")
    same(digest(result), read("combined.json")["cli"]["results_sha256"], "readback")
    requests = json.loads(source.read_bytes())
    rows = json.loads(result.read_bytes())
    headers, keys, frames = [], [], []
    for i, (request, record) in enumerate(zip(requests, rows, strict=True)):
        groups, width = request[-1], request[3]
        pairs = dict(record["groups"])
        require(i == record["task"] and set(groups) <= set(pairs), "projection")
        masks = sum(v<<g for g, v in pairs.items())
        headers.append([masks, width, width*len(groups), len(groups), len(keys), len(frames)])
        keys.extend(groups)
        frames.extend(pack(groups[k:k+12]) for k in range(0, len(groups), 12))
    return requests, (np.array(headers, np.uint64), np.array(keys, np.uint8), np.array(frames, np.uint64))


def run(compiler, replay, work, specialized=False):
    compiler, replay, work = compiler.resolve(), replay.resolve(), work.resolve()
    same(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=compiler,
                                 text=True).strip(), COMPILER, "compiler")
    work.mkdir(mode=0o700)
    if specialized:
        from batch_specialize import render
        same(render(), (HERE/"read_special.hepta").read_text(), "specialization")
        batch = build(compiler, work, "read_special.hepta", "read_batch",
                      "2413b6a88b7de0083ff12797d750b5258569adc9d100e0c8745aa140ee4567f1")
    else:
        batch = build(compiler, work, "read_batch.hepta", "read_batch", PIN)
    scalar = replay/"read.so"
    same(digest(scalar), read("circuit.json")["libraries"]["read"], "scalar")
    bf = CDLL(str(batch)).read_batch
    bf.restype = c_uint64
    bf.argtypes = [c_uint64]*4
    checks = edges(bf, gate(scalar))
    flags = ["-O3", "-std=c11", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC", "-Wl,-z,now"]
    driver = work/"driver.so"
    subprocess.run(["cc", *flags, HERE/"gate_host.c", scalar, batch, "-o", driver], check=True)
    native = CDLL(str(driver)).measure
    native.restype = c_uint64
    native.argtypes = [c_uint64, c_void_p, c_uint64, c_void_p, c_void_p, c_void_p]
    requests, (jobs, keys, frames) = project(replay)
    out = np.empty_like(keys)
    arguments = (jobs.ctypes.data, len(jobs), keys.ctypes.data, frames.ctypes.data, out.ctypes.data)
    expected = None
    for mode in range(len(NAMES)):
        out.fill(255)
        require(native(mode, *arguments) == 32391 and np.all(out <= 1), "charge")
        if expected is None:
            expected = out.copy()
        same(out.tobytes(), expected.tobytes(), "row decisions")
    # Randomized order inside each round. Host packing and output fill are timed.
    samples = {k: [] for k in NAMES}
    rng = random.Random(40751)
    for round_id in range(121):
        for mode in rng.sample(range(len(NAMES)), len(NAMES)):
            start = time.perf_counter_ns()
            charged = native(mode, *arguments)
            elapsed = time.perf_counter_ns()-start
            require(charged == 32391 and np.array_equal(out, expected), "stable result")
            if round_id >= 20:
                samples[NAMES[mode]].append(elapsed)
    latency = {k: [sorted(v)[i] for i in (50, 95)] for k, v in samples.items()}
    orders = []
    require(native(3, *arguments) == 32391, "final batch")
    for req, job in zip(requests, jobs.tolist(), strict=True):
        begin, n = job[4], job[3]
        hits = np.flatnonzero(out[begin:begin+n]).tolist()
        orders.append(req[:-1]+[hits])
    order, delivery, result = work/"order", work/"delivery", work/"prediction"
    write(order, encode(orders))
    provide(replay/"live"/"features.bin", order, delivery)
    predict(replay/"live"/"visible.npz", order, delivery, result)
    matched = dict(order=digest(order), delivered=digest(delivery), prediction=digest(result))
    same(matched, read("circuit.json")["matched"], "end-to-end replay")
    record = dict(checks=checks, tasks=len(jobs), scalar_calls=len(keys), block_calls=len(frames),
                  purchased=int(out.sum()), charged=delivery.stat().st_size, matched=matched, batch=digest(batch),
                  driver=digest(HERE/"gate_host.c"), machine=platform.machine(), flags=flags,
                  cc=subprocess.check_output(["cc","--version"], text=True).splitlines()[0],
                  ns_median_p95=latency, rounds=101, times_ns=samples)
    write(work/"batch.json", (json.dumps(record, sort_keys=True, indent=2)+"\n").encode())
    print(json.dumps({k: v for k, v in record.items() if k != "times_ns"}, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5) or (len(sys.argv) == 5 and sys.argv[-1] != "--specialized"):
        raise SystemExit("compiler replay work [--specialized]")
    run(*map(Path, sys.argv[1:4]), specialized=len(sys.argv) == 5)
