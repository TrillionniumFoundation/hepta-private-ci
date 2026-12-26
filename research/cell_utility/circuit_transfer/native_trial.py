"""Replay real, frozen model scores on the native two- and eight-column kernels."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import time

import numpy as np
from scipy import sparse

from corpus import canonical, corpus, digest, features
from experiment import HERE, freeze, save
from hia_source import DIM, MAX_FRAME, Q
from native_head import check, compile_head, execute, frames, integer, rows, weights
from student import decode, macro, predict


def synthetic(kernel, lanes):
    rng = np.random.default_rng(61226)
    x = rng.integers(-Q, Q+1, size=(18, DIM), dtype=np.int64)
    w = rng.integers(-8*Q, 8*Q+1, size=(DIM, lanes), dtype=np.int64)
    x[0, :] = Q
    x[1, :] = -Q
    x[:, -1] = Q
    w[:, 0] = 8*Q
    w[:, 1] = -8*Q
    raw = (w+8*Q).astype("<u4").tobytes()
    frame, = frames(sparse.csr_matrix(x), lanes, [raw])
    cap = 8*len(x)*lanes
    status, payload = kernel.call(frame, cap+5)
    check(status == 0 and payload[cap:] == b"\xa5"*5, "valid output guard")
    observed = np.frombuffer(payload[:cap], dtype="<i8").reshape(len(x), lanes)
    expected = [[int(Fraction(sum(int(a)*int(b) for a, b in zip(row, col, strict=True)), Q))
                 for col in w.T] for row in x]
    check(np.array_equal(observed, expected), "arbitrary precision mismatch")
    start = 16 + 4*DIM*lanes

    def replace(offset, n):
        return frame[:offset]+struct.pack("<I", n)+frame[offset+4:]

    bad = [
        (b"", cap, 101), (frame[:15], cap, 101), (frame[:-1], cap, 101),
        (frame+b"!", cap, 101), (frame, cap-1, 101),
        (replace(0, 0), cap, 102), (replace(4, 0), cap, 102),
        (replace(4, 4097), cap, 102), (replace(8, 0), cap, 102),
        (replace(12, DIM-1), cap, 102), (replace(start-4, 16*Q+1), cap, 103),
        (replace(start+8, 0), cap, 104), (replace(start+4, Q), cap, 104),
        (replace(len(frame)-4, 2*Q-1), cap, 104),
        (replace(len(frame)-8, DIM), cap, 104),
    ]
    for part, size, error in bad:
        code, buf = kernel.call(part, size)
        check(code == error and buf == b"\xa5"*size, f"refusal mismatch {code}/{error}")
    try:
        kernel.call(bytes(MAX_FRAME+1), 1)
    except ValueError as exc:
        check(str(exc) == "host frame", "wrong host error")
    else:
        raise ValueError("oversize host frame")
    return dict(scalar_scores=observed.size, native_refusals=len(bad), host_refusals=1)


def replay(model, turns, feat, kernel, lanes):
    w = model["ridge"]
    q, pieces = weights(w, lanes)
    snapshots = []
    different = 0
    max_abs = 0
    calls = 0
    transport = 0

    def scoring(z, active):
        nonlocal different, max_abs, calls, transport
        x = rows(z)
        batch = frames(x, lanes, pieces)
        observed = execute(kernel, batch, len(active), lanes)
        check(np.array_equal(integer(x, q), observed), "numeric drift")
        check(not np.any(observed[:, 78:]), "unused column")
        output = observed[:, :78]
        check(np.max(np.abs(output)) <= 8*Q, "score range")
        baseline = z @ w
        different += int((baseline.argmax(axis=1) != output.argmax(axis=1)).sum())
        max_abs = max(max_abs, int(np.max(np.abs(output))))
        transport += sum(map(len, batch)) + observed.nbytes
        calls += len(batch)
        snapshots.append(output.astype("<i8").tobytes())
        return output

    values, steps = decode(feat, model["vocab"], scoring)
    fp, fp_steps = predict(model, feat, "ridge")
    result = dict(actions=steps, scores=steps*len(model["vocab"]), fp_steps=fp_steps,
                  different_actions_on_visited_states=different,
                  different_sequences=sum(a != b for a, b in zip(fp, values, strict=True)),
                  max_abs_q24=max_abs, calls=calls, argument_and_output_bytes=transport,
                  hits=sum(a.calls == b for a, b in zip(turns, values, strict=True)),
                  accuracy=str(macro(turns, values)), score_digest=digest(b"".join(snapshots)))
    return result, values


def timing(model, feat, impl, expected):
    w = model["ridge"]
    prepared = {k: weights(w, k) for k in (2, 8)}

    def run(which):
        if which == "float":
            return predict(model, feat, "ridge")
        if which == "integer":
            q = prepared[2][0]
            return decode(feat, model["vocab"], lambda z, _: integer(rows(z), q)[:, :78])
        lanes = int(which)
        parts = prepared[lanes][1]

        def callback(z, active):
            batch = frames(rows(z), lanes, parts)
            return execute(impl[lanes], batch, len(active), lanes)[:, :78]

        return decode(feat, model["vocab"], callback)

    methods = ["float", "integer", "2", "8"]
    for key in methods:
        value, _ = run(key)
        if key != "float":
            check(value == expected, "warm replay")
    measurements = []
    for j in range(8):
        current = {}
        for key in methods[j%4:]+methods[:j%4]:
            t0, c0 = time.perf_counter_ns(), time.process_time_ns()
            value, _ = run(key)
            current[key] = [time.perf_counter_ns()-t0, time.process_time_ns()-c0]
            if key != "float":
                check(value == expected, "timed replay")
        measurements.append(current)
    return measurements


def run(args):
    frozen, model, _, _ = freeze(args.data, {})
    check(canonical(frozen) == canonical(json.loads((HERE/"freeze.json").read_bytes())), "fit")
    turns = corpus(args.data, score=True)[2]
    feat = features(turns)
    res = {"schema": "hepta.bfcl.native.v1", "training": False,
           "model": frozen["models"]["ridge"], "public_replay": True, "profiles": {}}
    methods = {}
    costs = {}
    with TemporaryDirectory() as tmp:
        for k in (2, 8):
            t0 = time.perf_counter_ns()
            kernel, receipt = compile_head(args.hia, args.compiler, Path(tmp), k)
            costs[str(k)] = time.perf_counter_ns()-t0
            methods[k] = kernel
            stress = synthetic(kernel, k)
            profile, outputs = replay(model, turns, feat, kernel, k)
            res["profiles"][str(k)] = dict(build=receipt, controls=stress, observed=profile)
        check(res["profiles"]["2"]["observed"]["score_digest"] ==
              res["profiles"]["8"]["observed"]["score_digest"], "kernel mismatch")
        sample = timing(model, feat, methods, outputs)
    save(args.results, res)
    save(args.timing, dict(compile_wall_ns=costs, paired_wall_cpu_ns=sample))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("data", "hia", "compiler", "results", "timing"):
        p.add_argument(name, type=Path)
    run(p.parse_args())
