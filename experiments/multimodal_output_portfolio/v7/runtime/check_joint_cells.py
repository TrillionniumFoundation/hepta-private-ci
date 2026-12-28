"""Synthetic four-stream replay of the Process equations in ../joint.py.

No checkpoint or media reader. Build offline with cached workspace dependencies.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
Q = 2**24
B = 32
OUT = 4880
BLOCK = 32 + 2 * OUT


def fixed(x):
    return np.rint(x * Q).astype(np.int64)


def projection(x, w, b):
    # In these bounded fixtures accumulator magnitude < 4868*1*0.1 + 0.1.
    if abs(x).max() > 1 or abs(w).max() > 0.1 or abs(b).max() > 0.1:
        raise ValueError("fixture accumulator bound exceeded")
    raw = fixed(x) @ fixed(w).T + Q * fixed(b)
    return np.sign(raw) * (np.abs(raw) // Q) / Q


def fixture(seed):
    rng = np.random.default_rng(seed)

    def linear(n, k):
        limit = 1 / n**0.5
        return rng.uniform(-limit, limit, (k, n)), rng.uniform(-limit, limit, k)

    encoder = linear(4868, 32)
    gain, shift = rng.uniform(0.9, 1.1, 32), rng.uniform(-0.08, 0.08, 32)
    sense, drift, content = linear(16, 32), linear(64, 32), linear(64, 32)
    heads = (rng.uniform(-0.095, 0.095, (OUT, 32)), rng.uniform(-0.08, 0.08, OUT))
    route, temp = linear(35, 1), rng.uniform(-0.3, 0.3, 2)
    params = np.concatenate([p.ravel() for p in (
        *encoder, gain, shift, *sense, *drift, *content, *heads, *route, temp
    )])
    feat = np.column_stack((
        np.eye(4)[rng.integers(4, size=B)],
        rng.uniform(-0.15, 0.15, (B, 1024)),
        rng.integers(256, size=(B, 768 + 3072)) / 255,
    ))
    early, late = (rng.dirichlet(np.ones(16) * k, B) for k in (0.9, 0.35))
    late[0] = np.eye(16)[0]  # exercise the log floor
    rows = np.column_stack((feat, early, late))

    def step(state, p):
        z, v, h = state
        x = np.column_stack((z, np.tanh(p @ sense[0].T + sense[1])))
        u = 0.65 * v + np.tanh(x @ drift[0].T + drift[1]) - 0.12 * h
        e = 1 / (1 + np.exp(-5 * (u - 0.35)))
        c = np.tanh(x @ content[0].T + content[1])
        return z + 0.45 * (0.25 + 0.75 * e) * (c - z), (1 - e) * u, 0.8 * h + e

    def reference(quantized):
        w, b = encoder
        if quantized:
            x = sum(projection(feat[:, a:j], w[:, a:j], b if a == 0 else np.zeros_like(b))
                    for a, j in [(0, 4), (4, 1028), (1028, 1796), (1796, 4868)])
        else:
            x = feat @ w.T + b
        norm = (x - x.mean(1, keepdims=True)) / np.sqrt(x.var(1, keepdims=True) + 1e-5)
        z = np.tanh(norm * gain + shift)
        state = step((z, 0, 0), early)
        entropy = -(early * np.log(np.maximum(early, 1e-30))).sum(1)
        route_x = np.column_stack((state[0], -np.sort(-early)[:, :2], entropy))
        score = 6 * np.tanh((route_x @ route[0].T + route[1]) / 3)
        pieces = [x, z, state[0], score, quota(score)]
        for i, p in enumerate((early, late)):
            c = step(state, p)[0]
            if quantized:
                c = fixed(c) / Q
                raw = projection(c, *heads)
            else:
                raw = c @ heads[0].T + heads[1]
            logits = np.log(np.maximum(p, 1e-9)) / np.exp(np.log(2) * np.tanh(temp[i]))
            logits += 0.6 * raw[:, :16]
            probs = np.exp(logits - logits.max(1, keepdims=True))
            probs /= probs.sum(1, keepdims=True)
            audio = 0.25 * np.tanh(raw[:, 16:1040])
            pixels = np.tile(feat[:, 1028:1796], (1, 5)) + 0.06 * np.tanh(raw[:, 1040:])
            pieces.extend((c, raw, probs, audio, pixels.clip(0, 1)))
        return np.column_stack(pieces)

    return params, rows, reference(True), reference(False)


def quota(score):
    low, high = score.min() - 45, score.max() + 45
    for _ in range(60):
        mid = (low + high) * 0.5
        q = 1 / (1 + np.exp(mid - score))
        if q.sum() > 16:
            low = mid
        else:
            high = mid
    return q


def run(binary, seed):
    params, rows, expected, original = fixture(seed)

    def payload(data):
        return params.astype("<f8").tobytes() + data.astype("<f8").tobytes()

    def native(data):
        result = subprocess.run([binary], input=payload(data), check=True, capture_output=True)
        return np.frombuffer(result.stdout, "<f8").reshape(B, 98 + 2 * BLOCK)

    out = native(rows)
    if not np.isfinite(out).all():
        raise ArithmeticError("nonfinite replay")
    np.testing.assert_allclose(out, expected, atol=2e-14, rtol=0)
    np.testing.assert_array_equal(out[:, :32], expected[:, :32])
    deltas = {}
    for i, path in enumerate(("early", "late")):
        a = 98 + i * BLOCK
        b = a + 32 + OUT
        np.testing.assert_array_equal(out[:, a:b], expected[:, a:b])
        dx = np.abs(out[:, b:b+OUT] - original[:, b:b+OUT])
        deltas[path] = [float(np.max(x)) for x in np.split(dx, [16, 1040, 1808], 1)]
        np.testing.assert_allclose(out[:, b:b+16].sum(1), 1, atol=1e-14, rtol=0)
        np.testing.assert_array_equal(out[:, b:b+16].argmax(1), original[:, b:b+16].argmax(1))
    changed = rows.copy()
    changed[:, -16:] = np.roll(rows[:, -16:], 1, axis=0)
    altered = native(changed)
    np.testing.assert_array_equal(out[:, :98+BLOCK], altered[:, :98+BLOCK])
    if not np.all(np.any(out[:, 98+BLOCK:] != altered[:, 98+BLOCK:], axis=1)):
        raise AssertionError("late posterior was ignored")
    np.testing.assert_allclose(out[:, 97].sum(), 16, rtol=0, atol=1e-10)
    np.testing.assert_allclose(out, original, rtol=0, atol=2e-5)
    if seed == 19931:
        bad = rows.copy()
        bad[0, -1] = -1
        for invalid in [b"", payload(rows) + b"x", payload(bad),
                        np.array([np.nan], "<f8").tobytes() + payload(rows)[8:]]:
            result = subprocess.run([binary], input=invalid, capture_output=True)
            if result.returncode != 1 or result.stdout:
                raise AssertionError("malformed input accepted")
    return dict(seed=seed, synthetic_parameters=params.size,
                payload_sha256=hashlib.sha256(payload(rows)).hexdigest(),
                rust_expected_late_count=float(out[:, 97].sum()),
                exact_stem_values=B*32, exact_raw_affine_outputs=B*OUT*2,
                max_abs_vs_quantized_reference=float(abs(out-expected).max()),
                max_abs_vs_float_reference=float(abs(out-original).max()),
                max_abs_quota_error_vs_float=float(abs(out[:, 97] - original[:, 97]).max()),
                max_abs_decoded_vs_float=deltas, text_argmax_changes=0,
                early_records_unchanged_after_late_permutation=B)


def verify(binary):
    checks = [run(binary, seed) for seed in (19931, 22541, 38371)]
    print(json.dumps(dict(numpy=np.__version__, batch_size=B,
                          modality_order=["text", "audio", "image", "video"],
                          projector_inputs=[4, 1024, 768, 3072],
                          output_widths=[16, 1024, 768, 3072],
                          cells_per_shared_batch=305, malformed_payloads_rejected=4,
                          results=checks), allow_nan=False, indent=2))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--binary", type=Path)
    p.add_argument("--repo", type=Path)
    args = p.parse_args()
    if args.binary:
        verify(args.binary.resolve())
        return
    root = args.repo or next(folder for folder in HERE.parents
                             if (folder / "codex-rs/hepta-neuron").is_dir())
    rs = root.resolve() / "codex-rs"
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "Cargo.toml").write_text(f"""[workspace]
[package]
name = "joint-cells"
edition = "2024"
version = "0.0.0"
[dependencies]
codex-hepta-types = {{path = {json.dumps(str(rs / 'hepta-types'))}}}
codex-hepta-neuron = {{path = {json.dumps(str(rs / 'hepta-neuron'))}}}
[[bin]]
name = "joint-cells"
path = {json.dumps(str(HERE / 'joint_cells.rs'))}
""")
        shutil.copyfile(rs / "Cargo.lock", folder / "Cargo.lock")
        subprocess.run(["cargo", "build", "--offline", "--release", "--target-dir", str(folder / "target")], check=True, cwd=folder)
        verify(folder / "target/release/joint-cells")


if __name__ == "__main__":
    main()
