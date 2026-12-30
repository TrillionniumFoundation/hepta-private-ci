"""CPU checks for the positive theta modes and the retained HIA operator.

Run python check_hia_theta.py inside a checkout. Requires NumPy and the three
pinned repository files named in hia_theta.py. Prints a JSON receipt to stdout.
"""
import itertools
import json
import math

import numpy as np

if __package__:
    from .hia_theta import ELF_SHA, Q, ThetaMemory, _coarse, _native_lerp, _wide, positive_grid
else:
    from hia_theta import ELF_SHA, Q, ThetaMemory, _coarse, _native_lerp, _wide, positive_grid


def _require(ok, message):
    if not ok:
        raise AssertionError(message)


def round_even(n, d):
    i, r = divmod(n, d)
    return i + int(r * 2 > d or (r * 2 == d and i % 2 == 1))


def arithmetic():
    fn = _native_lerp()
    rng = np.random.default_rng(61030)
    counts = {}
    for size, kernel in ((Q, _coarse), (Q * Q, _wide)):
        edges = sorted({0, 1, 2, Q - 1, Q, size // 2 - 1, size // 2, size // 2 + 1,
                        size - Q, size - 2, size - 1, size})
        rows = np.asarray(list(itertools.product(edges, repeat=3)), dtype=np.int64)
        rows = np.vstack([rows, rng.integers(0, size + 1, size=(4096, 3))])
        exact = [(size - t) * a + t * b for a, b, t in rows.tolist()]
        oracle = [n // size if size == Q else round_even(n, size) for n in exact]
        host = kernel(*rows.T, None)
        native = kernel(*rows.T, fn)
        _require(np.array_equal(host, oracle), "host vs unbounded integer oracle")
        _require(np.array_equal(native, oracle), "HIA vs unbounded integer oracle")
        counts[f"q{size.bit_length()-1}"] = {
            "integer_oracle_cases": len(rows),
            "ties": sum(n % size == size // 2 for n in exact),
            "native_calls": len(rows),
            "mismatches": 0,
        }
    return counts


def _trials():
    rng = np.random.default_rng(365)
    # Controls include zero duration, saturated drive and reverse steps.
    yield 0, np.array([0.5, 0.0, 1.0, 0.125])
    yield 0.125, np.ones(4)
    yield 0.125, np.zeros(4)
    yield 100, np.array([1, 0, 1, 0])
    for i in range(256):
        yield (0.125, 0.25, 1, 0.003)[i % 4], rng.random(4)


def stream():
    ms = {key: ThetaMemory(tolerance=1e-6, backend=key)
          for key in ("hia", "hia48", "f64", "q24", "q48")}
    err = {"hia": 0.0, "hia48": 0.0}
    bound = err.copy()
    count = 0
    for dt, drive in _trials():
        count += 1
        outputs = {k: m.step(drive, dt) for k, m in ms.items()}
        for hi, host in (("hia", "q24"), ("hia48", "q48")):
            _require(np.array_equal(ms[hi]._state, ms[host]._state), "mode mismatch")
            _require(np.array_equal(outputs[hi], outputs[host]), "aggregation mismatch")
            measured = float(np.max(abs(outputs["f64"] - outputs[hi])))
            _require(measured <= ms[hi].error_bound + 8e-15, "stream error bound")
            _require(np.all((ms[hi]._state >= 0) & (ms[hi]._state <= ms[hi].scale)),
                     "mode outside unit box")
            err[hi] = max(err[hi], measured)
            bound[hi] = max(bound[hi], ms[hi].error_bound)
    _require(err["hia48"] < err["hia"] * 1e-5, "no material precision improvement")
    return {
        "steps": count, "channels": 4, "modes": len(ms["f64"].rates),
        "native_calls": {k: ms[k].native_calls for k in err},
        "max_abs_vs_binary64": err, "max_analytic_quantization_bound": bound,
        "numeric_comparison_slack": 8e-15,
        "host_native_state_mismatches": 0,
    }


def stability():
    """Zero gain permanently freezes a mode. Check a sharp finite-horizon example."""
    dt = 0.125
    horizons = 4096
    rates, weights, ub = positive_grid(1e-6)
    gain = -np.expm1(-rates * dt)
    # Separate survival-function accuracy from coefficient quantization.
    sampled = []
    for u in np.geomspace(1e-6, 23.0, 2048):
        answer = math.exp(u * u) * math.erfc(u)
        approx = np.exp(-rates * (u * u)) @ weights
        sampled.append(float(abs(approx - answer)))
    _require(max(sampled) < ub, "survival function")
    answer = -np.expm1(-rates * dt * horizons) @ weights
    summaries = {}
    for name in ("q24", "q48"):
        m = ThetaMemory(1e-6, backend=name)
        frozen = np.rint(gain * m.scale) == 0
        for _ in range(horizons):
            result = float(m.step(1.0, dt))
        stationary_loss_floor = float(weights[frozen].sum())
        _require(abs(result - answer) <= m.error_bound + 2e-14, "constant drive bound")
        summaries[name] = {
            "zero_gain_modes": int(frozen.sum()),
            "asymptotic_unit_step_deficit_at_least": stationary_loss_floor,
            "finite_abs_error": float(abs(answer - result)),
            "finite_quantization_bound": m.error_bound,
        }
    _require(summaries["q24"]["zero_gain_modes"] > 0, "missing slow-mode control")
    _require(summaries["q48"]["zero_gain_modes"] == 0, "unexpected frozen Q48 gain")
    # A smaller dt makes even Q48 lose some modes. This is a limitation.
    tiny = 1e-5
    tiny_frozen = int(np.sum(np.rint(-np.expm1(-rates * tiny) * Q**2) == 0))
    _require(tiny_frozen > 0, "missing Q48 limitation")
    return {
        "rho": 1, "duration_per_step": dt, "unit_steps": horizons,
        "constant_drive_host_profiles": summaries,
        "f64_survival_sampled_max": max(sampled), "survival_real_bound": ub,
        "q48_smaller_duration": tiny, "q48_smaller_duration_frozen": tiny_frozen,
    }


def invalid_controls():
    m = ThetaMemory(backend="hia48")
    m.step([1.0, 0.1])
    count = m.native_calls
    rejected = 0
    state = m._state.copy()
    for x, dt in (([1.0], 1), ([1.1, 0.0], 1), ([-1, 0], 1), ([math.nan, 0], 1),
                  ([0, 1], math.inf), ([0, 1], -1), ([], 1), ([1j, 0], 1)):
        try:
            m.step(x, dt)
        except ValueError:
            rejected += 1
    _require(rejected == 8 and count == m.native_calls, "bad input reached native layer")
    _require(np.array_equal(state, m._state), "bad input changed the state")
    m.reset()
    _require(m.error_bound == 0 and float(m.step(0.0)) == 0.0, "reset")
    return {"pre_native_rejections": rejected, "reset_ok": True, "native_calls": m.native_calls}


if __name__ == "__main__":
    print(json.dumps({"elf_sha256": ELF_SHA, "arithmetic": arithmetic(), "stream": stream(),
                      "stability": stability(), "controls": invalid_controls()},
                     allow_nan=False, indent=2, sort_keys=True))
