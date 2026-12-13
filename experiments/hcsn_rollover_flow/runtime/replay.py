"""Replay locked trajectories through the crate's actual stem, owner and two cells."""
import csv
import json
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import numpy as np

from adaptive.fit import fit, GAIN
from flow.paired import load
from flow.kernel import LOOK, forward

P = Path(__file__).resolve().parents[1]
S = 1 << 24


def pack(x):
    return x.astype("<f8").tobytes()


def replay(root, exe, work):
    report = {}
    for kind, task in enumerate(["av", "har"]):
        x, y, _, n, t = load(root, task, 13)
        with (P / "adaptive" / (task + "_lock.csv")).open() as f:
            lock = next(r for r in csv.DictReader(f) if r["mode"] == "hx")
        _, w = fit(x[:t], y[:t], n, "hx", float(lock["amplitude"]))
        assert lock["weight_sha256"] == sha256(b"".join(map(pack, w))).hexdigest()
        suffix = bytes([kind]) + bytes(7)
        body = b"HXRFL001" + suffix + pack(LOOK) + pack(w[0]) + pack(w[1])
        prefix = b"HXRHD001" + suffix + sha256(body).digest()
        head = prefix + pack(w[2])
        model = work / "model"
        out = work / "classifier"
        model.write_bytes(body)
        out.write_bytes(head)
        args = [exe, model, sha256(body).hexdigest(), out, sha256(head).hexdigest()]
        dtype = np.dtype([("features", "<i8", (72,)), ("scores", "<f8", (y.shape[1],))])
        for mask in ([3, 1, 2] if kind == 0 else [1]):
            real = x[t:].copy()
            if kind == 0 and mask != 3:
                real[:, :, (10 if mask == 1 else 0):(20 if mask == 1 else 10)] = 0
            q = np.rint(real * S).astype("<i8")
            cols = np.concatenate(np.split(q, 2 if not kind else 1, axis=2), axis=1)
            raw = b"".join(bytes([mask]) + a.tobytes() for a in cols)
            def run():
                proc = subprocess.run(args, input=raw, stdout=subprocess.PIPE, check=True)
                return np.frombuffer(proc.stdout, dtype)
            rust = run()
            # Quantize inputs before the body, and pooled features before the head.
            _, (_, f) = forward(q / S, w, "hx", GAIN, "stats")
            ref = np.rint(f[:, :-1] * S).astype("<i8")
            np.testing.assert_array_equal(rust["features"], ref)
            np.testing.assert_allclose(rust["scores"], (ref / S) @ w[2][:-1] + w[2][-1],
                                       rtol=1e-12, atol=2e-12)
            z = forward(real, w, "hx", GAIN, "stats")[0]
            pred = rust["scores"].argmax(1)
            report[task + str(mask)] = dict(
                rows=len(z), features=ref.size, exact=True,
                max_score_error=float(abs(z - rust["scores"]).max()),
                changed=int((z.argmax(1) != pred).sum()),
                correct=int((pred == y[t:].argmax(1)).sum()),
                body=args[2], head=args[4])
            for bad in (raw[:-1], b"\0" + raw[1:]):
                r = subprocess.run(args, input=bad, capture_output=True)
                assert r.returncode and not r.stdout
            # Change only a class bias. A stale pin and a mismatched encoder must fail.
            new = w[2].copy()
            new[-1, 0] += .03125
            trial = prefix + pack(new)
            for data, digest in [(trial, args[4]), (trial[:16]+bytes(32)+trial[48:], None)]:
                out.write_bytes(data)
                r = subprocess.run(args[:-1]+[digest or sha256(data).hexdigest()],
                                   input=raw, capture_output=True)
                assert r.returncode and not r.stdout
            out.write_bytes(trial)
            args[-1] = sha256(trial).hexdigest()
            edited = run()
            np.testing.assert_array_equal(rust["features"], edited["features"])
            expected = rust["scores"].copy()
            expected[:, 0] += .03125
            np.testing.assert_allclose(expected, edited["scores"], atol=1e-12, rtol=0)
            out.write_bytes(head)
            args[-1] = sha256(head).hexdigest()
            assert run().tobytes() == rust.tobytes()
    return report


if __name__ == "__main__":
    default = P.parents[1] / "codex-rs/target/release/examples/hcsn_rollover"
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(replay(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else default,
                                Path(tmp)), indent=2))
