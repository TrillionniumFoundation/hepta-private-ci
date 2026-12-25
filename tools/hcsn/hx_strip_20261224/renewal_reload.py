"""Verify all stored SHD weights and reproduce continuous and sampled predictions."""

import argparse
import json
from pathlib import Path
import numpy as np
import torch
import renewal_audio as a


def record(row):
    return f"{row['split']}_{row['index']}_{row['method']}_{round(100*row['bias'])}"


def restore(row, path):
    f = path / (record(row) + ".npz")
    with np.load(f, allow_pickle=False) as raw:
        sha = a.sha256(
            b"".join(k.encode() + raw[k].tobytes() for k in sorted(raw.files))
        ).hexdigest()
        assert sha == row["model"]
        net = a.Encoder(row["seed"], row["bias"])
        net.load_state_dict({k: torch.from_numpy(raw[k]) for k in raw.files})
    net.eval()
    return net


def weights(row, case, path):
    value = np.load(path / (record(row) + "_" + str(case["n"]) + ".npy"), allow_pickle=False)
    assert value.shape == (9, 193, 20) and value.dtype == np.float64
    value = torch.from_numpy(value)
    assert a.fingerprint(value) == case["model"]
    return value[:, :192], value[:, 192]


def match(report, expected):
    for k in ("pred", "speaker", "hit"):
        assert report[k] == expected[k]
    np.testing.assert_allclose(report["mse"], expected["mse"], rtol=0, atol=1.0e-10)


def load_rows(folder, index):
    return json.loads((folder / f"renewal_audio_{index}.json").read_text())


def data(root, split, i):
    import roll_audio as r

    return r.folder(root, i) if split == "fold" else r.features(root, "bands")


@torch.no_grad()
def verify(row, root, path):
    x, y, e, z, h = data(root, row["split"], row["index"])
    net = restore(row, path)
    v = net.last_input(e).double()
    assert a.fingerprint(net.last_input(x).double()) == row["drive"]
    assert a.fingerprint(v) == row["held"]
    base = a.path(v).flatten(1)
    dr = a.terms(v)
    for case in row["cases"]:
        n = case["n"]
        W = weights(row, case, path)
        assert torch.equal(W[0][0], net.head.weight.double().T)
        assert torch.equal(W[1][0], net.head.bias.double())
        match(a.report([a.measure(W, base, z, h)]), case["continuous"])
        out = []
        for j in range(a.REPS):
            gen = torch.Generator().manual_seed(53100 + 311 * row["seed"] + 100000 * n + j)
            out.append(a.measure(W, a.sample(dr, n, gen), z, h))
        match(a.report(out), case["events"])
    print(record(row), row["model"][:12], "verified", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "path", "records"):
        p.add_argument(k, type=Path)
    p.add_argument("index", type=int, nargs="+")
    opt = p.parse_args()
    torch.set_num_threads(1)
    for i in opt.index:
        for row in load_rows(opt.records, i):
            verify(row, opt.root, opt.path)
