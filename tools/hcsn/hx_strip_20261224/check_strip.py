"""Independent pricing comparisons, signed slopes and native HIA replay."""

import ctypes
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import mpmath as mp
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

from strip import Contract, Strip

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from boundary_channels_20261221.validate import oracle

S = 1 << 30


def pricing(s):
    p = s.p
    a7, losses = [], []
    # Price each remaining maturity separately, before averaging positions.
    for x in [0.0, 0.001, 0.03, 0.1, 0.24, 0.4, 0.6, 0.8, 1.0]:
        with mp.workdps(80):
            b, e, *_ = oracle(
                list(
                    map(
                        mp.mpf,
                        [p.r, p.delta, p.alpha, p.tax, p.coupon, 1.0, p.sigma, p.q - p.r, p.m, x],
                    )
                )
            )
            call, put = s.values(x)
            a7 += [abs(s.B - float(b)), abs(call - float(e / (b + e)))]

        def bond_loss(t):
            def h(rate):
                v = p.sigma * np.sqrt(t)
                z = np.sqrt(s.a**2 + 2 * rate / s.s2)
                return sum(np.exp((w - s.a) * x) * ndtr(-x / v - w * v) for w in [z, -z])

            c = p.coupon / (p.q * p.m)
            safe = c + (1 / p.m - c) * np.exp(-p.q * t)
            risky = c + (safe - c) * (1 - h(0)) + (p.alpha * float(b) / p.m - c) * h(p.q)
            return safe - risky

        book = (
            quad(bond_loss, 0, p.m, epsabs=2e-14, epsrel=2e-13, points=[min(p.m, x * x / s.s2)])[0]
            / p.m
        )
        loss = (1 - s.weight) * bond_loss(p.m) + s.weight * book
        if x == 0:
            norm = loss
        losses.append(abs(loss / norm - put))
    return max(a7), max(losses)


def native():
    # Run the official hosted HIA assembler from a separately pinned checkout.
    with tempfile.TemporaryDirectory() as tmp:
        obj, so = Path(tmp) / "strip.o", Path(tmp) / "strip.so"
        cli = [sys.executable, "-c", "from hepta.cli import hia_main; raise SystemExit(hia_main())"]
        source = HERE / "strip.hepta"
        result = subprocess.run(
            cli + ["build", str(source), "--backend", "native", "-o", str(obj)],
            check=True,
            capture_output=True,
        )
        meta = json.loads(result.stdout)
        sha = hashlib.sha256(obj.read_bytes()).hexdigest()
        if (
            not meta["claims"]["direct_machine_code"]
            or meta["claims"]["fallback_used"]
            or sha != meta["artifact_sha256"]
        ):
            raise RuntimeError("build identity mismatch")
        subprocess.run(["cc", "-shared", str(obj), "-o", str(so)], check=True)
        op = ctypes.CDLL(str(so)).strip_q30
        op.argtypes, op.restype = [ctypes.c_uint64] * 5, ctypes.c_uint64
        s = Strip()
        ctrl = s.table()
        q = np.floor(ctrl * S + 0.5).astype(np.int64)
        x = np.linspace(0.0, 1.0, 16385)
        idx = np.minimum((x * len(q)).astype(int), len(q) - 1)
        t = x * len(q) - idx
        u = np.floor(t * S + 0.5).astype(np.int64)
        rows = q[idx]
        v = rows
        for _ in range(3):
            v = (v[:, :-1] * (S - u[:, None, None]) + v[:, 1:] * u[:, None, None] + S // 2) // S
        actual = np.array([[op(*pt[:, j], ui) for j in range(2)] for pt, ui in zip(rows, u)])
        np.testing.assert_array_equal(actual, v[:, 0])
        exact = s.values(x)
        v = ctrl[idx]
        for _ in range(3):
            v = v[:, :-1] * (1 - t[:, None, None]) + v[:, 1:] * t[:, None, None]
        # Random interior positions and all-box corner stress independent of the x grid.
        rng = np.random.default_rng(123)
        stress = np.vstack(
            [rng.integers(0, S + 1, (4096, 5)), np.indices((2,) * 5).reshape(5, -1).T * S]
        )
        for *r, u0 in stress.tolist():
            got = op(*r, u0)
            while len(r) > 1:
                r = [((S - u0) * a + u0 * b + S // 2) // S for a, b in zip(r, r[1:])]
            if got != r[0]:
                raise ArithmeticError("native stress mismatch")
        return dict(
            source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            object_sha256=sha,
            object_bytes=meta["artifact_bytes"],
            hia_core="62649f3b05e84ef1309837de52958ca6df8fb923",
            # The runner verifies this checkout before recording its identity.
            claims=meta["claims"],
            native_matches=actual.size + len(stress),
            max_native_vs_reference=float(abs(actual / S - exact).max()),
            max_cubic_vs_reference=float(abs(v[:, 0] - exact).max()),
        )


if __name__ == "__main__":
    import hepta.cli

    checkout = Path(hepta.cli.__file__).resolve().parents[1]
    revision = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
    if revision != "62649f3b05e84ef1309837de52958ca6df8fb923":
        raise RuntimeError("use pinned Hepta checkout")
    s = Strip()
    panel = [Strip(Contract(coupon=c)) for c in [0.0033, 0.0066, 0.0099, 0.0121]]
    errors = np.array([pricing(v) for v in panel])
    rejected = 0
    for bad in [Contract(alpha=0.6), Contract(coupon=0.03), Contract(sigma=0), Contract(m=np.nan)]:
        try:
            Strip(bad)
        except ValueError:
            rejected += 1
    h = 1e-4
    vals = s.values(np.arange(5) * h)
    slopes = np.array([-25, 48, -36, 16, -3]) @ vals / (12 * h)
    result = dict(
        B=s.B,
        weight=s.weight,
        cap=s.cap,
        new_slope=s.new_slope,
        book_slope=s.book_slope,
        contact_slopes=slopes.tolist(),
        rejected=rejected,
        max_a7_error=errors[:, 0].max(),
        max_loss_error=errors[:, 1].max(),
        contracts=len(panel),
        native=native(),
    )
    print(json.dumps(result, indent=2, allow_nan=False))
    if not (
        rejected == 4
        and errors.max() < 1e-10
        and abs(slopes).max() < 1e-8
        and result["native"]["max_native_vs_reference"] < 3e-9
    ):
        raise ArithmeticError("operator check failed")
