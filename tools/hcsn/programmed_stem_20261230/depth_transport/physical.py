"""Insert the analytic field into the residual subspace of Direct Stem V2."""
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
import json
import math
import shutil
import sys

sys.dont_write_bytecode = True
import numpy as np
import batch as projected

HERE = projected.HERE
ROOT = projected.ROOT
for file, value in projected.P["prior"].items():
    projected._get(ROOT/file, value)
sys.path.insert(0, str(ROOT))
from tier_circuit import circuit as old

COMMIT = "21b13c6ccc004eecb80965a36f92715c069b0eba"
require, digest, source = old.require, old.digest, old.source


def build(prog, store, preset, target):
    base = prog.DirectProgram(preset)
    cfg = base.config
    d, n, m = projected.P["presets"][preset]
    require((d, 2*n)==(cfg.width, cfg.layers))
    original = {s.name: s for s in base.specs}
    edits, layout = old.plan(prog, base, "full")
    basis = prog.dct_basis(d-7)[:, :32+7*m].copy()
    b, u = basis[:, :32], basis[:, 32:]
    inv = np.zeros((7, d))
    inv[:, 7:] = math.sqrt(7/64+cfg.rms_eps)*8/math.sqrt(d)*b[:, :7].T
    read = np.zeros_like(inv)
    read[:, 7:] = (old.GAIN*math.sqrt(7/64+cfg.rms_eps)*math.sqrt(7*m)*8/(old.WRITE*math.sqrt(d))
                   *(old.H@u.reshape(d-7, m, 7).mean(axis=1).T))
    for j in range(1, n+1):
        key = f"blocks.{2*j-1}.drive.weight"
        top = old.BASE*inv+(n/j)*read
        if j==n:
            require(np.max(abs(top-edits[key].reshape(14,d)[:7])) < 1.e-6)
        edits[key] = np.vstack((top, -top)).astype("<f4").ravel()
    # These rows are the original unpermuted DCT output weights. Only the
    # component in the unused complement is superposed on the hidden task map.
    raw = .001*base.basis.T[7:]
    rem = raw-basis@(basis.T@raw)
    core, shared = [], []
    identity = []
    for t in (0, 1):
        task = edits[f"blocks.{t}.out.weight"].reshape(d,d)
        full = task.copy()
        full[7:] = (task[7:].astype(float)+rem).astype("<f4")
        core.append(task)
        shared.append(full)
        actual = full[7:].astype(float)-task[7:]
        leak = basis.T@actual
        identity.append(dict(parity=t, ideal_projection_max=float(abs(basis.T@rem).max()),
                             stored_projection_max=float(abs(leak).max()),
                             stored_frobenius=float(np.linalg.norm(actual)),
                             task_rows_sha256=digest(task.tobytes())))
    for i in range(2*n):
        edits[f"blocks.{i}.out.weight"] = shared[i%2].ravel()
    specs = [replace(s, assignment="depth_prefix_shared_v1") if s.name in edits else s for s in base.specs]
    require(shutil.disk_usage(target.parent).free > 4*sum(s.numel for s in specs)+(384<<20))
    changed = {}
    def fill(s, start, count):
        part = base.fill(original[s.name], start, count)
        if s.name in edits:
            v = edits[s.name][start:start+count]
            changed[s.name] = changed.get(s.name, 0)+int(np.count_nonzero(part[:len(v)].view("u4")!=v.view("u4")))
            part[:len(v)] = v
        return part
    manifest = store.write_checkpoint(target, specs, fill, metadata=dict(
        schema="hepta.research.depth.shared.v1", commit=COMMIT, parameters=projected.PARAMETERS,
        compiler=digest(Path(__file__).read_bytes()), profile=prog.CURRENT_PROFILE,
        origin=base.compiler_hash, config=asdict(cfg), preset=preset, training=False, labels=False,
        evaluation="research_only", protocol=projected.PROTOCOL), max_chunk_bytes=8<<20)
    require(set(changed)==set(edits))
    report = dict(layout=layout, clocks=m, width=d, layers=2*n, complementary_rank=d-7-32-7*m,
                  projection=identity, manifest=digest((target/"manifest.json").read_bytes()),
                  parameters=manifest["counts"]["materialized_scalars"], tensors=len(specs),
                  nonzero=manifest["counts"]["nonzero_parameter_scalars"], changed=sum(changed.values()),
                  payloads=digest(json.dumps([(t["name"], t["payload_sha256"])
                                              for t in manifest["tensors"]]).encode()))
    return cfg, core, basis, report


def forward(store, cfg, folder, x, ids, core, basis):
    """Use the same readback for two separate trajectories. One overlays task-only out rows."""
    d, layers = cfg.width, cfg.layers
    checked = set()
    logs = []
    with store.CheckpointReader(folder, cache_chunks=2) as reader:
        def read(name):
            item = reader.tensors[name]
            arr = reader.read_slice(name, 0, item["numel"]).reshape(item["shape"])
            require(name not in checked and digest(arr.tobytes())==item["payload_sha256"], name)
            checked.add(name)
            return arr
        def matrix(k):
            return read(k+".weight"), read(k+".bias")
        w, bias = matrix("input_projection")
        h0 = x@w.T+bias
        h = [h0.copy(), h0.copy()]
        target = old.BASE*np.hstack((x[:, :7], -x[:, :7]))
        for i in range(layers):
            prefix = f"blocks.{i}."
            (dr, db), (tm, tb), (gt, gb), (out, bias) = [matrix(prefix+k) for k in ("drive","time","gate","out")]
            info = {"layer":i+1, "read_factor":layers/(i+1) if i%2 else 0.}
            for j, k in enumerate(("shared","task_only")):
                norm = np.sqrt(np.mean(h[j]*h[j], axis=1, keepdims=True)+cfg.rms_eps)
                u = h[j]/norm
                drive = u@dr.T+db
                time = cfg.dt_min+(cfg.dt_max-cfg.dt_min)/(1+np.exp(-(u@tm.T+tb)))
                require(abs(time[:, :14]-old.P["base_durations"][i%2]).max()<2.e-6)
                require(abs(drive[:, :14]).max()<7.18)
                entry = {"main_drive_delta":float(abs(drive[:, :14]-target).max()),
                         "minimum_sigma":float(norm.min())}
                if j==0:
                    main = drive[:, :14].copy()
                else:
                    info["shared_main_difference"] = float(abs(main-drive[:, :14]).max())
                mixed = old.reference.state(drive, time, ids)
                del drive, time
                gate = u@gt.T+gb
                require(not gate[:, :14].any())
                mixed *= old.sig(gate)
                del gate, u
                delta = cfg.effective_residual_scale*(mixed@(out if j==0 else core[i%2]).T+bias)
                del mixed
                require(np.isfinite(delta).all())
                entry["tail_delta"] = float(abs(delta[:, 7:]).max())
                h[j] += delta
                info[k] = entry
                del delta
            # Norm of the current shared residual component orthogonal to B and U.
            s = h[0][:, 7:].astype(float)
            hidden = s-(s@basis)@basis.T
            rho = float(np.linalg.norm(hidden,axis=1).max()/math.sqrt(d))
            info.update(shared_rms=rho, ideal_rms_upper=.00375*(i+1)/math.sqrt(layers),
                        conditional_attenuation_bound=rho*rho/(2*(7/64+cfg.rms_eps)))
            logs.append(info)
            del s, hidden
        heads = [{}, {}]
        for name in cfg.heads:
            w, b = matrix("heads."+name)
            for i in range(2):
                heads[i][name] = h[i]@w.T+b
        require(len(checked)==len(reader.tensors))
    result = []
    hashes = []
    for y in heads:
        require(all(np.isfinite(z).all() for z in y.values()))
        a = np.hstack((y["PRED"],y["CTRL"]))
        require(np.max(abs(a[:, :7].mean(1)-a[:, 7])) < 2.e-6)
        result.append(a[:, :7].copy())
        hashes.append(digest(b"".join(y[k].tobytes() for k in sorted(y))))
    return result, dict(verified=len(checked), all_shared=hashes[0], all_task_only=hashes[1], layers=logs)
