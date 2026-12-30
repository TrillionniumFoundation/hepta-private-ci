"""Full-width run with an analog refresh inserted after the first residual.

The only numerical signal available to the refresh operator comes from that
actual residual. All subsequent dense layers execute with their physical row
edits. External reset/revoke controls are separate from the observation.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import causal_pairs as panels
from . import physical_stream as parent
from . import refresh
from . import scale_replay as r
from .scale_visit import SCALES


def construct(p, w):
    """Produce sparse physical row replacements over the signed child."""
    cfg = p.config
    patch = {}
    for layer in range(1, cfg.layers):
        for site, bias in (("drive", 1.825), ("time", math.log(0.15 / 0.8)), ("gate", -10)):
            key = f"blocks.{layer}.{site}"
            rows = np.zeros((2, cfg.width), dtype="<f4")
            if site == "gate":
                rows[:, -1] = [128, -128]
            patch[key + ".weight"] = rows
            patch[key + ".bias"] = np.full(2, bias, dtype="<f4")
        row = np.zeros((1, cfg.width), dtype="<f4")
        row[0, :2] = np.asarray([1, -1]) * math.sqrt(cfg.layers) / (cfg.layers - 1)
        patch[f"blocks.{layer}.out.weight"] = row
    patch["heads.ACT.weight"] = 0.14 * (w["heads.ACT.weight"][:1] / 64)
    return patch


def save_rows(path, p, w):
    rows = construct(p, w)
    with path.open("xb") as f:
        np.savez(f, **rows)
    return r.digest(path.read_bytes())


def read_rows(path, expected, p, w):
    r.require(r.digest(path.read_bytes()) == expected, "patch bytes")
    refs = construct(p, w)
    with np.load(path, allow_pickle=False) as f:
        r.require(set(f.files) == set(refs) and len(f.files) == len(refs), "patch coverage")
        rows = {k: f[k] for k in f.files}
    for k, a in rows.items():
        r.require(a.dtype == np.dtype("<f4") and a.shape == refs[k].shape
                  and a.tobytes() == refs[k].tobytes(), "row mismatch")
    return rows


def schedule(n, t, controls):
    # Only the owner may allocate a fresh scope after revocation.
    active = np.ones((n, t), dtype=bool)
    cuts = [[] for _ in range(n)]
    for i in range(n):
        status = "open"
        for j in range(t):
            op = controls.get((i, j))
            if op in ("new_scope", "reset") and (op == "new_scope" or status != "revoked"):
                status = "open"
                cuts[i].append(j)
            elif op == "revoke" or (op == "skip" and status == "open"):
                status = "revoked" if op == "revoke" else "stale"
                cuts[i].append(j)
            active[i, j] = status == "open"
    return active, cuts


def segmented(drive, clock, cuts):
    result = np.empty_like(drive)
    for i, boundaries in enumerate(cuts):
        ends = [0] + [b for b in boundaries if b != 0] + [drive.shape[1]]
        for start, end in zip(ends, ends[1:]):
            result[i:i + 1, start:end] = r.flow(
                drive[i:i + 1, start:end], clock[i:i + 1, start:end])
    return result


def inject(raw, dt, active, cuts, controls):
    # Only raw first-layer score, elapsed time and external controls. No labels.
    carry = np.zeros_like(raw)
    innovation = np.zeros(raw.shape, dtype=np.float64)
    conflicts, lost = [], []
    for i in range(len(raw)):
        state = refresh.reset()
        prior = 0.0
        for j, value in enumerate(raw[i]):
            if (i, j) in controls and controls[i, j] == "skip":
                lost.append(refresh.transition(state, 0.0, dt, feedback=False))
            if j in cuts[i]:
                prior = 0.0
                state = refresh.reset()
            if not active[i, j]:
                continue
            q = float(value) - math.exp(-0.75 * dt) * prior
            prior = float(value)
            innovation[i, j] = q
            if abs(q) <= 0.001:
                q = 0.0
            elif not 9.9 <= abs(q) <= 384:
                raise ArithmeticError("ambiguous innovation")
            if state * q < 0 and abs(state) > 0.2:
                conflicts.append((i, j))
            else:
                state = float(np.float32(refresh.transition(state, q, dt)))
                refresh.read(state)
            carry[i, j] = state
    return carry, innovation, conflicts, lost


def forward(p, w, rows, inputs, controls):
    cfg = p.config
    active, cuts = schedule(*inputs.shape[:2], controls)
    x = np.where(active[:, :, None], inputs, np.float32(0))
    child = hashlib.sha256()
    changed = 0
    layers = []
    consumed = set()

    def tensor(name):
        nonlocal changed
        a = w[name]
        if name in rows:
            v = rows[name]
            where = slice(-1, None) if name.endswith(".out.weight") else slice(0, len(v))
            changed += int(np.count_nonzero(a[where] != v))
            a = a.copy()
            a[where] = v
            consumed.add(name)
        child.update(a)
        return a

    def linear(name, x):
        return x @ tensor(name + ".weight").T + tensor(name + ".bias")

    z = linear("input_projection", x)
    dt = float(0.05 + 0.95 * r.sigmoid(float(w["blocks.0.time.bias"][0])))
    r.require(0.19999 < dt < 0.20001, "first-layer time")
    # The memory clock is the nominal 0.2. The tiny F32 bias perturbation
    # in the source neuron is included in the innovation error budget.
    for layer in range(cfg.layers):
        key = f"blocks.{layer}."
        h = z.reshape(-1, cfg.width)
        normed = h / np.sqrt((h * h).mean(axis=-1, keepdims=True) + cfg.rms_eps)
        drive = linear(key + "drive", normed).reshape(z.shape)
        clock = linear(key + "time", normed).reshape(z.shape)
        logits = linear(key + "gate", normed)
        # Preserve the original first-layer arithmetic and use a stable
        # sigmoid for the two high-gain rows of each later layer.
        if layer:
            stable = np.exp(-np.abs(logits[:, :2]))
            logits[:, :2] = np.where(logits[:, :2] >= 0, 1, stable) / (1 + stable)
            logits[:, 2:] = r.sigmoid(logits[:, 2:])
            gate = logits
        else:
            gate = r.sigmoid(logits)
        b = segmented(drive, clock, cuts)
        residual = linear(key + "out", gate * (6 * (b.reshape(h.shape) - 0.375)))
        z = z + cfg.effective_residual_scale * residual.reshape(z.shape)
        if layer == 0:
            raw = z[:, :, -1] * w["heads.ACT.weight"][0, -1]
            carry, innovation, conflicts, lost = inject(raw, 0.2, active, cuts, controls)
            z[:, :, -1] = carry
        layers.append([float(np.min(abs(z[[0, 2], -1, -1]))),
                       float(np.max(abs(z[1, :, -1])))])
    outputs = {name: linear("heads." + name, z) for name in cfg.heads}
    r.require(consumed == set(rows) and all(np.isfinite(t).all() for t in outputs.values()),
              "application error")
    y = outputs["ACT"][:, :, 0]
    valid = active.copy()
    for i, j in conflicts:
        valid[i, j] = False
    return dict(raw=raw, carry=carry, innovation=innovation, conflicts=conflicts,
                lost=lost, valid=valid, y=y, active=active, changed=changed,
                layer_amplitude=layers, child=child.hexdigest())


def experiment(folder, scale, report, export):
    p, w, ancestor = parent.load_child(folder, scale, report)
    path = export / (scale + "_refresh_rows.npz")
    identity = save_rows(path, p, w)
    patch = read_rows(path, identity, p, w)
    x = parent.streams()
    a = forward(p, w, patch, x, parent.controls())
    signals = (x[:, :, 0] != 0) & a["active"]
    silent = (x[:, :, 0] == 0) & a["active"]
    q = a["innovation"]
    r.require(np.all(q[signals] * x[:, :, 0][signals] > 0), "innovation polarity")
    allowed = a["valid"]
    y = a["y"]
    pred = np.where(y > 0.2, 1, np.where(y < -0.2, -1, 0))
    # Owner/lifecycle oracle. These labels are inaccessible to forward().
    expected = np.zeros_like(pred)
    expected[0] = -1
    expected[2] = 1
    expected[3, :40] = 1
    expected[3, 50:65] = -1
    expected[3, 76:] = 1
    expected[4, :12] = 1
    expected[4, 24:58] = -1
    expected[4, 60:] = -1
    guard = np.ones_like(allowed)
    guard[3, 20] = False
    guard[3, 65:75] = False
    guard[4, 12:23] = False
    r.require(np.array_equal(allowed, guard), "unexpected lifecycle")
    baseline = json.loads((parent.HERE / "physical_stream_results.json").read_bytes())["scales"][scale]
    r.require(baseline["parent_id"] == ancestor, "prior identity")
    delta = float(np.max(abs(a["raw"][:3] - np.asarray(baseline["full_scores"]))))
    r.require(delta <= 0.0001, "first-layer raw stream mismatch")
    head = patch["heads.ACT.weight"][0, -1]
    lost = a["lost"][0]
    r.require(np.array_equal(pred[allowed], expected[allowed]), "readout mismatch")
    return dict(parent=ancestor, child=a["child"], changed=a["changed"],
                archive_sha256=identity, patch_bytes=path.stat().st_size,
                input_sha256=r.digest(x[:3]), raw_max_delta_vs_full_parent=delta,
                raw_first3_terminal=a["raw"][:3, -1].tolist(),
                refreshed_first3_terminal=y[:3, -1].tolist(),
                pulse_abs_range=[float(np.min(abs(q[signals]))), float(np.max(abs(q[signals])))],
                silent_abs_max=float(np.max(abs(q[silent]))),
                amplitude_by_layer=a["layer_amplitude"],
                all_readable=int(allowed.sum()), correct_readable=int((allowed & (pred == expected)).sum()),
                denied=int((~allowed).sum()), conflicts=a["conflicts"],
                missing_refresh_value=lost, invalid_after_skip=bool(0.1 < abs(lost) < 0.9),
                full_1_80=panels.score(x[:3], y[:3]),
                full_65_80=panels.score(x[:3], y[:3], 65),
                upper_updates_removed_analytic=panels.score(x[:3], head * a["carry"][:3], 65),
                lifecycle=[dict(i=i, score=y[i].tolist(), allowed=allowed[i].astype(int).tolist())
                           for i in (3, 4)])


if __name__ == "__main__":
    args, report = parent.arguments()
    r.require(args.export is not None, "fresh --export required")
    args.export.mkdir(parents=True, exist_ok=False)
    print(json.dumps(dict(source_sha256=r.digest(Path(__file__).read_bytes()),
                          scales={s: experiment(args.weights, s, report["scales"][s], args.export)
                                  for s in SCALES}), indent=2, allow_nan=False))
