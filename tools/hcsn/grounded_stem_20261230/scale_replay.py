"""Three-scale, CPU-only direct assignment and a local delayed-cue edit.

Run from the repository root with OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m tools.hcsn.grounded_stem_20261230.scale_replay > scale_results.json
Use --smoke for the 2x64 test. Pass --export NEW_DIR to retain all weights.
Requires NumPy. No calls to Torch, GPUs, gradients or optimizers.
"""

import argparse
import base64
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve()
HCSN = HERE.parents[1]
STEM = HCSN / "direct_stem_20261227"
PINS = {
    "direct_stem_20261227/__init__.py": "ca75a155f355a7ec3ac6484fc2621089d977007d71f94a23adba49c063a48eeb",
    "direct_stem_20261227/upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "direct_stem_20261227/upstream/model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    "foundation_20261227/artifacts.py": "9cbe03abfb79acf7a00991c7f9b1f867bd08253b2aa647bd81bb50b2fd44b57f",
}
PROGRAM = "direct_stem_20261227/program.py"
LEGACY = "3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562"
CURRENT = "5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081"
PROFILES = "5b43bbe8785e649ae18f1d6cd159436fcb3c3e4af18d574c8d439d58055c53ff"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_gate(root):
    compiler = digest((root / PROGRAM).read_bytes())
    require(compiler in (LEGACY, CURRENT), "unrecognized compiler")
    pins = {**PINS, PROGRAM: compiler}
    if compiler == CURRENT:
        pins["direct_stem_20261227/source_profiles.py"] = PROFILES
    for name, expected in pins.items():
        require(digest((root / name).read_bytes()) == expected, "source changed " + name)
    return pins


def program_for(preset):
    """Use a distinct profile for the otherwise mismatched historical tree.

    The F32 assignment method is shared by both pinned upstream revisions.
    The old constructor couples the compiler to the old recurrence. Here we
    only reuse its arithmetic and spec enumeration, after checking the entire
    known file combination above. Never write a v1 upstream manifest.
    """
    pins = source_gate(HCSN)
    from ..direct_stem_20261227 import program as p

    require(Path(p.__file__).resolve() == HCSN / PROGRAM, "wrong module")
    if pins[PROGRAM] == CURRENT:
        return p.DirectProgram(preset)

    class Assignment:
        fill = p.DirectProgram.fill

        def __init__(self):
            self.config = p.config_for(preset)
            self.specs = p.tensor_specs(self.config)
            d = self.config.width
            self.basis = p.dct_basis(d)
            self.head_weights = {
                name: (8.0 / math.sqrt(d)) * (p.probe_matrix(name) @ self.basis[:, :32].T)
                for name in p.FAMILIES
            }

    return Assignment()


def assigned(program, report, export):
    """Stream every F32 tensor once. Optionally retain raw arrays as .npy."""
    n = nonzero = ntensors = 0
    h = hashlib.sha256()
    for spec in program.specs:
        w = np.empty(spec.numel, dtype="<f4")
        for start in range(0, spec.numel, 262144):
            dst = w[start : start + 262144]
            dst[:] = program.fill(spec, start, dst.size)
        require(np.isfinite(w).all(), "nonfinite weight")
        nonzero += int(np.count_nonzero(w))
        n += w.size
        ntensors += 1
        h.update(w)
        w = w.reshape(spec.shape)
        if export:
            np.save(export / (spec.name + ".npy"), w, allow_pickle=False)
        yield spec.name, w
    report.update(
        parameters=n,
        nonzero_parameters=nonzero,
        tensor_count=ntensors,
        parameter_bytes=4 * n,
        ordered_f32_sha256=h.hexdigest(),
    )


def rates(drive):
    # Exact rational constants from upstream._constants.
    d1 = Fraction(5, 9)
    d2 = (1 + 4 * d1) / 9
    s = Fraction(2, 3)
    r = (3 * d2 - s * d1) / (3 - s)
    j, k = 2 * (d2 - r), 1 + 2 * (1 - d2)
    w = 3 * j / 5
    u = (j + 6 * w) / 5
    b = (k / 2 + u - w) / 3
    a = k / 4 - b - u
    x = 0.825 - drive
    y = np.maximum(0, x)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = gap**2 * (float(a / b) * (2 + z) + float(u / b) * (3 + 2 * z + z * z))
    call += float(w / b) * (y * z**4 - gap)
    put = (1 + 3 * y) * np.exp(-3 * y)
    hit = np.where(x >= 0, (0.625 + 0.5 * y) * z * z,
                   1 - 0.375 * np.exp(2 * np.minimum(x, 0)))
    return tuple(q.clip(0, 1) for q in (call, put, hit))


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def flow(drive, clock):
    """Independent NumPy integration of the triangular two-state dynamics."""
    call, put, hit = rates(drive)
    dt = 0.05 + 0.95 * sigmoid(clock)
    lam = 0.5 + hit
    eq = 0.5 / lam
    steady = (3 * call + 9 * put + 4 * eq * hit) / 16
    db, da = np.exp(-0.75 * dt), np.exp(-lam * dt)
    gap = (lam - 0.75) * dt
    # Here |gap| <= 0.75. The divided difference is well-conditioned via expm1.
    ratio = np.divide(-np.expm1(-gap), gap, out=np.ones_like(gap), where=gap != 0)
    g = 0.1875 * hit * dt * db * ratio
    rb = -np.expm1(-0.75 * dt) * steady - g * eq
    ra = -np.expm1(-lam * dt) * eq
    b = a = 0.5
    values = []
    for i in range(drive.shape[1]):
        b, a = db[:, i] * b + g[:, i] * a + rb[:, i], da[:, i] * a + ra[:, i]
        require(np.all((b >= 0) & (b <= 1) & (a >= 0) & (a <= 1)), "state domain")
        values.append(b)
    return np.stack(values, axis=1)


def numerical_check():
    # Compare against independent RK4 stepping with the same channel definition.
    d = np.linspace(-3, 3, 105, dtype=np.float64).reshape(5, 7, 3)
    c = np.cos(3 * d)
    ref = flow(d, c)
    call, put, hit = rates(d)
    b = a = 0.5
    maximum = 0.0
    for i in range(7):
        h = hit[:, i]
        forcing = (3 * call[:, i] + 9 * put[:, i]) / 16
        dt = (0.05 + 0.95 * sigmoid(c[:, i])) / 128

        def slope(x, y):
            return 0.75 * (forcing + h * y / 4 - x), 0.5 - (0.5 + h) * y

        for _ in range(128):
            u, v = slope(b, a)
            u2, v2 = slope(b + dt * u / 2, a + dt * v / 2)
            u3, v3 = slope(b + dt * u2 / 2, a + dt * v2 / 2)
            u4, v4 = slope(b + dt * u3, a + dt * v3)
            b = b + dt * (u + 2 * u2 + 2 * u3 + u4) / 6
            a = a + dt * (v + 2 * v2 + 2 * v3 + v4) / 6
        maximum = max(maximum, float(np.max(abs(b - ref[:, i]))))
    require(maximum < 1e-9, "flow disagreement")
    return maximum


def sequence(cue, lag, nuisance):
    # A typed cue is written once, then delayed. All final query events coincide.
    x = np.zeros((7, 32), dtype="<f4")
    x[:, 1] = 1
    x[-1 - lag, 0] = cue
    x[-1, 31] = 1
    for t in range(6):
        for channel, amplitude in nuisance.items():
            x[t, channel] = amplitude * math.cos((t + 1) * channel)
    return x


def data():
    # Two signed write templates. Additional anchoring inputs carry no cue.
    writes = [sequence(v, 3, {}) for v in (-1, 1)]
    anchors = [sequence(0, 1, {})] + [
        sequence(0, 1, {k: v}) for k in (2, 3, 4) for v in (-0.5, 0.5)
    ]
    held = []
    for tag, nuisance in [
        ("clean", {}),
        ("mixture", {2: 0.3, 3: -0.45, 4: 0.2}),
        ("unanchored", {7: 0.5, 9: -0.5}),
    ]:
        for lag in (1, 2, 4, 6):
            for amplitude in (0.25, 0.75):
                for sign in (-1, 1):
                    held.append((tag, sign, sequence(sign * amplitude, lag, nuisance)))
    for k in range(10, 18):
        held.append(("absent", 0, sequence(0, 1, {k: 0.5})))
    matrix = np.stack(writes + anchors + [x for _, _, x in held])
    require(len({row.tobytes() for row in matrix}) == len(matrix), "overlap")
    require((matrix[:, -1] == matrix[0, -1]).all(), "different terminal queries")
    return matrix, len(anchors), held


def evaluate(program, report, export):
    x, nanchor, held = data()
    stream = iter(assigned(program, report, export))

    def pair(name):
        wn, w = next(stream)
        bn, bias = next(stream)
        require((wn, bn) == (name + ".weight", name + ".bias"), "manifest order")
        return w, bias

    proj, bias = pair("input_projection")
    z = x @ proj.T + bias
    static = z[:, -1].copy()
    for layer in range(program.config.layers):
        f = z / np.sqrt((z * z).mean(axis=-1, keepdims=True) + 1e-6)

        def linear(name, data):
            w, b = pair(f"blocks.{layer}.{name}")
            return (data.reshape(-1, w.shape[1]) @ w.T + b).reshape(data.shape)

        b = flow(linear("drive", f), linear("time", f))
        mix = 6 * (b - 0.375) * sigmoid(linear("gate", f))
        z += linear("out", mix) * program.config.effective_residual_scale
    require(z.dtype == np.float32 and np.isfinite(z).all(), "invalid latent")
    hidden = z[:, -1].copy()
    heads = {name: pair("heads." + name) for name in program.config.heads}
    require(next(stream, None) is None, "unused manifest tensors")
    before = {k: hidden @ w.T + b for k, (w, b) in heads.items()}
    oldw, oldb = heads["ACT"]
    original = oldw[0].copy(), oldb[0].copy()
    reset = np.repeat(hidden[2:3], len(hidden), axis=0)
    # The zero-cue, zero-nuisance history is the exact erased-input control.
    # The no-body control uses just the projected final event.
    low, high = hidden[:2].astype(np.float64)
    neutral = hidden[2 : 2 + nanchor].astype(np.float64)
    start = 2 + nanchor
    report["signed_template_l2"] = float(np.linalg.norm(high - low))
    report["heldout"] = {}

    def stats(scores):
        answer = np.where(scores > 0.20, 1, np.where(scores < -0.20, -1, 0))
        result = {}
        for tag in ("clean", "mixture", "unanchored", "absent"):
            indices = [i for i, (group, _, _) in enumerate(held) if group == tag]
            result[tag] = dict(
                correct=sum(int(answer[i] == held[i][1]) for i in indices),
                total=len(indices),
                abstentions=int((answer[indices] == 0).sum()),
            )
        return result

    report["heldout"]["unedited_ACT0"] = stats(before["ACT"][start:, 0])
    # One signed trit suffices for a task-specific streaming controller.
    report["heldout"]["trit_controller"] = stats(np.sign(x[start:, :, 0].sum(axis=1)))
    for name, anchors in [("matched", np.empty((0, len(low)))),
                          ("projected", neutral - neutral[0])]:
        center = (high + low) / 2
        v = (high - low) / 2
        if len(anchors):
            # Remove the midpoint and neutral nuisance directions. No held inputs.
            q = np.vstack([anchors[1:], neutral[0] - center])
            _, s, vt = np.linalg.svd(q, full_matrices=False)
            basis = vt[s > s[0] * 1e-8]
            p = v - (v @ basis.T) @ basis
        else:
            p = v
        require(np.dot(v, p) > 1e-16, "no admissible edit direction")
        row = p / np.dot(v, p)
        oldw[0], oldb[0] = row, -center @ row
        if export:
            np.save(export / (name + ".ACT0.npy"),
                    np.r_[oldw[0], oldb[0]].astype("<f4"), allow_pickle=False)
        after = {k: hidden @ w.T + b for k, (w, b) in heads.items()}
        for k in after:
            cut = int(k == "ACT")
            require(before[k][:, cut:].tobytes() == after[k][:, cut:].tobytes(),
                    "unrelated output changed")
        score = after["ACT"][:, 0]
        require(abs(score[0] + 1) < 0.01 and abs(score[1] - 1) < 0.01,
                "template roundoff")
        report["heldout"][name] = stats(score[start:])
        patch = np.r_[oldw[0], oldb[0]].astype("<f4").tobytes()
        report[name] = {
            "ACT0_weight_then_bias_f32le_b64": base64.b64encode(patch).decode(),
            "row_plus_bias_sha256": digest(patch),
            "l2_row": float(np.linalg.norm(row)),
            "neutral_max_abs": float(np.max(abs(score[2:start]))),
            "score_on_written_pair": score[:2].tolist(),
            "erased_history": stats((reset @ oldw.T + oldb)[start:, 0]),
            "no_body": stats((static @ oldw.T + oldb)[start:, 0]),
        }
        # Delete the replacement and verify the original output bytes.
        oldw[0], oldb[0] = original
        require((hidden @ oldw.T + oldb).tobytes() == before["ACT"].tobytes(), "rollback")
    report["unchanged_other_head_coordinates"] = 27
    report["verified_rollback_count"] = 2
    report["sequences"] = len(x)
    report["steps_per_sequence"] = x.shape[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    result = dict(
        profile="numpy_direct_renewal_triangular_v1",
        source_pins=source_gate(HCSN),
        script_sha256=digest(HERE.read_bytes()),
        numpy=np.__version__,
        rk4_max_abs=numerical_check(),
        scales={},
    )
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
    for scale in (("smoke",) if args.smoke else ("0.1B", "0.5B", "1B")):
        folder = args.export / scale if args.export else None
        if folder:
            folder.mkdir()
        then = time.perf_counter()
        program = program_for(scale)
        report = dict(width=program.config.width, layers=program.config.layers)
        evaluate(program, report, folder)
        report["wall_seconds"] = time.perf_counter() - then
        result["scales"][scale] = report
        print(scale, report["parameters"], report["heldout"], file=sys.stderr)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
