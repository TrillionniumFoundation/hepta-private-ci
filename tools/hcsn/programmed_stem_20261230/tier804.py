"""Materialize, read back and run all matrices of an edited research stem, one size at a time."""
import argparse
import dataclasses
import hashlib
import importlib
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np
import trace804 as bench

HERE = Path(__file__).resolve().parent
PROTO = "7039ed43a8f66226ec0c627a76d64eb1b71653b3c2e7b6d393b72550f34a7b33"
MAIN = "f3fcce7363a40f408711cab88a21170b9c1a1712"
LEGACY = "143a05e75e0c2bc3bb2b7d23196316dff5968eb0"
RAW = "544ced497284de23354b565edf8b0265e8074e70e1216d0cffc2e2d075198c0a"
BASE = "direct_stem_20261227/"
PINS = {
    BASE + "program.py": "3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562",
    BASE + "upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    BASE + "upstream/model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    "foundation_20261227/artifacts.py": "9cbe03abfb79acf7a00991c7f9b1f867bd08253b2aa647bd81bb50b2fd44b57f",
}
STAGES = ("0.1B", "0.5B", "1B")
TEST = np.array([0, 1, 15, 85, 137, 170, 240, 255])
PAIRS = [(i, i+d) for d in range(1, 7) for i in range(8-d)][:24]
require = bench.require


def sources(source, legacy, private):
    for name, sha in PINS.items():
        path = private / "pinned_hcsn" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bench.pinned(source / "tools/hcsn" / name, sha))
    sys.path.insert(0, str(private))
    try:
        program = importlib.import_module("pinned_hcsn.direct_stem_20261227.program")
        store = importlib.import_module("pinned_hcsn.foundation_20261227.artifacts")
    finally:
        sys.path.pop(0)
    try:
        program.check_upstream_source()
    except ValueError as err:
        require(str(err) == "frozen upstream source changed: model.py", "unexpected source error")
    else:
        raise AssertionError("expected mixed-version check to reject")
    old = bench.pinned(legacy, RAW)
    normalized = old.replace(b"from __future__ import annotations\n", b"", 1)
    require(program.UPSTREAM["commit"] == LEGACY, "wrong upstream")
    model = private / "pinned_hcsn" / BASE / "upstream/model.py"
    model.write_bytes(normalized)
    restored = program.check_upstream_source()
    return program, store, restored


def edit():
    # Latest bit first. Beta(1/2,1/2) pseudo-counts for every scalar rate.
    weight = np.zeros((4, 32))
    weight[0, :8] = .5 / 9
    lag = .75 ** np.arange(8)
    weight[1, :8] = .5 * lag / (1 + lag.sum())
    weight[2, 8:15] = .5 / 8
    weight[3, 8:] = -.5 / 25
    return weight, np.full(4, .5)


def build(program, store, preset, folder):
    base = program.DirectProgram(preset)
    width = base.config.width
    w, bias = edit()
    matrix = (8 / math.sqrt(width)) * (w @ base.basis[:, :32].T)
    new = {"heads.CTRL.weight": matrix.astype("<f4"), "heads.CTRL.bias": bias.astype("<f4")}
    specs = [dataclasses.replace(s, assignment="ctrl_history_rates_v1") if s.name in new else s
             for s in base.specs]
    changed = {}
    for spec in base.specs:
        if spec.name in new:
            v = new[spec.name].ravel()
            old = base.fill(spec, 0, spec.numel)
            changed[spec.name] = {"before": bench.digest(old.tobytes()), "after": bench.digest(v.tobytes()),
                                  "changed_f32": int(np.count_nonzero(v != old))}

    def fill(spec, start, n):
        if spec.name in new:
            return new[spec.name].ravel()[start:start+n]
        return base.fill(spec, start, n)

    meta = dict(schema="hepta.research.hcsn.ctrl.history.v1", preset=preset,
                config=dataclasses.asdict(base.config), parent_source=base.compiler_hash,
                upstream=program.UPSTREAM, protocol=PROTO, program=bench.digest(Path(__file__).read_bytes()),
                other_heads="Original coordinate probes", latest_first=True, pairs=PAIRS,
                map_to_ctrl=w.tolist(), offset=bias.tolist(), trained=False)
    manifest = store.write_checkpoint(folder, specs, fill, metadata=meta, max_chunk_bytes=8 << 20)
    entries = [(t["name"], t["payload_sha256"]) for t in manifest["tensors"]]
    for name, item in changed.items():
        require(dict(entries)[name] == item["after"], "wrong materialized edit")
    return base.config, dict(counts=manifest["counts"], tensors=len(entries), edited=changed,
                             manifest_sha256=bench.digest((folder / "manifest.json").read_bytes()),
                             ordered_name_and_payload_sha256=bench.digest(json.dumps(entries).encode()))


def inputs():
    # Tree order is depth, binary prefix. Append eight independent complete paths.
    levels = []
    for depth in range(1, 9):
        x = np.zeros((2**depth, 32), np.float32)
        x[:, :depth] = 2 * ((np.arange(len(x))[:, None] >> np.arange(depth)) & 1) - 1
        for k, (i, j) in enumerate(PAIRS):
            x[:, k + 8] = x[:, i] * x[:, j]
        levels.append(x)
    separate = [level[TEST >> (7-i)] for i, level in enumerate(levels)]
    return np.concatenate(levels + separate)


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def step(drive, time, b, a, cfg):
    dt = cfg.dt_min + (cfg.dt_max - cfg.dt_min) * sigmoid(time)
    z = .825 - drive
    y = np.maximum(0, z)
    r, d = np.exp(-y), -np.expm1(-y)
    call = d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r)) + (640/3711)*(y*r**4-d)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(z >= 0, (.625+.5*y)*r*r, 1-.375*np.exp(2*np.minimum(z, 0)))
    lam = .5 + hit
    eq = .5 / lam
    steady = (3*np.clip(call, 0, 1) + 9*np.clip(put, 0, 1) + 4*eq*hit) / 16
    db, da = np.exp(-.75*dt), np.exp(-lam*dt)
    gap = (lam-.75)*dt
    near = np.abs(gap) < 1e-4
    blend = np.where(near, 1+gap*(-.5+gap*(1/6-gap/24)), -np.expm1(-gap) / np.where(near, 1, gap))
    g = .1875 * hit * dt * db * blend
    return db*b + g*a + (-np.expm1(-.75*dt)*steady-g*eq), da*a - np.expm1(-lam*dt)*eq


def recurrent(drive, time, cfg):
    out = np.empty_like(drive)
    offset = 0
    for tree in (True, False):
        b = np.full((1 if tree else len(TEST), cfg.width), cfg.initial_boundary, dtype=np.float32)
        a = np.full_like(b, cfg.initial_ready)
        for depth in range(1, 9):
            if tree:
                b, a = np.repeat(b, 2, axis=0), np.repeat(a, 2, axis=0)
            section = slice(offset, offset + len(b))
            b, a = step(drive[section], time[section], b, a, cfg)
            require(0 <= b.min() and b.max() <= 1 and 0 <= a.min() and a.max() <= 1, "state")
            out[section] = 6 * (b - .375)
            offset += len(b)
    require(offset == len(out), "tree coverage")
    return out


def evaluate(reader, cfg):
    used = set()

    def tensor(name):
        t = reader.tensors[name]
        require(name not in used, "duplicate read")
        used.add(name)
        return reader.read_slice(name, 0, t["numel"]).reshape(t["shape"])

    def linear(x, name):
        return x @ tensor(name+".weight").T + tensor(name+".bias")

    raw = inputs()
    hidden = linear(raw, "input_projection")
    for j in range(cfg.layers):
        site = f"blocks.{j}."
        norm = hidden / np.sqrt(np.mean(hidden**2, axis=1, keepdims=True) + cfg.rms_eps)
        mix = recurrent(linear(norm, site+"drive"), linear(norm, site+"time"), cfg)
        mix *= sigmoid(linear(norm, site+"gate"))
        hidden += cfg.effective_residual_scale * linear(mix, site+"out")
    predictions = {name: linear(hidden, "heads."+name) for name in cfg.heads}
    require(used == set(reader.tensors), "unused tensor")
    require(all(np.isfinite(h).all() for h in predictions.values()), "non-finite head")
    tree_diff = max(float(abs(h[254+TEST] - h[-len(TEST):]).max()) for h in predictions.values())
    require(tree_diff < 1e-4, "tree vs complete sequence")
    h = predictions["CTRL"][254:510]
    require(0 <= h.min() and h.max() <= 1, "rate outside the probability domain")
    raw = raw[254:510]
    w, off = edit()
    direct = raw @ w.T + off
    reversed_lag = raw[:, :8] @ w[1, :8][::-1] + off[1]
    require(np.all(np.count_nonzero(raw, axis=0) == 256), "inactive input channel")
    report = dict(read_tensors=len(used), tree_nonempty_prefixes=510, independent_paths=len(TEST),
                  ctrl_range=[float(h.min()), float(h.max())], all_heads_path_error=tree_diff,
                  ctrl_formula_max_abs=np.max(np.abs(h - direct), axis=0).tolist(),
                  head_outputs_sha256=bench.digest(b"".join(v.astype("<f4").tobytes()
                                                           for v in predictions.values())))
    return report, (h[:, 1], direct[:, 1], reversed_lag)


def score(panel, vectors):
    by_repo = []
    for row in panel:
        if not row["targets"]:
            continue
        history = list(row["history"])
        errors = []
        for r in row["targets"]:
            key = bench.context(history, r["created_at"])
            errors.append([(float(v[key])-bench.label(r))**2 for v in vectors])
            history.append(r)
        by_repo.append(errors)
    require(len(by_repo) == 37 and sum(map(len, by_repo)) == 804, "panel scope")
    scores = np.array([np.mean(e, axis=0) for e in by_repo])
    delta = scores[:, 0] - scores[:, 1]
    return dict(zip(("full", "bypass", "reversed_lag_bypass"), scores.mean(axis=0).tolist())) | {
        "full_beats_bypass_repositories": int((delta < 0).sum()),
        "full_minus_bypass": float(delta.mean())}


def main(args):
    bench.pinned(HERE/"TIER_PROTOCOL_ZH.md", PROTO)
    report = dict(protocol=PROTO, main=MAIN, legacy=LEGACY, raw_legacy_sha256=RAW, sources=PINS,
                  script=bench.digest(Path(__file__).read_bytes()), numpy=np.__version__,
                  panel=bench.PANEL, trace804=bench.digest(Path(bench.__file__).read_bytes()), runs={})
    with tempfile.TemporaryDirectory(dir=args.scratch) as sd:
        work = Path(sd)
        program, store, restored = sources(args.repo, args.legacy, work)
        report.update(mixed_version_rejected=True, normalized_upstream=restored)
        for size in args.sizes:
            with tempfile.TemporaryDirectory(dir=work) as td:
                parent = args.keep if args.keep else Path(td)
                target = parent / size
                need = 4 * sum(s.numel for s in program.tensor_specs(program.config_for(size)))
                require(shutil.disk_usage(parent).free >= need + (512 << 20), "insufficient working space")
                print(f"{size} creating checkpoint", file=sys.stderr, flush=True)
                cfg, per = build(program, store, size, target)
                print(f"{size} verified disk write, reading and executing", file=sys.stderr, flush=True)
                with store.CheckpointReader(target) as reader:
                    per["inference"], vectors = evaluate(reader, cfg)
                per["macro_brier"] = score(json.loads(bench.pinned(args.inputs/"INPUT.json", bench.PANEL)), vectors)
                print(f"{size} {per['macro_brier']}", file=sys.stderr, flush=True)
                report["runs"][size] = per
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("legacy", type=Path)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--scratch", type=Path, default=Path.cwd())
    parser.add_argument("--sizes", choices=(*STAGES, "smoke"), nargs="+", default=STAGES)
    parser.add_argument("--keep", type=Path, help="existing directory for new complete checkpoints")
    main(parser.parse_args())
