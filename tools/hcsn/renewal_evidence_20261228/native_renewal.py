"""Full-width HIA renewal and readout, with NumPy linear maps and coefficients."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np

from tools.hcsn.renewal_evidence_20261228 import runtime, evaluate
from tools.hcsn.renewal_evidence_20261228.qualify_hia import build, CompiledGate, Q, require

LIMIT = 122 * Q // 125
EXTENT = 1 << 20


class NativeRenewal:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name("q24_renewal.hepta").read_bytes()
        core = assemble_program(source)
        path = Path(directory) / "q24_renewal.so"
        report = build_core(core, path, backend="native", kind="shared",
                            foreign_buffer_exports=(("q24_renewal", EXTENT),))
        require(report["ok"] and sha256(path.read_bytes()).hexdigest() == report["artifact_sha256"],
                "renewal ELF identity")
        self.report = {k: report[k] for k in ("profile", "target", "core_sha256",
                       "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                       "object_sha256", "implementation_sha256", "exports")}
        self.report["source_sha256"] = sha256(source).hexdigest()
        self.library = ct.CDLL(str(path))
        self._step = self.library.q24_renewal
        self._step.argtypes = (ct.c_void_p, ct.c_uint64, ct.c_void_p, ct.c_uint64)
        self._step.restype = ct.c_uint64
        self.steps = self.lanes = 0

    def step(self, words):
        require(words.dtype == np.dtype("<u8") and words.flags.c_contiguous
                and words.ndim == 2 and words.shape[1] == 7 and 0 < words.nbytes <= EXTENT
                and np.max(words) <= Q, "invalid Q24 lanes")
        b, a, db, g, rb, da, ra = words.T
        require(np.max(db+g) <= LIMIT and np.max(da) <= LIMIT and
                np.max(db+g+rb) <= Q and np.max(da+ra) <= Q, "inadmissible coefficients")
        out = np.empty((len(words), 2), dtype="<u8")
        status = self._step(words.ctypes.data, words.nbytes, out.ctypes.data, out.nbytes)
        self.steps += 1
        self.lanes += len(words)
        # Independent integer arithmetic is bounded by Q**2 + Q/2, below 2**49.
        ref_b = (b*db + a*g + rb*Q + Q//2) // Q
        ref_a = (a*da + ra*Q + Q//2) // Q
        require(status == 0 and np.array_equal(out[:, 0], ref_b)
                and np.array_equal(out[:, 1], ref_a), "native renewal mismatch")
        return out

    def scan(self, drive, clock):
        require(drive.shape == clock.shape and drive.ndim == 3 and drive.shape[0] == 1
                and min(drive.shape) > 0, "one positive-length sequence required")
        coeff = np.stack(runtime.coefficients(drive, clock), axis=-1)[0].astype(np.float64)
        require(np.isfinite(coeff).all() and coeff.min() >= 0 and coeff.max() <= 1,
                "coefficient range")
        packed = np.floor(coeff*Q).astype("<u8")
        words = np.full((drive.shape[2], 7), Q//2, dtype="<u8")
        history = np.empty_like(drive)
        for tick, values in enumerate(packed):
            words[:, 2:] = values
            words[:, :2] = self.step(words)
            history[0, tick] = words[:, 0] / Q
        terminal = tuple(words[None, :, j].astype(np.float32) / np.float32(Q) for j in (0, 1))
        return 6*(history-.375), terminal


def compare(path, inputs, kernel, gate):
    previous = kernel.steps, kernel.lanes, gate.dot_calls
    with runtime.Reader(path) as model:
        hidden, expected, end = model.forward(inputs)
        model.used.clear()
        h = runtime.linear(inputs, *model.pair("input_projection"))
        state_error = 0.0
        for i in range(model.cfg.layers):
            prefix = f"blocks.{i}."
            z = h/np.sqrt((h*h).mean(axis=-1, keepdims=True)+model.cfg.rms_eps)
            drive = runtime.linear(z, *model.pair(prefix+"drive"))
            clock = runtime.linear(z, *model.pair(prefix+"time"))
            activation = runtime.linear(z, *model.pair(prefix+"gate"))
            boundary, state = kernel.scan(drive, clock)
            state_error = max(state_error, *(float(abs(a-b).max()) for a, b in zip(state, end[i])))
            mixed = boundary/(1+np.exp(-activation))
            h += model.cfg.effective_residual_scale * runtime.linear(mixed, *model.pair(prefix+"out"))
        outputs = {}
        errors = {}
        for name in runtime.FAMILIES:
            weight, bias = model.pair("heads."+name)
            w = np.column_stack((weight, bias))
            outputs[name] = np.array([[gate.dot(np.append(x, 1.), row)
                                       for row in w] for x in h[0]])[None, :, :]
            errors[name] = float(abs(outputs[name] - expected[name]).max())
        require(model.used == set(model.tensors), "partial candidate model")
        hidden_error = float(abs(hidden-h).max())
        require(max(state_error, hidden_error, *errors.values()) < 2e-5, "float replay tolerance")
        allowed = inputs[:, :, 12:16].astype(bool)

        def decide(scores):
            vetoed = np.where(allowed, scores, -np.inf)
            return np.argmax(np.column_stack((np.zeros(scores.shape[1]), vetoed[0])), axis=1)

        actions = decide(outputs["ACT"])
        require(np.array_equal(actions, decide(expected["ACT"])), "host action mismatch")
        counts = kernel.steps - previous[0], kernel.lanes - previous[1], gate.dot_calls - previous[2]
        require(counts == (model.cfg.layers * 8, model.cfg.width * model.cfg.layers * 8, 224),
                "native coverage")
        return dict(preset=model.size, parent=model.identity, width=model.cfg.width,
                    layers=model.cfg.layers, tensor_count=len(model.used),
                    native_step_calls=counts[0], exact_integer_state_pairs=counts[1],
                    exact_integer_dot_checks=counts[2], terminal_state_max_abs=state_error,
                    hidden_max_abs=hidden_error, head_max_abs=errors, action_ids=actions.tolist())


def control_checks(kernel):
    valid = np.array([[Q, Q, LIMIT, 0, Q-LIMIT, LIMIT, Q-LIMIT],
                      [0, 0, 0, 0, 0, 0, 0],
                      [0, Q, 0, LIMIT, 0, 0, 0]], dtype="<u8")
    require(kernel.step(valid).tolist() == [[Q, Q], [0, 0], [LIMIT, 0]], "edge lanes")
    for col in range(7):
        invalid = valid.copy()
        invalid[0, col] += 1
        try:
            kernel.step(invalid)
        except ValueError:
            continue
        raise ValueError("invalid lane admitted")
    require(kernel.steps == 1, "invalid inputs reached native code")


def qualify(models, sizes):
    x = evaluate.scenarios()[1][-1:, :8].copy()
    require(x.shape == (1, 8, 32), "event shape")
    with tempfile.TemporaryDirectory(prefix="hia-renewal-") as tmp:
        libraries, builds = build(tmp)
        gate = CompiledGate(libraries)
        kernel = NativeRenewal(tmp)
        control_checks(kernel)
        builds["q24_renewal"] = kernel.report
        return dict(scope="One synthetic 8-event sequence per size. HIA recurrence and heads. "
                          "CPU NumPy dense matrices, channels, coefficient preparation, RMS and gates.",
                    sequence="evaluate.scenarios()[1][-1:, :8]", x_sha256=sha256(x.tobytes()).hexdigest(),
                    sources={p.name: sha256(p.read_bytes()).hexdigest() for p in
                             (Path(__file__), Path(runtime.__file__), Path(evaluate.__file__))},
                    builds=builds, maxima_tolerance=2e-5, valid_edge_lanes=3, invalid_rejected=7,
                    sizes=[compare(models / size, x, kernel, gate) for size in sizes])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("sizes", nargs="+", choices=("smoke", "0.1B", "0.5B", "1B"))
    args = parser.parse_args()
    print(json.dumps(qualify(args.models, args.sizes), indent=2, allow_nan=False))
