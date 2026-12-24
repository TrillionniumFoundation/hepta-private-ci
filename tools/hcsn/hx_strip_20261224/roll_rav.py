"""Unchanged source-only heads on an independent set of actors, cameras and scripts."""

from hashlib import sha256
from pathlib import Path
import json
import numpy as np
import torch
from scipy.special import logsumexp
from av_boundary import AVBoundaryMemory
from av_bipolar import AVBipolarMemory
import roll_fisher as field
import roll_fast_bits as fast
import roll_switch as sw
import roll_rav_models as towers
from roll_decision import save
from write_bipolar import features


def data():
    root = Path("public_rav")
    release = json.loads((root / "source.json").read_text())
    assert int(release["id"]) == 1188976
    panels = []
    info = []
    for actor in range(1, 25):
        (meta,) = [z for z in release["files"] if z["key"] == f"Video_Speech_Actor_{actor:02}.zip"]
        with np.load(root / f"rav_{actor:02}.npz", allow_pickle=False) as pack:
            a, m, f = [pack[k] for k in ("audio", "motion", "frames")]
            assert a.shape == (48, 8, 36) and m.shape == (48, 8, 32) and f.shape == (48, 2)
            assert pack["checksum"].item() == meta["checksum"]
            assert np.isfinite(a).all() and np.isfinite(m).all()
            panels.append([a, m])
            info.append(
                dict(
                    actor=actor,
                    release=meta["checksum"],
                    size=meta["size"],
                    digest=sha256(a.tobytes() + m.tobytes()).hexdigest(),
                    frames=[int(f[:, 0].min()), int(f[:, 0].max())],
                )
            )
    raw = [torch.from_numpy(np.vstack(z)).unflatten(0, (-1, 6)) for z in zip(*panels)]
    norm = AVBoundaryMemory().prepare(*raw)
    idx = np.random.default_rng(173114).normal(size=(2, 192, 6)).argsort(-1)
    pairs = idx[0][:, :, None] == idx[1][:, None, :]
    views = [z.numpy()[np.arange(len(z))[:, None], j] for z, j in zip(norm, idx)]
    assert pairs.shape == (192, 6, 6) and np.all(pairs.sum(1) == 1) and np.all(pairs.sum(2) == 1)
    return views, pairs, info


def score(s, t):
    if s.shape != (192, 6, 6) or not np.isfinite(s).all():
        raise ValueError("scores")
    d = field.totals(s, t)
    a = s.reshape(len(s), 36) @ sw.orders().T
    labels = t.argmax(-1)
    logz = logsumexp(a, axis=-1)
    logp = np.stack(
        [
            logz
            - logsumexp(np.where(sw.orders()[:, 6 * i + labels[:, i]].T > 0, a, -np.inf), axis=-1)
            for i in range(6)
        ]
    )
    assert abs(logp.mean() - d["nll"]) < 1e-8
    # Actor x intensity aggregates only, no clip features.
    result = {
        k: np.array(d[k]).reshape(2, 24, 2, 4).sum(axis=(0, 3)).tolist()
        for k in ("fair", "wins", "ties")
    }
    result.update(
        nll=logp.mean(0).reshape(24, 2, 4).mean(-1).tolist(), digest=sha256(s.tobytes()).hexdigest()
    )
    return result


def bit_models(path, i):
    m = np.load(f"roll_cache/fast_{path}_{i}.npy", allow_pickle=False)
    ids = sw.read(f"roll_fast_bits_{i}")["data"][path]["rows"]
    assert m.shape == (len(fast.ARMS), 36, 32)
    for k, v in zip(fast.ARMS, m):
        assert sha256(v.tobytes()).hexdigest() == ids[k]["digest"]
        yield k, v
    v = np.load(f"roll_cache/tune_{path}_{i}.npy", allow_pickle=False)
    assert sha256(v.tobytes()).hexdigest() == sw.read("roll_tune")[path][i]["digest"]
    yield "tuned", v


@torch.no_grad()
def test():
    views, t, meta = data()
    fp = [torch.from_numpy(x) for x in views]
    matrices = {}
    for path, cls in (("raw", AVBoundaryMemory), ("bipolar", AVBipolarMemory)):
        net = cls()
        keys = views if path == "raw" else features(views)
        s = net.matrix(*fp).numpy()
        assert abs(s - field.reapply(keys, net.weight.numpy())).max() < 1e-10
        matrices[path] = dict(paired=[score(s, t)])
        for i in range(5):
            for k, w in bit_models(path, i):
                matrices[path].setdefault(k, []).append(score(field.reapply(keys, w), t))
    groups = {}
    selected = sw.read("roll_select")["options"]
    source = sw.read("roll_rav_models")
    for i in range(5):
        for method in towers.address.BP:
            row = source[str(i)][method]
            assert row["model"] == towers.item(i, method)
            assert row["scores"] == sw.read(f"roll_keys_{i}")["models"][method]["sha"]
            net = towers.load(i, method)
            beta = selected[i][method]["set"]["beta"]
            s = towers.score(net, [q.float() for q in fp]).astype(float) * beta
            groups.setdefault(method, []).append(score(s, t))
    return dict(source=meta, keys=matrices, towers=groups)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    results = test()
    for k, record in [*results["keys"].items(), ("towers", results["towers"])]:
        for name, items in record.items():
            print(
                k,
                name,
                np.mean([v["fair"] for v in items]) / 48,
                np.mean([v["nll"] for v in items]),
            )
    save("rav", results)
