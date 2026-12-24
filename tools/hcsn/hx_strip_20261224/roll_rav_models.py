"""Freeze 20 source-only towers before loading the external corpus."""

from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
import roll_address as address
import roll_switch as sw
from roll_decision import save


def path(i, method):
    return Path(f"roll_cache/source_actors_{i}_{method}.npz")


def load(i, method):
    model = address.pair([torch.empty(1, 6, 8, d) for d in (36, 32)], method)
    with np.load(path(i, method), allow_pickle=False) as f:
        model.load_state_dict({k: torch.from_numpy(f[k]) for k in f.files})
    return model.eval()


@torch.no_grad()
def score(net, views):
    from retrieval import embed

    a, v = [embed(op, x) for op, x in zip(net, views)]
    s = (a @ v.transpose(1, 2)).contiguous().numpy()
    assert np.isfinite(s).all()
    return s


def item(i, method):
    with np.load(path(i, method), allow_pickle=False) as f:
        return sha256(
            b"".join(k.encode() + b"\0" + f[k].tobytes() for k in sorted(f.files))
        ).hexdigest()


def main():
    from retrieval import inputs

    x, g, _, _ = inputs()
    train = [v[g == 0] for v in x]
    held = [
        v[168:][torch.arange(len(ii))[:, None], ii] for v, ii in zip(x, address.identities(175))
    ]
    doc = {}
    for i in range(5):
        data = sw.read(f"roll_keys_{i}")
        seed = data["seed"]
        doc[str(i)] = {}
        for method in address.BP:
            model, _ = address.fit(train, method, seed)
            np.savez(
                path(i, method),
                **{k: v.detach().cpu().numpy() for k, v in model.state_dict().items()},
            )
            s = score(load(i, method), held)
            recorded = sha256(s.tobytes()).hexdigest()
            assert recorded == data["models"][method]["sha"]
            doc[str(i)][method] = dict(seed=seed, scores=recorded, model=item(i, method))
            print(i, method, recorded[:12], flush=True)
    save("rav_models", doc)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    address.binary()
    main()
