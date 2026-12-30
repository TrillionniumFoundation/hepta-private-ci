"""Post-hoc numerical fidelity test of the frozen paired classifier, without fitting.

Use --rust-root PATH for the real Rust shared encoder subset and i128 head.
A lowercase 'q48' selects the host-only integer reference. 'hia48' also runs
the audited high-limb HIA executable and requires identical Q24 feature bytes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
from check_stem import PINS, REV, rust_slice, require
from pen_cell import PenHead, read_rows, encode
from stem import token_drives, recurrent, q24_digest

HERE = Path(__file__).resolve().parent
Q = 1 << 24
HEAD = "0e97a6c15d88bc5624a3b1a36ee82a2752472c3067b61fa691a655af8d0a74dd"
PRED = "b4a8db2d7d64b154b58ba6b5104e10feb61b17d4f668a2e1c98875cda4a30572"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def paired_hia(xy):
    # Match the locked paired specialization but retain the HIA call counter.
    z = token_drives(xy)
    v = z[:, :, 2:4]
    tangent = v/np.sqrt((v*v).sum(-1, keepdims=True)+.01)
    x = np.concatenate([z, .7*tangent], axis=2)
    values, calls = recurrent(.6*np.concatenate([x, -x], axis=0), "hia48", dt=2.)
    plus, minus = np.split(values, 2)
    diff = plus-minus
    diff[:, 1:, :8] -= np.exp(-1.5)*diff[:, :-1, :8].copy()
    return diff.reshape(len(xy), -1), calls


def nearest(a):
    require(np.isfinite(a).all() and abs(a).max() <= 64, "finite profile")
    return np.rint(a*Q).astype(np.int64)


def head_bytes(encoder, labels, W, B):
    payload = bytearray(b"HPQ1"+encoder)
    for cls, w, b in zip(labels, W, B, strict=True):
        payload.extend(struct.pack(">Bq", cls, b))
        payload.extend(w.astype(">i4").tobytes())
    return payload


def append_row(buffer, x, h):
    buffer.extend(x.astype(">i4").tobytes())
    buffer.extend(h.astype(">i4").tobytes())
    for domain, vec in (("hepta.neuron.shared-encoder.input.q24.v1", x),
                        ("hepta.neuron.shared-encoder.feature.q24.v1", h),
                        ("hepta.neuron.input-features.q24.v1", h)):
        buffer.extend(bytes.fromhex(q24_digest(domain, vec)))


def rust(root, payload, predictions, winners):
    for name, digest in PINS.items():
        require(sha((root / name).read_bytes()) == digest, f"upstream changed: {name}")
    with tempfile.TemporaryDirectory(prefix="hcsn-paired-") as folder:
        path = Path(folder)
        rust_slice(root, path)
        (path / "Cargo.toml").write_text(
            '[package]\nname="paired-probe"\nversion="0.1.0"\nedition="2021"\n'
            '[dependencies]\ncodex-hepta-types={path="types"}\ncodex-hepta-neuron={path="neuron"}\n'
        )
        (path / "src").mkdir()
        src = (HERE / "paired_probe.rs").read_bytes()
        (path / "src/main.rs").write_bytes(src)
        (path / "paired.dat").write_bytes(payload)
        result = subprocess.check_output(["cargo", "run", "--offline", "--release", "--quiet"],
                                         cwd=path, text=True)
        n, artifact, votes, scores = result.split()
        require((int(n),artifact,votes,scores) == (len(predictions),sha(payload),sha(predictions),sha(winners)),
                "Rust integer replay mismatch")
        return {"upstream": REV, "records": int(n), "validated_digests": 3*int(n),
                "fixture_sha256": artifact, "predictions_sha256": votes,
                "winning_prototype_and_i128_score_sha256": scores,
                "lock_sha256": sha((path / "Cargo.lock").read_bytes()),
                "driver_sha256": sha(src),
                "rustc": subprocess.check_output(["rustc", "--version"], text=True).strip()}


def run(data, checkpoint, backend, root):
    old = json.loads((HERE / "PEN_TEST.json").read_text())
    for name in ("pen_cell.py", "stem.py", "hia_theta.py"):
        require(sha((HERE / name).read_bytes()) == old["source_hashes"][name], "source drift")
    model = PenHead.load(checkpoint)
    require(model.digest() == HEAD and model.arm == "paired", "unexpected head")
    xy, labels = read_rows(data, "test")
    require(len(xy) == 3498, "different panel")
    # This local encoder descriptor is for the finite probe only.
    descriptor = ["paired:q24-input:q48-state:q24-feature:v1", "generation:1",
                  *(old["source_hashes"][k] for k in ("stem.py", "hia_theta.py", "pen_cell.py"))]
    encoder = hashlib.sha256("/".join(descriptor).encode()).digest()
    W, B = nearest(model.w), nearest(model.b)
    require(W.shape == (810, 192) and abs(W).max() <= 4*Q and abs(B).max() <= 64*Q, "head bounds")
    payload = head_bytes(encoder, model.labels, W, B)
    calls = 0
    reference, predictions, winners = bytearray(), bytearray(), bytearray()
    max_error, maxbound, minmargin, proven = 0, 0, 2**62, 0
    for sample in np.array_split(xy, 32):
        h = encode(sample, "paired")
        reference.extend(model.logits_h(h).argmax(1).astype("u1").tobytes())
        raw = nearest(sample)
        require(abs(raw).max() <= Q, "bad input")
        H = nearest(encode(raw/Q, "paired", "q48"))
        require(abs(H).max() <= 8*Q, "feature range")
        if backend == "hia48":
            tested, n = paired_hia(raw/Q)
            require(np.array_equal(H, nearest(tested)), "HIA Q24 feature disagreement")
            calls += n
        # Exact per-component error ceiling. Q*h is a power-of-two rescaling.
        E = np.maximum(np.ceil(h*Q).astype(np.int64)-H, H-np.floor(h*Q).astype(np.int64))
        require(E.min() >= 0 and E.max() <= 1024, "residual profile")
        # 192 * 8 * 4 * Q^2 + 64 * Q^2 < 2^61. The doubled
        # score difference and error bound fit signed i64 in this profile.
        I = H @ W.T + B*Q
        D = 2*(E @ np.abs(W.T)) + (np.abs(H)+E).sum(1)[:, None] + Q
        best = I.argmax(1)
        cls = model.labels[best]
        others = np.where(model.labels != cls[:, None], 2*I+D, np.iinfo(np.int64).min)
        margin = (2*I-D)[np.arange(len(I)), best] - others.max(1)
        max_error = max(max_error, int(E.max()))
        maxbound = max(maxbound, int(D.max()))
        minmargin = min(minmargin, int(margin.min()))
        proven += int(np.count_nonzero(margin > 0))
        predictions.extend(cls.astype("u1").tobytes())
        for j, k in enumerate(best):
            winners.extend(int(k).to_bytes(2, "big"))
            winners.extend(int(I[j,k]).to_bytes(16, "big", signed=True))
            append_row(payload, raw[j].ravel(), H[j])
    require(sha(reference) == PRED == old["results"]["paired"]["prediction_sha256"], "panel replay")
    flips = sum(a != b for a,b in zip(reference, predictions, strict=True))
    require(proven == len(labels) and flips == 0, "insufficient separation or label change")
    if backend == "hia48":
        require(calls == 3498*2*8*8*27, "unexpected HIA calls")
    return {
        "role": "post-hoc numerical fidelity on the existing paired test panel",
        "checkpoint": HEAD, "panel": len(labels), "backend": backend,
        "native_high_limb_calls": calls, "certified_decisions": proven, "flips": flips,
        "correct": int(np.sum(labels == np.frombuffer(predictions, dtype="u1"))),
        "quantized_input_width": 16, "feature_width": 192,
        "max_component_error_ceiling_q24": max_error,
        "score_bound_numerator_max": maxbound, "margin_numerator_min": minmargin,
        "denominator": 2*Q*Q, "max_logit_error_bound": maxbound/(2*Q*Q),
        "min_certified_class_margin": minmargin/(2*Q*Q),
        "payload_sha256": sha(payload), "predictions_sha256": sha(predictions),
        "winning_prototype_and_i128_score_sha256": sha(winners),
        "source_sha256": sha(Path(__file__).read_bytes()),
        "rust": rust(root, payload, predictions, winners) if root else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--backend", choices=("q48", "hia48"), default="hia48")
    parser.add_argument("--rust-root", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.checkpoint, args.backend, args.rust_root), indent=2))
