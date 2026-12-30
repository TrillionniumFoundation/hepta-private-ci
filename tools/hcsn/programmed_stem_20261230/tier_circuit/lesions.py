"""Post-hoc mechanism audit. Drop each DCT write direction once. No parameter selection."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from circuit import HERE, WIN, LOSE, source, reference, forward, materialize, digest, require, np
from trial import load, by_length, protect


def remove(store, cfg, model_path, target, axis, p):
    key = "blocks.0.out.weight"
    with store.CheckpointReader(model_path, cache_chunks=2) as record:
        original = record.tensors[key]
        w = record.read_slice(key, 0, original["numel"]).reshape(cfg.width, cfg.width).copy()
        before = w[7:].astype(float)
        remove = np.outer(axis, axis@before)
        w[7:] = before-remove
        lost = float(np.linalg.norm(remove))
        left = float(np.linalg.norm(axis@w[7:]))
        require(lost>1.e-5 and left<1.e-6, "ineffective intervention")
        def fill(spec, start, count):
            if spec.name == key:
                return w.ravel()[start:start+count]
            return record.read_slice(spec.name, start, count)
        specs = [store.TensorSpec(name, tuple(t["shape"]), owner=t["owner"],
                                  assignment="removed_write_axis" if name==key else t["assignment"])
                 for name, t in record.tensors.items()]
        obj = store.write_checkpoint(target, specs, fill,
                 metadata=dict(schema="hepta.research.smoke.lesion", pair=p, labels=False),
                 max_chunk_bytes=8<<20)
        modified = [t["name"] for t in obj["tensors"]
                    if t["payload_sha256"] != record.tensors[t["name"]]["payload_sha256"]]
        require(modified == [key], "unexpected change")
    return {"removed_frobenius": lost, "remaining_axis_norm": left,
            "payload_sha256": digest(w.tobytes())}


def run(repo, data):
    raw, y = load(data)
    x, ids = reference.pack(raw)
    frozen = json.loads((HERE/"SMOKE.json").read_bytes())
    def evaluate(token):
        pool, count = by_length(token, ids)
        return protect("smoke", raw, reference.classify(pool, raw)), count
    def crosscheck(k, predictions):
        for part, row in zip(("parent","both"), predictions):
            require(digest(row.tobytes())==frozen["grades"][k][part]["predictions"], "baseline changed")
    plain, _ = evaluate(reference.compact(x, ids))
    crosscheck("compact_plain", plain)
    with TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        prog, store = source.sources(repo, folder)
        primary = folder/"full"
        cfg, meta = materialize(prog, store, "smoke", primary)
        require(meta==frozen["verification"]["full"]["model"], "smoke identity")
        full_values, _ = forward(store, cfg, primary, x, ids)
        full, _ = evaluate(full_values)
        reset, _ = evaluate(forward(store, cfg, primary, x, ids, True)[0])
        crosscheck("full", full)
        crosscheck("reset_context", reset)
        gained = (plain[0]!=y) & (full[0]==y)
        axes = prog.dct_basis(cfg.width-7)[:, 32:39]
        report = []
        for p in range(7):
            path = folder/str(p)
            info = remove(store, cfg, primary, path, axes[:, p], p)
            values, _ = forward(store, cfg, path, x, ids)
            observed, calls = evaluate(values)
            row = dict(pair=[int(WIN[p]), int(LOSE[p])], token_delta=float(np.max(abs(values-full_values))),
                       hia_calls=calls, **info)
            for head, est, base in zip(("parent", "both"), observed, full):
                lost = (base==y) & (est!=y)
                row[head] = dict(correct=int(np.sum(est==y)), changed=int(np.sum(est!=base)),
                                 new_correct=int(np.sum((base!=y) & (est==y))),
                                 regressed=int(lost.sum()), lost_original_parent_gains=int(np.sum(lost & gained)),
                                 lost_by_class=np.bincount(y[lost], minlength=7).tolist(),
                                 predictions=digest(est.tobytes()))
            report.append(row)
    return dict(source={k: digest((HERE/k).read_bytes()) for k in
                       ("lesions.py","SMOKE.json","trial.py","circuit.py")},
                post_hoc=True, scope="smoke", dropped_all_individually=report,
                parent_gains=int(gained.sum()), preserved_on_reset=int(np.sum(gained & (reset[0]==y))),
                reset_other_changes=int(np.sum(~gained & (reset[0]!=full[0]))),
                removed_on_reset_by_class=np.bincount(y[gained & (reset[0]!=y)], minlength=7).tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    result = run(args.repo, args.data)
    data = json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(data)
    else:
        require((HERE/"LESIONS.json").read_text()==data)
    print("All seven independent write-axis removals verified.")
