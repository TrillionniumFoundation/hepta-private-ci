"""Deterministic hybrid retrain, NumPy settlement and paired request accounting."""

import base64
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import logsumexp
import torch

import learn


ROOT = Path(__file__).resolve().parent
SEEDS = (11, 23, 37)
SPLITS = {"test": (1024, 990303, False), "ood": (1024, 990404, True),
          "confirm": (4096, 172834810, False), "confirm_ood": (4096, 172834811, True)}
SOURCE = {"results.json": "62c1e08dc61e1e4ef2041388d2030e4aa183dd1ab6b70480e79d57b3b8f43962",
          "learn.py": "72221d5c6337aa17c04531f74cdf09e586e78313b08afc366ac6f26fd18282b7",
          "../joint/train.py": "b71688c105c0ecb49ac99687c32ce918fee5bd13c1685a4b324341bcb6b42928",
          "../structure/model.py": "edcef8b2a341a6fedf25038a53300ea068031e40ce881990575f3ea17236bbd8"}


def ensure(ok, name):
    if not ok:
        raise ValueError(name)


def digest(arrays):
    h = hashlib.sha256()
    for tensor in arrays:
        h.update(tensor.detach().contiguous().numpy().tobytes())
    return h.hexdigest()


def errors(row):
    raw = base64.b64decode(row["errors"], validate=True)
    mask = np.unpackbits(np.frombuffer(raw, dtype=np.uint8)).astype(bool)
    ensure(len(mask) == row["n"] and (~mask).sum() == row["joint"], "error bitset")
    return mask


def settle(heads, logits, labels, reference, saved):
    """Rebuild all four decoding distances and per-request payoffs in float64."""
    token = np.maximum(heads[0].reshape(64, 4, 8), 0) + 1e-6
    logp = np.log(token / token.sum(2, keepdims=True))
    text = reference[0].reshape(64, 4, 8).argmax(-1)
    ce = -logp[:, np.arange(4), text].mean(2) / np.log(8)
    losses = [ce]
    for m in (1, 2, 3):
        emitted = heads[m].clip(-1 if m == 1 else 0, 1)
        diff = emitted[:, None, :] - reference[m][None, :, :]
        losses.append((diff**2).mean(-1) * (1 if m == 1 else 4))
    decoded = np.stack([loss.argmin(1) for loss in losses], axis=1)
    selected = logits.argmax(1)
    ok = decoded[selected] == labels[:, None]
    np.testing.assert_array_equal(ok.sum(0), saved["correct"])
    np.testing.assert_array_equal((decoded == np.arange(64)[:, None]).sum(0),
                                  saved["head_roundtrip"])
    np.testing.assert_array_equal(~ok.all(1), errors(saved))
    ensure((selected == labels).sum() == saved["semantic"], "state semantics")
    q = np.exp(-np.stack([loss[selected, labels] for loss in losses], axis=1))
    u = .55 * q.mean(1) + .45 * q.prod(1)
    values = {"utility": u.mean(), "ce": -np.log(np.exp(-2*u).mean())/2,
              "posterior_ce": (logsumexp(logits, axis=1) -
                               logits[np.arange(len(labels)), labels]).mean()}
    gaps = {k: abs(float(v)-saved[k]) for k, v in values.items()}
    ensure(max(gaps.values()) < 2e-6, "float64 settlement")
    return gaps


@torch.no_grad()
def verify_model(net, row, data, reference):
    ensure(digest(net.state_dict().values()) == row["state"], "weight digest")
    tables = net.heads()
    heads = [v.double().numpy() for v in tables]
    gaps = []
    for split, (x, y, labels) in data.items():
        ids = labels.numpy()
        for v, centers in zip(y, reference, strict=True):
            np.testing.assert_array_equal(v.numpy(), centers[ids])
        scores = net(x, tables, fixed=row["fixed"])
        gaps.append(settle(heads, scores.double().numpy(), ids, reference, row[split]))
    return gaps


def reproduce(results):
    base = learn.base
    batch = base.make("train")
    ensure(digest(batch[0]+batch[1]+[batch[2]]) == results["train_hash"], "train hash")
    fitted = learn.factors(batch)
    # Rebuild the published draws from the specified generator and seeds.
    data = {}
    for name, args in SPLITS.items():
        x, y = base.dataset(*args, "cpu")
        factors = y[0].reshape(-1, 4, 8).argmax(-1)[:, :3]
        ids = torch.tensor(np.ravel_multi_index(factors.numpy().T, (4, 4, 4)))
        ensure(digest(x+y+[ids]) == results["inputs"][name], name)
        data[name] = x, y, ids
    reference = [v.double().numpy() for v in base.dictionary("cpu")[1]]
    rows = {(r["kind"], r["mode"], r["seed"]): r for r in results["rows"]}
    ensure(len(rows) == len(results["rows"]) == 14, "training matrix")
    gaps, warm_ids, final_ids = [], {}, set()
    for kind in ("profile", "mixture"):
        for seed in SEEDS:
            for mode in ("ordinary", "hepta"):
                key = kind, mode, seed
                row = rows[key]
                ensure(not row["fixed"], "trained row")
                net, warm, moves, history = learn.fit(seed, mode, kind, batch, fitted)
                ensure(sum(v.numel() for v in net.parameters()) == 8028, "parameter count")
                ensure(net.lookup.numel() == 8196, "lookup size")
                ensure(moves == row['changes'] and history == row['history'], "trajectory")
                ensure(min(moves.values()) > 0, "no group movement")
                for name, tensor in net.heads.named_parameters():
                    ensure(not torch.equal(tensor, warm['heads.' + name]), "unmoved head")
                warm_id = digest(warm.values())
                ensure(warm_ids.setdefault(seed, warm_id) == warm_id, "paired initialization")
                final_ids.add(row["state"])
                gaps += verify_model(net, row, data, reference)
                if mode == 'ordinary' and seed == 11:
                    net.load_state_dict(warm)
                    static = rows[kind, "unscaled", 11]
                    ensure(static["fixed"], "static row")
                    gaps += verify_model(net, static, data, reference)
                print("reproduced", *key, file=sys.stderr, flush=True)
    ensure(len(final_ids) == 12, "duplicate trained states")
    return rows, dict(unique_trained_states=len(final_ids), paired_initial_states=warm_ids,
                      sets_verified=len(gaps), requests_per_model=sum(a[0] for a in SPLITS.values()),
                      max_abs_difference={k: max(g[k] for g in gaps) for k in gaps[0]})


def summary(rows):
    report = {}
    for kind in ("profile", "mixture"):
        report[kind] = {}
        for split, (n, _, _) in SPLITS.items():
            static = rows[kind, "unscaled", 11][split]
            pairs, vectors = [], []
            for seed in SEEDS:
                ordinary, hepta = [rows[kind, mode, seed][split] for mode in ("ordinary", "hepta")]
                a, b = errors(ordinary), errors(hepta)
                d = a.astype(int) - b.astype(int)
                vectors.append(d)
                pairs.append(dict(seed=seed, ordinary=ordinary["joint"], hepta=hepta["joint"],
                                  hepta_only=int((d==1).sum()), ordinary_only=int((d==-1).sum()),
                                  delta_ce=hepta["ce"]-ordinary["ce"],
                                  delta_utility=hepta["utility"]-ordinary["utility"],
                                  hepta_minus_unscaled=hepta["joint"]-static["joint"],
                                  hepta_ce_minus_unscaled=hepta["ce"]-static["ce"]))
            # Each row is one request shared by all three paired model draws.
            request_delta = np.stack(vectors, axis=1).mean(1)
            report[kind][split] = dict(
                n=n, unscaled=static["joint"], pairs=pairs,
                mean_delta_joint_fraction=float(request_delta.mean()),
                mean_delta_ce=float(np.mean([p['delta_ce'] for p in pairs])),
                unique_requests_different=int(np.any(np.stack(vectors), axis=0).sum()),
                average_hepta_wins=int((request_delta > 0).sum()),
                average_ordinary_wins=int((request_delta < 0).sum()))
    return report


def main():
    for rel, expected in SOURCE.items():
        ensure(hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == expected, rel)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    archive = json.loads((ROOT / "results.json").read_bytes())
    ensure(torch.__version__ == archive["torch"], "different torch build")
    rows, checks = reproduce(archive)
    return dict(source_sha256=SOURCE, replay=checks, paired=summary(rows),
                scope="Same training code, independent NumPy settlement. Hepta minus ordinary. "
                      "Average seed-paired differences within a request before comparing requests. "
                      "Three initializations share every draw. No pooled seed-by-request inference.")


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, allow_nan=False))
