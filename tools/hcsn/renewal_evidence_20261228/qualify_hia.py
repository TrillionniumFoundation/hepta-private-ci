"""Build two HIA programs, then replay stored heads and a seven-event trace."""
import ctypes as ct
from hashlib import sha256
import io
import json
from pathlib import Path
import platform
import tempfile

import numpy as np

if __package__:
    from .plasticity import NativeGate, Q, protected_target, repository_file
else:
    from plasticity import NativeGate, Q, protected_target, repository_file

HERE = Path(__file__).resolve().parent
TRACE = Path("research/hcsn_continuation_20261228/editing/results/pocket4_v1/results_0p1b")
PATCHES = Path("research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification")
PINS = {
    "0.1B": "b5d2516e73030d3a8f454286e9df489a9438baa53daf94c427aac48f2fe20ee9",
    "0.5B": "6c2938da78d8509275cbca3aa071a00e6d943cf5dd6dd13e1c2b7587bcd66eb0",
    "1B": "65a4bb91fc15e8acafa7eb75254e1a05788510d222265451b2efab194566b37d",
    "trace": "b9e39ec1c756cf35a447b5eaa840303c055d073986ef9bb31b2778b93d6a8aea",
    "head": "a9e1e870b29aa94048f65554cf92060b15b229ba95a20354945a3babd66d2098",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def stored(name, path):
    raw = repository_file(path).read_bytes()
    require(sha256(raw).hexdigest() == PINS[name], "fixture differs: " + name)
    with np.load(io.BytesIO(raw), allow_pickle=False) as f:
        return {k: f[k] for k in f.files}


def head(arrays, prefix):
    return np.column_stack([arrays[prefix + "weight"], arrays[prefix + "bias"]])


def build(directory):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    from hepta.hia_program_runtime import execute_program
    libraries, reports = {}, {}
    for name in ("q24_admission", "q24_dot"):
        source = (HERE / (name + ".hepta")).read_bytes()
        core = assemble_program(source)
        path = Path(directory) / (name + ".so")
        exports = ((name, 1 << 20),) if name == "q24_dot" else ()
        report = build_core(core, path, backend="native", kind="shared",
                            foreign_buffer_exports=exports)
        require(report["ok"] and sha256(path.read_bytes()).hexdigest() == report["artifact_sha256"],
                "artifact identity")
        reports[name] = {k: report[k] for k in ("profile", "target", "core_sha256",
                         "artifact_sha256", "artifact_bytes", "machine_text_bytes",
                         "object_sha256", "implementation_sha256", "exports")}
        reports[name]["source_sha256"] = sha256(source).hexdigest()
        libraries[name] = ct.CDLL(str(path))
        if name == "q24_admission":
            for c in (0, 1, Q // 2, Q - 1, Q):
                for risk in (0, Q // 3, Q):
                    oracle = execute_program(core, name, [c, risk])["result"]
                    require(oracle == c * (Q - risk) // Q, "Core interpreter")
            reports[name]["interpreter_cases"] = 15
    return libraries, reports


class CompiledGate(NativeGate):
    """The new HIA scalar cap and signed dot execute here. Increments use Q24 lerp."""
    def __init__(self, libraries):
        super().__init__()
        self._admit = libraries["q24_admission"].q24_admission
        self._admit.argtypes, self._admit.restype = (ct.c_uint64, ct.c_uint64), ct.c_uint64
        self._dot = libraries["q24_dot"].q24_dot
        self._dot.argtypes = (ct.c_void_p, ct.c_uint64, ct.c_void_p, ct.c_uint64)
        self._dot.restype = ct.c_uint64
        self.dot_calls = 0

    def cap(self, confidence, risk):
        if any(type(v) is not int or not 0 <= v <= Q for v in (confidence, risk)):
            raise ValueError("Q24 cap inputs")
        self.native_calls += 1
        return self._admit(confidence, risk)

    def dot(self, x, w):
        require(x.ndim == w.ndim == 1 and x.shape == w.shape and 0 < x.size <= 65536,
                "invalid shape")
        pairs = np.column_stack((x, w)).astype(np.float64)
        require(np.isfinite(pairs).all() and np.abs(pairs).max() <= 1024, "input box")
        words = np.rint(pairs * Q).astype("<i8")
        products = [int(u) * int(v) for u, v in words]
        require(sum(map(abs, products)) < (1 << 63), "signed Q48 energy out of range")
        out = np.zeros(1, dtype="<i8")
        status = self._dot(words.ctypes.data, words.nbytes, out.ctypes.data, out.nbytes)
        self.dot_calls += 1
        require(status == 0 and int(out[0]) == sum(products), "native Q48 mismatch")
        return int(out[0]) / Q**2


def qualify():
    with tempfile.TemporaryDirectory(prefix="hia-head-build-") as tmp:
        libraries, reports = build(tmp)
        gate = CompiledGate(libraries)
        rng = np.random.default_rng(6122801)
        for c, r in rng.integers(0, Q+1, size=(1024, 2)).tolist() + [(0, 0), (Q, 0), (Q, Q)]:
            require(gate.cap(c, r) == c * (Q - r) // Q, "native admission mismatch")
        for x, w in ((np.ones(64)*1024, np.ones(64)*1024),
                     (np.asarray([np.nan]), np.ones(1)), (np.ones(3), np.ones(2))):
            try:
                gate.dot(x, w)
            except ValueError:
                continue
            raise ValueError("invalid dot accepted")
        require(gate.dot_calls == 0, "invalid input reached native")
        scales = {}
        for name in ("0.1B", "0.5B", "1B"):
            data = stored(name, PATCHES / (name + "_cuda_artifacts") / "head_edit.npz")
            old, new = head(data, "old_"), head(data, "")
            t = gate.cap(3 * Q // 4, Q // 4)
            mixed = gate.mix(old, new, t)
            oracle = old.astype(float) + (t/Q) * (new.astype(float) - old)
            error = float(np.max(np.abs(mixed - oracle)))
            require(error < 1e-7, "interpolation")
            # Generated numerical keys test the native head width only.
            # The seven recorded HCSN hidden states are tested separately.
            probes = rng.uniform(-1, 1, size=(8, mixed.shape[1]))
            probes[:, -1] = 1
            residual = max(abs(gate.dot(x, w) - x @ w) for x in probes for w in mixed)
            require(residual < 1e-5, "head error")
            scales[name] = dict(shape=list(old.shape), generated_keys=len(probes),
                                max_weight_error=error, q24_readout_max_error=float(residual),
                                changed_coefficients=int(np.count_nonzero(mixed != old)))
        trace = stored("trace", TRACE / "baseline/BASELINE.npz")
        fixture = stored("head", TRACE / "adopt/race_1/head_edit.npz")
        hidden = np.column_stack((trace["hidden"][0], np.ones(7)))
        old, patch = head(fixture, "old_")[:1], head(fixture, "")[:1]
        reference = hidden @ old.T
        require(np.max(np.abs(reference[:, 0] - trace["head.ACT"][0, :, 0])) < 1e-6,
                "stored head and trace disagree")
        # Keep two anchors and recruit two additional states. Withhold 5,6
        # for diagnostics only. All events are from the same recorded trace.
        replay = {}
        for name, protected in (("original", [0, 1]), ("expanded", [0, 1, 2, 4])):
            x = hidden[[3]]
            goal = reference[[3]] + 1/32
            p = hidden[protected]
            proposal = patch if name == "original" else protected_target(old, x, goal, p)
            w, row = gate.edit(old, proposal, x, goal, p, penalty=1, risk=Q//4)
            require(row["accepted"] and row["fraction_q24"] == 3*Q//4, "line control")
            shift = (hidden @ (w.astype(float) - old).T)[:, 0]
            native = np.asarray([gate.dot(h, w[0]) - gate.dot(h, old[0]) for h in hidden])
            require(float(np.max(np.abs(native - shift))) <= 1e-5, "native replay")
            replay[name] = dict(control=row, protected=protected, shifts=shift.tolist(),
                                native_shifts=native.tolist(),
                                untouched_diagnostic_max=float(np.max(np.abs(shift[[5, 6]]))),
                                native_protected_max=float(np.max(np.abs(native[protected]))))
        base, keep, sequence = old, [0, 1], []
        for i, direction in ((3, 1/32), (2, -1/64), (4, 1/128)):
            x = hidden[[i]]
            p = hidden[keep]
            goal = x @ base.T + direction
            proposal = protected_target(base, x, goal, p)
            w, row = gate.edit(base, proposal, x, goal, p, confidence=3*Q//4)
            require(row["accepted"] and row["max_protected_shift"] < 1e-6,
                    "sequential retention")
            change = np.array([gate.dot(h, w[0]) - gate.dot(h, base[0]) for h in hidden])
            require(np.abs(change[keep]).max() <= 1e-5, "native retention")
            sequence.append(dict(index=i, target_increment=direction,
                                 native_increment=float(change[i]),
                                 native_previous_max=float(np.abs(change[keep]).max()),
                                 control=row))
            base = w
            keep.append(i)
        final_native = [gate.dot(h, base[0]) - gate.dot(h, old[0]) for h in hidden]
        return dict(scope="CPU head arithmetic and a stored seven-event trace only",
                    python=platform.python_version(), numpy=np.__version__,
                    builds=reports, fixtures=PINS, cap_cases=1027, dot_invalid_rejected=3,
                    head_probes=scales, replay=replay, sequence=sequence,
                    sequence_total_shifts=final_native, exact_integer_dot_checks=gate.dot_calls,
                    admission_and_lerp_calls=gate.native_calls)


if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2, allow_nan=False))
