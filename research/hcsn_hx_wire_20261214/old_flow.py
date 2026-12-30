"""Frozen four-state HCSN on AudioMNIST. See PRIOR.md for scope and reproduction.

This is a new fixed-encoder study, separate from the upstream Torch protocol.
No holdout selection. One joint fit of ten one-vs-rest ridge scores per arm.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np


UPSTREAM = "b7b873caf3220b72061592590905df87ff617786"
PINS = {
    "smooth_receiver.py": "86d9ec6035fac70c15b773a1a5b4718af96306f6bc63d1c040bbce05e08f4152",
    "causal_network.py": "61dce2d874fe94d7c9515a0a5496d04367bf8a0ee64cc1e4217bc4cf2b543826",
    "confinement.py": "611ec6ee3006b4909648e70a3181f2c776b596504a5f223b844f82e76d47df3a",
    "reference/liquidity_field.py": "807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903",
    "reference/liquidity_field_table_v1.json": "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8",
}
DATA = {
    "new_cal.npz": "a9076ed42c7fddd3726249a5ae06badfb8d566f437cac0c6555333b90a81aae6",
    "new_dev.npz": "92b21f06f0eae6024b06968c8d24ed138eef80eedd1da25b894cba84965a9b02",
    "new_test.npz": "ba83a9c2ecf5f29460231d517e05166aa28d32473fc71f6c702ee3375b454bc7",
}
THETA = np.array([.5, .7, .0004, 2.])
N = 16
FRAMES = 6
STEPS = 16
SEEDS = [1403, 1427, 1459]
REG = .01
DT = 1 / 128


def require(test, message):
    if not test:
        raise ValueError(message)


def verify(folder, pins):
    for name, expected in pins.items():
        require(sha256((folder / name).read_bytes()).hexdigest() == expected, name)


def load_data(folder, split):
    with np.load(folder / f"new_{split}.npz", allow_pickle=False) as src:
        x = src["x"].astype(np.float64)
        y, group = src["y"], src["speaker"]
    n = 1440 if split == "test" else 480
    require(x.shape == (n, FRAMES, N) and np.isfinite(x).all(), "mel")
    require(y.shape == group.shape == (n,) and (np.bincount(y) == n//10).all(), "labels")
    return x, y, group


def standardizer(v, axes):
    return v.mean(axis=axes), np.maximum(v.std(axis=axes), 1e-10)


class FrozenFlow:
    def __init__(self, seed):
        from smooth_receiver import SmoothNoisyFlow
        from confinement import field
        rng = np.random.default_rng(seed)
        self.projection = rng.normal(0., 1 / np.sqrt(N), (N, N))
        g = np.tanh(rng.normal(0., .2, (N, N)))
        graph = (g-g.mean(axis=1, keepdims=True))/N
        self.flow = SmoothNoisyFlow(graph)
        prep = self.flow.base.boundary(np.array([.1]), THETA[:3])[0]
        r0 = field.channels_numpy(prep, np.array([.05]))[0, 2]
        self.state = np.tile([.05, 1.62*r0, .1, .1], N)
        self.offset = self.emit(self.state)
        self.response = self.lift()

    def emit(self, s):
        return self.flow.boundary_differentials(s[..., 2::4], THETA)[0]

    def lift(self):
        """Exact first variation at the resting equilibrium in real arithmetic."""
        residual, j, _ = self.flow.local_derivatives(self.state, THETA)
        require(np.max(abs(residual)) < 1e-13, "operating point")
        # Held drive is v=tanh(P x). Its contribution to xdot is .05*v.
        aug = np.zeros((5*N, 5*N))
        aug[:4*N, :4*N] = j
        aug[:4*N:4, 4*N:] = .05*np.eye(N)
        z = DT * aug
        single = np.eye(5*N) + z + (z@z)/2 + (z@z@z)/6
        frame = np.linalg.matrix_power(single, STEPS)
        a, b = frame[:4*N, :4*N], frame[:4*N, 4*N:]
        c = np.zeros((N, 4*N))
        c[:, 2::4] = np.diag(self.flow.boundary_differentials(self.state[2::4], THETA)[1])
        h = np.zeros((FRAMES*N, FRAMES*N))
        for delay in range(FRAMES):
            block = c @ np.linalg.matrix_power(a, delay) @ b
            for i in range(delay, FRAMES):
                h[N*i:N*(i+1), N*(i-delay):N*(i-delay+1)] = block
        require(np.linalg.matrix_rank(h) == FRAMES*N, "rank deficient observation")
        return h

    def decode(self, emitted):
        """Block forward substitution. Each frame needs only the past and itself."""
        rhs = (emitted-self.offset).reshape(len(emitted), -1).T
        h = self.response
        answer = np.zeros_like(rhs)
        for i in range(0, N*FRAMES, N):
            answer[i:i+N] = np.linalg.solve(
                h[i:i+N, i:i+N], rhs[i:i+N] - h[i:i+N, :i] @ answer[:i]
            )
        return answer.T

    def transmit(self, drive):
        state = np.tile(self.state, (len(drive), 1))
        values = []
        counts = np.zeros((len(drive), N), dtype=np.int64)
        smallest = np.inf
        for frame in range(FRAMES):
            for _ in range(STEPS):
                previous = state[:, ::4]
                state, _, _, stages = self.flow.step(state, THETA, drive=.05*drive[:, frame])
                counts += (previous > 0) & (state[:, ::4] <= 0)
                smallest = min(smallest, *(float(u[:, ::4].min()) for u in stages))
            values.append(self.emit(state))
        return np.stack(values, axis=1), dict(crossings=int(counts.sum()),
                                               min_stage_margin=smallest)

    def check(self):
        v = np.random.default_rng(233).uniform(-1, 1, (FRAMES, N))
        step = 1e-4
        observed = self.transmit(step*np.stack([v, -v]))[0]
        fd = (observed[0]-observed[1]).ravel()/(2*step)
        pred = self.response@v.ravel()
        error = np.max(abs(fd-pred))
        relative = np.linalg.norm(fd-pred)/np.linalg.norm(pred)
        require(relative < 1e-6, "SSPRK derivative")
        h = self.response
        return dict(direction_max_error=float(error), direction_relative=float(relative),
                    rank=int(np.linalg.matrix_rank(h)), condition=float(np.linalg.cond(h)),
                    min_singular=float(np.linalg.svd(h, compute_uv=False)[-1]),
                    diagonal_block_min_singular=float(np.linalg.svd(h[:N, :N], compute_uv=False)[-1]))

    def encode(self, data):
        tic = perf_counter()
        drive = np.tanh(data@self.projection.T)
        msg, diag = self.transmit(drive)
        diag["seconds_to_emit"] = perf_counter()-tic
        raw = data.reshape(len(data), -1)
        true = drive.reshape(len(data), -1)
        features = dict(raw=raw, drive=true,
                        pooled=np.concatenate([msg.mean(axis=1), msg[:, -1]], axis=1),
                        sequence=msg.reshape(len(data), -1))
        for name, bits in (("decoded", None), ("decoded24", 24), ("decoded16", 16)):
            tic = perf_counter()
            received = msg if bits is None else np.rint(msg * 2**bits) / 2**bits
            estimate = self.decode(received)
            diag[name+"_s"] = perf_counter()-tic
            diag[name+"_rmse"] = float(np.sqrt(np.mean((estimate-true)**2)))
            features[name] = estimate
        return features, diag


def fit(features, labels):
    tic = perf_counter()
    mu, sigma = standardizer(features, 0)
    x = (features-mu)/sigma
    y = np.eye(10)[labels]
    intercept = y.mean(axis=0)
    gram = (x.T@x)/len(x) + REG*np.eye(x.shape[1])
    w = np.linalg.solve(gram, x.T@(y-intercept)/len(x))
    return (mu, sigma, w, intercept), perf_counter()-tic


def evaluate(model, x, y, groups):
    mu, sigma, w, intercept = model
    scores = ((x-mu)/sigma)@w + intercept
    require(np.isfinite(scores).all(), "nonfinite score")
    hit = scores.argmax(axis=1) == y
    return {"hits": int(hit.sum()), "n": len(hit), "accuracy": float(hit.mean()),
            "speaker_hits": {str(s): int(hit[groups == s].sum()) for s in np.unique(groups)},
            "speaker_n": {str(s): int((groups == s).sum()) for s in np.unique(groups)},
            "prediction_sha256": sha256(scores.argmax(axis=1).astype("u1").tobytes()).hexdigest()}


def fold(encoder, model):
    """Collapse the local inverse, calibration and ridge fit into one head."""
    mu, sigma, w, intercept = model
    read = w/sigma[:, None]
    matrix = np.linalg.solve(encoder.response.T, read)
    bias = intercept - mu@read - np.tile(encoder.offset, FRAMES)@matrix
    return matrix, bias


def verify_stream(head, model, messages, decoded, labels):
    """Q24 applies only to the receiver and linear readout, with one rounding."""
    mu, sigma, w, intercept = model
    reference = ((decoded-mu)/sigma)@w + intercept
    matrix, bias = head
    q = 1 << 24
    scale = 7/max(np.max(abs(matrix)), np.max(abs(bias)))
    require(np.max(abs(messages)) <= 8, "message range")
    integer_head = np.rint(np.vstack([matrix, bias])*(q*scale)).astype(np.int64)
    require(np.max(abs(integer_head)) <= 8*q, "head range")
    require((FRAMES*N+1)*(8*q)**2 < 2**63, "unsafe accumulator")
    f = np.tile(bias, (len(messages), 1))
    acc = np.tile(integer_head[-1]*q, (len(messages), 1))
    for j in range(0, N*FRAMES, N):
        m = messages[:, j:j+N]
        f += m@matrix[j:j+N]
        acc += np.rint(m*q).astype(np.int64)@integer_head[j:j+N]
    quotient, remainder = np.divmod(acc, q)
    round_up = (remainder > q//2) | ((remainder == q//2) & (quotient % 2 != 0))
    packed = quotient + round_up
    require(np.max(abs(packed)) <= 8*q, "readout range")
    err = np.max(abs(reference-f))
    require(err < 1e-8 and np.array_equal(reference.argmax(1), f.argmax(1)), "fold error")
    # A-priori bound from quantized coefficients and a declared message range.
    # e_m*||w_q||_1 + e_w*||m||_1 + e_bias + e_final, in scaled units.
    l1 = np.max(np.sum(abs(integer_head[:-1]), axis=0))
    budget = int(l1) + (8*FRAMES*N+2)*q
    top = np.partition(packed, -2, axis=1)
    eligible = (top[:, -1]-top[:, -2])*q > budget
    require(np.all(packed.argmax(1)[eligible] == reference.argmax(1)[eligible]),
            "unexpected disagreement outside rounding budget")
    selected = np.where(eligible, packed.argmax(1), f.argmax(1))
    require(np.array_equal(selected, reference.argmax(1)), "guarded result")
    return dict(fp64_max_error=float(err), scale=float(scale), q24_hits=int(
                np.sum(packed.argmax(1) == labels)), q24_disagreements=int(np.sum(
                packed.argmax(1) != reference.argmax(1))),
                guarded_disagreements=int(np.sum(selected != reference.argmax(1))),
                fp64_fallback_count=int(np.sum(~eligible)),
                q24_scaled_error_bound=budget/(2*q*q),
                q24_unscaled_max_error=float(np.max(abs(reference-packed/(q*scale)))),
                q24_head_sha256=sha256(integer_head.astype("<i8").tobytes()).hexdigest())


def run(seed, folder):
    t0 = perf_counter()
    encoder = FrozenFlow(seed)
    setup_s = perf_counter()-t0
    checks = encoder.check()
    results = {"seed": seed, "checks": checks, "setup_s": setup_s}
    groups = set()
    for split in ("cal", "dev", "test"):
        raw, labels, speakers = load_data(folder, split)
        require(groups.isdisjoint(speakers), "speaker leakage")
        groups.update(speakers)
        if split == "cal":
            mu, scale = standardizer(raw, (0, 1))
        features, diag = encoder.encode((raw-mu)/scale)
        if split == "cal":
            fitted = {name: fit(x, labels) for name, x in features.items()}
            results["fit_seconds"] = {name: item[1] for name, item in fitted.items()}
            folded = fold(encoder, fitted["decoded"][0])
        diag["stream"] = verify_stream(folded, fitted["decoded"][0], features["sequence"],
                                       features["decoded"], labels)
        results[split] = {"diag": diag, "scores": {
            name: evaluate(fitted[name][0], x, labels, speakers) for name, x in features.items()}}
        print(seed, split, diag, flush=True)
    results["max_inverse_residual"] = encoder.flow.max_visited_inverse_residual
    results["max_projection_displacement"] = encoder.flow.max_visited_projection_displacement
    return results


def summarize(runs):
    methods = list(runs[0]["test"]["scores"])
    out = {}
    for method in methods:
        records = [r["test"]["scores"][method] for r in runs]
        out[method] = [r["accuracy"] for r in records]
    # Resample speakers, averaging the same fixed seeds before taking differences.
    rng = np.random.default_rng(1414)
    pairs = {}
    for left, right in (("decoded", "pooled"), ("decoded", "sequence"), ("decoded", "drive"),
                        ("decoded", "raw"), ("decoded24", "decoded"), ("decoded16", "decoded")):
        deltas = []
        for r in runs:
            a, b = [r["test"]["scores"][m] for m in (left, right)]
            deltas.append([(a["speaker_hits"][s] - b["speaker_hits"][s])/n
                           for s, n in sorted(a["speaker_n"].items())])
        d = np.mean(deltas, axis=0)
        boot = rng.choice(d, (10000, len(d))).mean(axis=1)
        pairs[left+"-"+right] = dict(delta=float(d.mean()),
                                     paired_speaker_percentile95=np.quantile(boot, [.025, .975]).tolist())
    return {"test": out, "mean_test": {k: float(np.mean(v)) for k, v in out.items()},
            "comparisons": pairs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--audio", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    verify(args.upstream, PINS)
    verify(args.audio, DATA)
    sys.path.insert(0, str(args.upstream.resolve()))
    tic = perf_counter()
    runs = [run(seed, args.audio) for seed in SEEDS]
    payload = dict(upstream=UPSTREAM, pins=PINS, data=DATA,
                   source_hash=sha256(Path(__file__).read_bytes()).hexdigest(),
                   python=sys.version.split()[0], numpy=np.__version__,
                   platform=platform.platform(), reg=REG, runs=runs, summary=summarize(runs),
                   total_s=perf_counter()-tic)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
