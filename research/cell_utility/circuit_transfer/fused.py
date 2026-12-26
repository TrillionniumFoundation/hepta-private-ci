"""Compare a cached request projection with the whole-step HIA replay."""
import ctypes
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import time

import numpy as np
from scipy import sparse

from corpus import WIDTH, canonical, corpus, features
from experiment import HERE, freeze, save
from hia_source import DIM, Q, MAX_FRAME, generate, tag
from native_head import (check, compile_head, frames, integer, quantize, rows, weights)
from student import decode, predict

sys.path.insert(0, str(HERE.parent))
from hia_online.specialize import fixed

RAW = b"BRW8"


def source(lanes):
    check(lanes == 8, "eight only")
    text = generate(lanes).decode().split("fn hr_read(", 1)[0]
    return (text + fixed("hr_read", "readbuf") + "\n" + fixed("write32", "mutbuf")).encode()


def raw_source(lanes):
    """New tag and distinct module. Emit the raw signed product before truncation."""
    text = source(lanes).decode()
    text = text.replace("hepta_bfcl_8_v1", "hepta_bfcl_raw_8_v1")
    old = str(int.from_bytes(tag(8), "little"))
    check(text.count(old) == 1, "tag")
    text = text.replace(old, str(int.from_bytes(RAW, "little")))
    for j in range(8):
        old = f'  val{j}:u64 = call(res{j}) {{"function":"truncate"}}'
        check(text.count(old) == 1, "truncate")
        text = text.replace(old, "").replace(f"(val{j},half)", f"(res{j},half)")
        text = text.replace(f",val{j})", f",res{j})")
    return (text.split("fn truncate(", 1)[0]+"fn hr_read("+text.split("fn hr_read(", 1)[1]).encode()


def checked_timing(stats, key, fn, *args):
    start = time.perf_counter_ns()
    result = fn(*args)
    stats[key] = stats.get(key, 0) + time.perf_counter_ns()-start
    return result


def pipeline(model, feat, q, shards, kernel, method, verify=False):
    n = len(model["vocab"])
    stats = {"pack": 0, "ffi": 0, "copies": 0, "bytes": 0, "calls": 0}
    projection = None

    def use(x, raw):
        batch = frames(x, 8, shards)
        if raw:
            batch = [RAW+buf[4:] for buf in batch]
        return batch

    def heads(x, raw):
        frames_in = checked_timing(stats, "pack", use, x, raw)
        count = x.shape[0]
        stats["bytes"] += sum(len(b)+count*64 for b in frames_in)
        stats["calls"] += len(frames_in)
        blocks = []
        for f in frames_in:
            start = time.perf_counter_ns()
            check(max(len(f), count*64) <= MAX_FRAME, "host frame")
            src = ctypes.create_string_buffer(f)
            dest = ctypes.create_string_buffer(b"\xa5"*(count*64+8))
            scratch = ctypes.create_string_buffer(1)
            stats["copies"] += time.perf_counter_ns()-start
            status = checked_timing(stats, "ffi", kernel.invoke, src, len(f), dest, count*64,
                                    scratch, 0)
            start = time.perf_counter_ns()
            check(status == 0 and dest.raw[count*64:count*64+8] == b"\xa5"*8 and
                  src.raw[:-1] == f, "ABI")
            blocks.append(np.frombuffer(dest.raw, count=count*8, dtype="<i8").reshape(count, 8))
            stats["copies"] += time.perf_counter_ns()-start
        out = np.hstack(blocks)
        if verify:
            check(np.array_equal(out, x@q if raw else integer(x, q)), "projection")
        return out

    if method in ("hybrid", "array_cache"):
        padded = sparse.hstack([feat, sparse.csr_matrix((feat.shape[0], DIM-1-WIDTH))],
                               format="csr")
        x = rows(padded)
        projection = heads(x, True) if method == "hybrid" else x@q

    def scores(z, active):
        if projection is not None:
            tail = z[:, WIDTH:].copy()
            tail.data = quantize(tail.data)
            total = projection[active] + tail@q[WIDTH:-1]
            got = np.sign(total)*(np.abs(total)//Q)
        elif method == "array":
            got = integer(rows(z), q)
        else:
            got = heads(rows(z), False)
        if verify:
            check(np.array_equal(got, integer(rows(z), q)), "per-step Q24")
        check(not got[:, n:].any() and np.max(np.abs(got)) <= 8*Q, "output bounds")
        return got[:, :n]

    seq, steps = decode(feat, model["vocab"], scores)
    return seq, steps, stats


def run(path, checkout, compiler):
    lock, model, _, _ = freeze(path, {})
    check(canonical(lock) == canonical(json.loads((HERE/"freeze.json").read_bytes())), "identity")
    turns = corpus(path, score=True)[2]
    feat = features(turns)
    ref, count = predict(model, feat, "ridge")
    q, shards = weights(model["ridge"], 8)
    info, kernels, result, times = {}, {}, {}, []
    with TemporaryDirectory() as tmp:
        for key, builder in [("original", generate), ("unrolled", source), ("hybrid", raw_source)]:
            folder = Path(tmp)/key
            folder.mkdir()
            kernels[key], info[key] = compile_head(checkout, compiler, folder, 8, generator=builder)
        methods = ["original", "unrolled", "hybrid", "array", "array_cache"]
        for key in methods:
            seq, steps, stats = pipeline(model, feat, q, shards, kernels.get(key), key, True)
            check(seq == ref and steps == count, "end to end mismatch")
            result[key] = {"bytes": stats["bytes"], "calls": stats["calls"], "steps": steps}
        # Version tags prevent a raw projection from being read as truncated scores.
        x = rows(sparse.csr_matrix((1, DIM-1)))
        sample = frames(x, 8, shards)[0]
        for key, raw in [("hybrid", sample), ("unrolled", RAW+sample[4:])]:
            status, out = kernels[key].call(raw, 64)
            check(status == 102 and out == b"\xa5"*64, "cross-profile refusal")
        for j in range(5):
            run_times = {}
            for key in methods[j:]+methods[:j]:
                begin = time.perf_counter_ns()
                seq, steps, stats = pipeline(model, feat, q, shards, kernels.get(key), key)
                stats["wall"] = time.perf_counter_ns()-begin
                check(seq == ref and steps == count, "clocked replay")
                run_times[key] = stats
            times.append(run_times)
    return dict(build=info, methods=result, cross_profile_refusals=2, differences=0), times


if __name__ == "__main__":
    data, hia, compiler, out, timing = map(Path, sys.argv[1:])
    result, costs = run(data, hia, compiler)
    save(out, result)
    save(timing, costs)
