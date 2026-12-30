"""Compile paired event gates into orthogonal hidden coordinates. No input examples or labels."""
from dataclasses import asdict, replace
from hashlib import sha256
import json
import math
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROTOCOL = "465e4a37a67c84b21ecb86c69d6e129998dc6a853e9ccd1018d404499472c191"
PARAMETERS = "548db7180e1d54e502a4d4c6b069bb61bde85e6e39dd4ce7e502bf5078ab1d98"
COMMIT = "c73bd0233b18bc732acb2c8660b255160373011e"


def digest(data):
    return sha256(data).hexdigest()


def require(ok, msg="circuit mismatch"):
    if not ok:
        raise ValueError(msg)


require(digest((HERE/"PROTOCOL_ZH.md").read_bytes()) == PROTOCOL)
require(digest((HERE/"PARAMETERS.json").read_bytes()) == PARAMETERS)
P = json.loads((HERE/"PARAMETERS.json").read_bytes())
for rel, key in (("intent/WEIGHTS.json", "base_weights_sha256"),
                 ("tier_intent/compile.py", "tier_compiler_sha256"),
                 ("tier_intent/run.py", "tier_run_sha256")):
    require(digest((ROOT/rel).read_bytes()) == P[key], rel)
sys.path.insert(0, str(ROOT))
from tier_intent import compile as source
from tier_intent import run as reference

WIN, LOSE = np.asarray(P["ordered_pairs"]).T
H = np.eye(7)[:, WIN]-np.eye(7)[:, LOSE]
H /= np.linalg.norm(H, axis=1, keepdims=True)
BASE, GAIN, WRITE = [P[k] for k in ("base_gain", "feedback_gain", "write_gain")]
KAPPA, STRONG, WEAK = [P[k] for k in ("gate_slope", "specific_threshold", "generic_threshold")]
F = np.float32
ARMS = ("full", "write_off", "read_off", "mismatch", "reset_context")


def sig(x):
    return 1/(1+np.exp(-x))


def durations(m):
    lo, hi = P["duration_midpoints"]
    return lo+(hi-lo)*(np.arange(m)+.5)/m


def plan(prog, base, arm):
    """Only two parameter patterns are required, one per layer parity."""
    cfg = base.config
    d, layers = cfg.width, cfg.layers
    m = (d-14)//42
    require(arm in ARMS and layers%2 == 0 and m > 0 and d-7 >= 32+7*m)
    k, sigma = math.sqrt(d)/8, math.sqrt(7/64+cfg.rms_eps)
    orth = prog.dct_basis(d-7)[:, :32+7*m]
    sensor, latent = orth[:, :32], orth[:, 32:]
    inverse = np.zeros((7, d))
    inverse[:, 7:] = sigma/k*sensor[:, :7].T
    mdirs = latent.reshape(d-7, m, 7).mean(axis=1)
    if arm == "mismatch":
        mdirs = mdirs[:, (np.arange(7)+1)%7]
    correction = np.zeros_like(inverse)
    if arm != "read_off":
        correction[:, 7:] = GAIN*sigma*math.sqrt(7*m)/(k*WRITE)*(H@mdirs.T)
    # The input projection and both consumed output heads are byte-identical to the earlier model.
    edits = source.rows(prog, base)
    check_input = np.zeros((d, 32))
    check_input[7:] = k*sensor
    require(np.array_equal(check_input.astype(F).ravel(), edits["input_projection.weight"]))
    require(source.AMPLITUDE == P["boundary_amplitude"] and list(source.TAUS) == P["base_durations"])
    for parity in (0, 1):
        count = 14 if parity else 14+42*m
        drive = np.zeros((count, d))
        gate = np.zeros_like(drive)
        gate_bias = np.zeros(count)
        dt = np.full(count, P["base_durations"][parity])
        main = BASE*inverse + (correction if parity else 0.)
        drive[:14] = np.vstack((main, -main))
        output = np.zeros((d, d))
        output[:7] = edits[f"blocks.{parity}.out.weight"].reshape(7, d)
        if parity == 0:
            # f=2*(m_i*G_weak + m_j*G_strong). The gated pairs yield 6*m*sig,
            # and the reference pairs at zero preactivation yield 3*m.
            for j, duration in enumerate(durations(m)):
                off = 14+42*j
                dt[off:off+42] = duration
                drive[off:off+14] = drive[:14]
                for offset, src, mod, threshold in ((14, WIN, LOSE, WEAK), (28, LOSE, WIN, STRONG)):
                    dest = slice(off+offset, off+offset+14)
                    drive[dest] = BASE*np.vstack((inverse[src], -inverse[src]))
                    gate[dest] = KAPPA*np.vstack((inverse[mod], inverse[mod]))
                    gate_bias[dest] = -KAPPA*threshold
                    if arm == "write_off":
                        continue
                    scale = 2*k*WRITE/math.sqrt(7*m*layers)
                    for p in range(7):
                        v = scale*latent[:, 7*j+p]
                        for shift, sign in ((0, 1), (7, -1)):
                            output[7:, off+offset+p+shift] += sign*v/3
                            output[7:, off+src[p]+shift] -= sign*v*(2*sig(-KAPPA*threshold)/3)
        logit = np.log((dt-cfg.dt_min)/(cfg.dt_max-dt))
        tensors = {"drive.weight": drive, "drive.bias": np.zeros(count),
                   "gate.weight": gate, "gate.bias": gate_bias,
                   "time.weight": np.zeros_like(drive), "time.bias": logit,
                   "out.weight": output}
        compact = {k: v.astype("<f4").ravel() for k, v in tensors.items()}
        for i in range(parity, layers, 2):
            edits.update({f"blocks.{i}."+key: data for key, data in compact.items()})
    return edits, dict(clocks=m, hidden_directions=7*m, paired_cells=42*m,
                       orthogonality=abs(orth.T@orth-np.eye(orth.shape[1])).max().item())


def materialize(prog, store, preset, folder, arm="full"):
    require(preset in P["presets"] and arm != "reset_context")
    base = prog.DirectProgram(preset)
    cfg = base.config
    edits, layout = plan(prog, base, arm)
    old = {s.name: s for s in base.specs}
    specs = [replace(s, assignment="hidden_cross_v1") if s.name in edits else s for s in base.specs]
    require(shutil.disk_usage(folder.parent).free > 4*sum(t.numel for t in specs)+(384<<20))
    changed = {}
    def assign(spec, offset, count):
        part = base.fill(old[spec.name], offset, count)
        if spec.name in edits:
            v = edits[spec.name][offset:offset+count]
            prev = part[:len(v)]
            changed[spec.name] = changed.get(spec.name, 0)+int(np.count_nonzero(prev.view("u4") != v.view("u4")))
            prev[:] = v
        return part
    meta = dict(schema=P["profile"], prespec=COMMIT, protocol=PROTOCOL, weights=PARAMETERS,
                program=digest(Path(__file__).read_bytes()), assignment=base.compiler_hash, config=asdict(cfg),
                arm=arm, tier=preset, profile=prog.CURRENT_PROFILE, training=False, labels=False,
                activation="research_only", consumed=["PRED[:4]", "CTRL[:3]"])
    manifest = store.write_checkpoint(folder, specs, assign, metadata=meta, max_chunk_bytes=8<<20)
    require(set(changed) == set(edits))
    # An upper count of nonzero written coefficients with a path to selected logits.
    # Ignore the 18 always-zero input axes and the eighth diagnostic output.
    active = 0
    for name, values in edits.items():
        if name == "input_projection.weight":
            values = values.reshape(cfg.width, 32)[:, :14]
        if name == "heads.CTRL.weight":
            values = values.reshape(4, -1)[:3]
        active += int(np.count_nonzero(values))
    record = dict(parameters=manifest["counts"]["materialized_scalars"],
                  nonzero=manifest["counts"]["nonzero_parameter_scalars"],
                  assigned=sum(map(len, edits.values())), changed=sum(changed.values()),
                  selected_nonzero_upper=active, tensors=len(specs), layout=layout,
                  payloads=digest(json.dumps([(v["name"], v["payload_sha256"])
                                            for v in manifest["tensors"]]).encode()),
                  manifest=digest((folder/"manifest.json").read_bytes()))
    return cfg, record


def forward(store, cfg, folder, x, ids, reset=False):
    """Read every stored matrix. Only context states may be reset."""
    touched = set()
    layers = []
    d = cfg.width
    m = (d-14)//42
    with store.CheckpointReader(folder, cache_chunks=2) as reader:
        def get(key):
            obj = reader.tensors[key]
            t = reader.read_slice(key, 0, obj["numel"]).reshape(obj["shape"])
            require(key not in touched and digest(t.tobytes()) == obj["payload_sha256"], key)
            touched.add(key)
            return t
        def layer(h, key):
            return h@get(key+".weight").T+get(key+".bias")
        h = layer(x, "input_projection")
        target = BASE*np.hstack((x[:, :7], -x[:, :7]))
        for i in range(cfg.layers):
            key = f"blocks.{i}."
            norm = h/np.sqrt(np.mean(h*h, axis=1, keepdims=True)+cfg.rms_eps)
            stim = layer(norm, key+"drive")
            t = cfg.dt_min+(cfg.dt_max-cfg.dt_min)/(1+np.exp(-layer(norm, key+"time")))
            main_error = float(np.max(abs(stim[:, :14]-target)))
            require(main_error < 1.e-4 if i==0 else abs(stim[:, :14]).max() <= 7.18, "drive bound")
            require(abs(t[:, :14]-P["base_durations"][i%2]).max()<2.e-6)
            state = reference.state(stim, t, ids)
            if reset and i%2 == 0:
                span = slice(14, 14+42*m)
                state[:, span] = reference.state(stim[:, span], t[:, span], ids, reset=True)
            del t, stim
            gate = layer(norm, key+"gate")
            require(not gate[:, :14].any())
            state *= sig(gate)
            del gate, norm
            delta = cfg.effective_residual_scale*layer(state, key+"out")
            del state
            require(np.isfinite(delta).all())
            high = float(np.max(abs(delta[:, 7:])))
            if i%2:
                require(high == 0.)
            layers.append(dict(main_drive_delta=main_error, high_write=high))
            h += delta
            del delta
        heads = {k: layer(h, "heads."+k) for k in cfg.heads}
        require(len(touched)==len(reader.tensors) and all(np.isfinite(a).all() for a in heads.values()))
    y = np.hstack((heads["PRED"], heads["CTRL"]))
    require(np.max(abs(y[:, 7]-y[:, :7].mean(1))) < 2.e-6)
    return y[:, :7].copy(), dict(verified=len(touched), layers=layers,
              all_heads=digest(b"".join(heads[k].tobytes() for k in sorted(heads))))


def flow(stim, dt, ids, reset=False):
    # Float64 oracle with a slower-decay integral, all clocks independent.
    from stem import advance
    b = np.full((len(ids[0]), stim.shape[1]), .5)
    a = b.copy()
    offset = 0
    result = np.empty_like(stim)
    for ix in ids:
        if reset:
            b.fill(.5)
            a.fill(.5)
        end = offset+len(ix)
        b[ix], a[ix] = advance(stim[offset:end], b[ix], a[ix], dt)
        require(b[ix].min()>=0 and b[ix].max()<=1 and a[ix].min()>=0 and a[ix].max()<=1)
        result[offset:end] = b[ix]
        offset = end
    return result[:, :7]-result[:, 7:]


def compact(x, ids, cfg, arm="full"):
    """Exact real projection algebra in low dimension. This path reads no dense tensors."""
    d, layers = cfg.width, cfg.layers
    m = (d-14)//42
    sigma2 = 7/64+cfg.rms_eps
    q = x[:, :7].astype(float)
    h = np.zeros_like(q)
    z = np.zeros((len(q), m, 7))
    for i in range(layers):
        den = sigma2+(h*h).sum(1)/d+(z*z).mean((1, 2))/256
        rho = np.sqrt(sigma2/den)[:, None]
        v = q*rho
        inp = BASE*v
        if i%2 and arm != "read_off":
            stored = z.mean(1)
            if arm == "mismatch":
                stored = np.roll(stored, -1, 1)
            inp += GAIN*rho*(stored@H.T)
        dual = np.hstack((inp, -inp))
        h += flow(dual, P["base_durations"][i%2], ids)/layers
        if i%2==0 and arm != "write_off":
            weak = sig(KAPPA*(v[:, LOSE]-WEAK))-sig(-KAPPA*WEAK)
            strong = sig(KAPPA*(v[:, WIN]-STRONG))-sig(-KAPPA*STRONG)
            for j, t in enumerate(durations(m)):
                mem = flow(dual, float(t), ids, arm=="reset_context")
                z[:, j] += 4/layers*(mem[:, WIN]*weak+mem[:, LOSE]*strong)
            require(abs(z).max() <= 4.000001)
    return 4*h
