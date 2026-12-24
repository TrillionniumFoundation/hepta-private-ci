"""Exercise split additions, independent affine goals, and an actual optional HIA path."""

import argparse
import json
from pathlib import Path
import torch

from datasets import load
from hia_moments import build, encode, merge, restore, verify
from incremental import IncrementalBoundary
from moment_editor import moments, fit_moments, Moments


def check(hia=False):
    torch.manual_seed(891)
    torch.set_num_threads(1)
    x, y, e, z, _ = load("digits")
    X = ((x - x.min()) / (x.max() - x.min()) * 255).round().byte()
    E = (((e - x.min()) / (x.max() - x.min()) * 255).round().clamp(0, 255) / 255).float()
    part = y < 5
    a = moments(X[part].double() / 255, y[part])
    b = moments(X[~part].double() / 255, y[~part])
    record = a.merge(b)
    if hia:
        lib = build()
        assert verify(lib) == json.loads(Path("hia_moments.json").read_text())
        A = encode(lib, X[part], y[part])
        B = encode(lib, X[~part], y[~part])
        combined = restore(merge(lib, A, B, 65), 65)
        for approx, exact in zip(record, combined, strict=True):
            torch.testing.assert_close(exact, approx, rtol=1e-11, atol=1e-10)
        record = combined
    old = IncrementalBoundary.from_moments(a)
    before = old(E[:40]).detach()
    m = IncrementalBoundary.from_moments(record)
    assert torch.equal(old(E[:40]), before)
    assert not torch.equal(m.layer.weight, old.layer.weight)
    p = fit_moments(record, 11, 8)
    target = (E.double() @ p.transform + p.bias).flatten(1) @ p.coef + p.intercept
    with torch.no_grad():
        out = m(E)
        copy = IncrementalBoundary(8, 8)
        copy.load_state_dict(m.state_dict())
        assert torch.equal(out, copy(E))
        diff = float((out - target).square().mean().sqrt())
        assert diff < 0.01
        print(
            "hia",
            hia,
            "RMS",
            diff,
            "affine",
            int((target.argmax(1) == z).sum()),
            "physical",
            int((out.argmax(1) == z).sum()),
            "different",
            int((target.argmax(1) != out.argmax(1)).sum()),
        )
    m.train()
    torch.nn.functional.cross_entropy(m(X[:20].float() / 255), y[:20]).backward()
    assert all(t.grad.isfinite().all() and t.grad.norm() > 0 for t in m.parameters())
    for invalid in [
        Moments(record.gram, record.rhs[:, :9]),
        Moments(record.gram, record.rhs * 0),
        Moments(record.gram, record.rhs * float("nan")),
    ]:
        try:
            IncrementalBoundary.from_moments(invalid)
        except ValueError:
            continue
        raise AssertionError("invalid moments accepted")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--hia", action="store_true")
    check(p.parse_args().hia)
