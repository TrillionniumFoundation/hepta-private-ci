"""HIA v9 Q24 affine blocks, recurrent states and all heads on a full checkpoint."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.renewal_evidence_20261228 import runtime, evaluate, native_renewal
from tools.hcsn.renewal_evidence_20261228.qualify_hia import Q, require


EXTENT = 1 << 20
TOLERANCE = 1e-4


def quantize(values):
    if values.dtype not in (np.float32, np.float64) or not values.size:
        raise ValueError("finite nonempty float array required")
    # Conversion by a power of two is exact within this source range.
    peak = float(np.max(np.abs(values)))
    require(peak <= 1024, "unsupported Q24 input")
    return np.rint(values * np.float32(Q)).astype("<i8", order="C")


class NativeAffine:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q24_gemv.hepta").read_bytes()
        core = assemble_program(source)
        path = Path(directory) / "q24_gemv.so"
        report = build_core(core, path, backend="native", kind="shared",
                            foreign_buffer_exports=(("q24_gemv", EXTENT),))
        require(report["ok"] and sha256(path.read_bytes()).hexdigest() == report["artifact_sha256"],
                "affine ELF identity")
        self.report = {k: report[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.library = ct.CDLL(str(path))
        self._affine = self.library.q24_gemv
        self._affine.argtypes = (ct.c_void_p, ct.c_uint64)*3
        self._affine.restype = ct.c_uint64
        self.reset()

    def reset(self):
        self.calls = self.rows = self.macs = self.once = self.largest_bound = 0

    def linear(self, x, w, b):
        require(x.ndim == 3 and min(x.shape) > 0 and w.ndim == 2 and len(w) > 0
                and b.shape == (len(w),) and x.shape[-1] == w.shape[1], "affine shape")
        n = w.shape[1]
        block = EXTENT // (8*(n+1))
        require(block > 0, "one matrix row exceeds HIA extent")
        vectors = quantize(x.reshape(-1, n))
        biases = quantize(b)
        x_bound = int(np.abs(vectors).max())
        output = np.empty((len(vectors), len(w)), dtype=np.float32)
        for start in range(0, len(w), block):
            section = slice(start, min(start+block, len(w)))
            data = quantize(w[section])
            bias = biases[section]
            # Python integers bound every product and every partial sum.
            upper = x_bound * n * int(np.abs(data).max()) + Q * int(np.abs(bias).max())
            require(upper < 1 << 63, "Q48 overflow bound")
            self.largest_bound = max(self.largest_bound, upper)
            packed = np.column_stack((bias, data))
            require(packed.flags.c_contiguous and packed.nbytes <= EXTENT, "packing")
            result = np.empty(len(data), dtype="<i8")
            for t, v in enumerate(vectors):
                status = self._affine(packed.ctypes.data, packed.nbytes, v.ctypes.data,
                                      v.nbytes, result.ctypes.data, result.nbytes)
                # Reference is an independent bounded signed NumPy dot and
                # bias addition, with no Python loop over matrix elements.
                oracle = data @ v + bias * Q
                require(status == 0 and np.array_equal(result, oracle), "Q48 row mismatch")
                output[t, section] = result.astype(np.float64) / (Q**2)
                self.calls += 1
                self.rows += len(data)
                self.macs += len(data) * n
            self.once += packed.size
        return output.reshape(*x.shape[:-1], len(w))


def edge_tests(affine):
    rng = np.random.default_rng(42812)
    x = rng.integers(-4, 5, (1, 2, 257)).astype(np.float32) / 4
    w = rng.integers(-4, 5, (511, 257)).astype(np.float32) / 8
    b = rng.integers(-4, 5, 511).astype(np.float32) / 4
    expected = runtime.linear(x, w, b)
    require(np.array_equal(affine.linear(x, w, b), expected), "odd width, block tail and bias")
    require(affine.calls == 4, "expected two blocks for each input")
    for args in ((x, w[0], b), (x, w, b[:-1]), (x, w*np.nan, b), (x, w*np.inf, b),
                 (np.full_like(x, 1024), np.full_like(w, 1024), b)):
        try:
            affine.linear(*args)
        except ValueError:
            continue
        raise ValueError("invalid input admitted")
    require(affine.calls == 4, "invalid input reached native")
    affine.reset()


def compare(path, inputs, gemv, renewal):
    gemv.reset()
    start = perf_counter()
    with runtime.Reader(path) as model:
        loaded = perf_counter()
        hidden, expected, end = model.forward(inputs)
        model.used.clear()
        candidate_start = perf_counter()
        steps, lanes = renewal.steps, renewal.lanes
        local_errors = {}
        role_rows = {}

        def linear(value, name, site):
            w, b = model.pair(name)
            actual = gemv.linear(value, w, b)
            diagnostic = runtime.linear(value, w, b)
            error = float(np.max(abs(actual-diagnostic)))
            require(error < TOLERANCE, "affine local error: " + name)
            local_errors[site] = max(local_errors.get(site, 0.), error)
            role_rows[site] = role_rows.get(site, 0) + actual.size
            return actual

        h = linear(inputs, "input_projection", "input")
        state_error = 0.
        for layer in range(model.cfg.layers):
            prefix = f"blocks.{layer}."
            z = h / np.sqrt((h*h).mean(axis=-1, keepdims=True) + model.cfg.rms_eps)
            drive = linear(z, prefix+"drive", "drive")
            clock = linear(z, prefix+"time", "time")
            gate = linear(z, prefix+"gate", "gate")
            boundary, state = renewal.scan(drive, clock)
            state_error = max(state_error, *(float(abs(a-b).max()) for a,b in zip(state,end[layer])))
            mixed = boundary / (1+np.exp(-gate))
            h += model.cfg.effective_residual_scale * linear(mixed, prefix+"out", "out")
        outputs = {k: linear(h, "heads."+k, k) for k in runtime.FAMILIES}
        elapsed = perf_counter() - candidate_start
        errors = {k: float(np.max(abs(value-expected[k]))) for k, value in outputs.items()}
        hidden_error = float(np.max(abs(h-hidden)))
        require(max(state_error, hidden_error, *errors.values()) < TOLERANCE, "trajectory error")
        n = inputs.shape[1]
        require(model.used == set(model.tensors) and gemv.once == model.manifest["counts"]["parameter_scalars"]
                and gemv.rows == sum(role_rows.values()) and gemv.macs+gemv.rows == n*gemv.once
                and renewal.steps-steps == n*model.cfg.layers
                and renewal.lanes-lanes == n*model.cfg.layers*model.cfg.width, "coverage")
        allowed = inputs[:, :, 12:16].astype(bool)

        def choose(scores):
            safe = np.where(allowed, scores, -np.inf)
            return np.argmax(np.column_stack((np.zeros(n), safe[0])), axis=1)

        actions = choose(outputs["ACT"])
        require(np.array_equal(actions, choose(expected["ACT"])), "action mismatch")
        return dict(preset=model.size, parent=model.identity, width=model.cfg.width,
                    layers=model.cfg.layers, tensors=len(model.used), coefficients=gemv.once,
                    native_affine_blocks=gemv.calls, native_weight_products=gemv.macs,
                    exact_q48_rows_including_bias=gemv.rows, by_site=role_rows,
                    largest_q48_bound=gemv.largest_bound, native_renewal_steps=renewal.steps-steps,
                    exact_q24_state_pairs=renewal.lanes-lanes, local_max_abs=local_errors,
                    terminal_state_max_abs=state_error, hidden_max_abs=hidden_error,
                    head_max_abs=errors, actions=actions.tolist(),
                    verified_load_seconds=loaded-start, baseline_seconds=candidate_start-loaded,
                    candidate_with_checks_seconds=elapsed)


def qualify(models, sizes):
    x = evaluate.scenarios()[1][-1:, :2].copy()
    require(x.shape == (1, 2, 32), "event shape")
    with tempfile.TemporaryDirectory(prefix="hia-dense-") as tmp:
        gemv = NativeAffine(tmp)
        renewal = native_renewal.NativeRenewal(tmp)
        with np.errstate(invalid="ignore"):
            edge_tests(gemv)
        hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in (
            Path(__file__), Path(runtime.__file__), Path(evaluate.__file__),
            Path(native_renewal.__file__))}
        return dict(scope="Two synthetic events per model, CPU HIA Q24 dense, bias, "
                    "recurrence and readout. NumPy normalization, physical channels, "
                    "nonlinearities, residuals, layout and independent checks.",
                    sequence="evaluate.scenarios()[1][-1:, :2]", x_sha256=sha256(x.tobytes()).hexdigest(),
                    numpy=np.__version__, sources=hashes, tolerance=TOLERANCE,
                    builds={"q24_gemv":gemv.report, "q24_renewal":renewal.report},
                    valid_control_rows=1022, invalid_rejected=5,
                    sizes=[compare(models / size, x, gemv, renewal) for size in sizes])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("sizes", nargs="+", choices=("smoke", "0.1B", "0.5B", "1B"))
    args = parser.parse_args()
    print(json.dumps(qualify(args.models, args.sizes), indent=2, allow_nan=False))
