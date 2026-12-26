"""Cross-check the NumPy receiver against the uncompressed physical law."""

import argparse
import hashlib
from pathlib import Path

import features as ft
import frozen_grid as fg
import numpy as np
import torch

import motion
import receiver as r

w = fg.w
HERE = Path(__file__).resolve().parent


def constants(lock, raw, path):
    norm = ft.fit(raw)
    d = {k: getattr(norm, k) for k in r.NORMALIZERS}
    stamp = hashlib.sha256(b"".join(t.tobytes() for t in d.values())).hexdigest()
    if stamp != lock["panel"]["constants"]:
        raise ArithmeticError("norm")
    if not path.exists():
        with path.open("xb") as f:
            np.savez(f, **d)
    sha = w.rg.sha(path)
    d2 = r.load(path, sha)
    if any(not np.array_equal(d[k], d2[k]) for k in d):
        raise ValueError("stale")
    return norm, d, sha


def compare(err, key, a, b, tolerance=1.0e-10):
    if a.shape != b.shape or not np.isfinite(a - b).all():
        raise ArithmeticError("nonfinite")
    maximum = float(np.abs(a - b).max())
    if maximum > tolerance:
        raise ArithmeticError((key, maximum))
    err[key] = max(err.get(key, 0.0), maximum)


@torch.inference_mode()
def run(home, work, models, dest):
    torch.set_num_threads(1)
    lock = fg.heads()
    raw, info, _ = w.rg.roster(home, work, w.c.GROUPS["train"])
    if any(lock["panel"][k] != v for k, v in info.items()):
        raise ValueError("training set")
    norm, d, sha = constants(lock, raw, dest / "norm.npz")
    rng = np.random.default_rng(701)
    b = np.r_[
        motion.LOW + motion.SPAN * rng.random((96, 8)),
        np.full((1, 8), motion.LOW),
        np.full((1, 8), motion.LOW + motion.SPAN),
    ]
    ids = np.arange(17)[:, None] * 128 + rng.integers(128, size=(17, 4))
    a = raw["audio"][ids.flatten()]
    v = raw["video"][ids.flatten()]
    changes = ft.changes({"audio": a, "video": v})
    del raw
    prompts = ft.QUESTIONS * (len(a) // 2)
    err = {}
    count = 0
    violations = 0
    for name, row in lock["models"].items():
        m = fg.parent(lock, models, name)
        p = r.load(models / name / "model.npz", row["file"])
        compare(
            err,
            "test_boundary",
            motion.triplet(b, p, m.kind),
            m.core.advance(torch.from_numpy(b), 3).transpose(0, 1).numpy(),
            1e-13,
        )
        for s in range(4):
            args = (
                prompts,
                a[:, :4],
                v[:, :4],
                a[:, 4:7] if s & 1 else None,
                v[:, 4:7] if s & 2 else None,
            )
            view = r.Visible(*args)
            for bit in (1, 2):
                if s & bit:
                    compare(err, "signal", view.observe(bit), changes[:, bit - 1])
                else:
                    try:
                        view.observe(bit)
                    except ValueError:
                        violations += len(a)
                    else:
                        raise ArithmeticError("information leak")
            admitted = ft.visible(norm, *args)
            x, y = r.channels(d, view)
            compare(err, "x", x, admitted.acoustic)
            compare(err, "y", y, admitted.visual)
            q = torch.from_numpy(admitted.cue)
            i = m.begin(
                torch.from_numpy(admitted.acoustic),
                torch.from_numpy(admitted.visual),
                q,
                torch.from_numpy(admitted.seen),
            )
            z = r.begin(x, y, view.cue, np.full(len(a), s), p)
            compare(err, "initial", z, i.numpy())
            compare(
                err,
                "reads",
                motion.triplet(z, p, m.kind),
                m.core.advance(i, 3).transpose(0, 1).numpy(),
            )
            pred = r.forward(p, m.kind, d, view)
            ref = m.inference(admitted)
            for k in ("logits", "residual", "sound"):
                compare(err, k, getattr(pred, k), getattr(ref, k).numpy())
            compare(
                err, "argmax", pred.logits.argmax(1), ref.logits.argmax(1).numpy(), 0
            )
            count += len(a)
    rec = {
        "normalizer": sha,
        "source": {
            f.name: w.rg.sha(f)
            for f in (Path(__file__), Path(r.__file__), Path(motion.__file__), fg.LOCK)
        },
        "boundary_rows": len(b) * 9,
        "capture_rows": count,
        "denied_signals": violations,
        "maximum_abs": err,
    }
    print(rec)
    with (HERE / "parity_v1.json").open("x") as f:
        f.write(w.dump(rec))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("home", "work", "models", "dest"):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
