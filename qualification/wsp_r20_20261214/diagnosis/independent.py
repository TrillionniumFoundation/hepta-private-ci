"""Alternative implementation using the separately archived R13 tensor cache.
Only frozen aggregate evidence leaves the process. No target labels are loaded.
"""
import argparse
import io
import json
from experiment import CONTROL_HASH, DIGESTS, HERE, Path, anonymize, np, read, sha
from score import SEALED, validate
from scipy.special import erf


def decode(raw):
    n = int.from_bytes(raw[:8], "little")
    header = json.loads(raw[8:8 + n])
    out = {}
    for key, meta in header.items():
        if not key.startswith("model.scorer."):
            continue
        l, r = meta["data_offsets"]
        arr = np.frombuffer(raw, dtype="<f4", count=(r - l) // 4, offset=8 + n + l)
        out[key.split("scorer.")[-1]] = arr.reshape(meta["shape"]).copy()
    return out


def solve(row):
    ops = ["JOIN"] if row[2] > 0 else []
    for j, key in enumerate("HRKV"):
        d, n = row[3 + j*2:5 + j*2]
        table = [(1., ""), (2., "05"), (.5, "2")]
        if key in "HR":
            table.append((-1., "N"))
        candidates = [name for gain, name in table
                      if abs(abs(1 - gain) - d) < 1e-6 and abs(abs(gain) - n) < 1e-6]
        if len(candidates) != 1:
            return ["REJECT"]
        if candidates[0]:
            ops.append(key + candidates[0])
    if not ops and max(row[-3:]) > 0:
        return ["REJECT"]
    return sorted(ops) or ["KEEP"]


def world(archive):
    root = archive / "R13"
    native = root / "native" / "input"
    m = {}
    for name, fields in [("market.npz", ["H", "W", "b", "cost", "ids", "day"]),
                         ("score1.npz", ["Z", "S"])]:
        with np.load(io.BytesIO(read(native / name, DIGESTS[name])), allow_pickle=False) as z:
            m.update({key: z[key].astype(float) for key in fields})
    with np.load(io.BytesIO(read(root / "control" / "sample.npz", CONTROL_HASH)),
                 allow_pickle=False) as z:
        m.update({key: z[key].astype(float) for key in ["V", "M", "alpha", "beta"]})
    m["old"] = decode(read(native / "parent.safetensors", DIGESTS["parent.safetensors"]))
    m["current"] = decode(read(native / "latest.safetensors", DIGESTS["latest.safetensors"]))
    use = m["day"] >= np.unique(m["day"])[3]
    for key in ["H", "Z", "S", "cost", "ids"]:
        m[key] = m[key][use]
    m["ids"] = m["ids"].astype(int)
    return m


def random_panel(m):
    rng = np.random.default_rng(812409)
    n = 257
    return {**m, "S": rng.standard_normal((n, 7, 4)),
            "Z": rng.standard_normal((n, 7, 768)),
            "H": rng.standard_normal((n, 7, 768)), "ids": np.arange(n),
            "cost": rng.uniform(0., 2., n)}


def weights(m, faults, correction):
    obj = {k: a.copy() for k, a in m["current"].items()}
    k, v, lag = 1., 1., 0
    gains = {"2": 2., "05": .5, "N": -1.}
    for op in list(faults) + correction:
        if op in ("KEEP", "REJECT"):
            continue
        if op in ("gH", "gR"):
            prefix = "1" if op == "gH" else "3"
            obj[prefix + ".A"] = np.flip(-obj[prefix + ".A"] * 2, axis=0)
            obj[prefix + ".B"] = np.flip(-obj[prefix + ".B"] * .5, axis=1)
        elif op.startswith("lag"):
            lag = int(op[-1])
        elif op == "JOIN":
            lag = 0
        elif op[0] in "HR":
            obj[{"H": "1.A", "R": "3.A"}[op[0]]] *= gains[op[1:]]
        elif op[0] == "K":
            k *= gains[op[1:]]
        elif op[0] == "V":
            v *= gains[op[1:]]
        else:
            raise ValueError("off-family proposal should have been refused")
    assert not lag
    return obj, k, v


def run(panel, obj, k, v):
    # Factorized einsum path rather than the matrix product of the first implementation.
    def hidden(u):
        return np.einsum("ijk,rk,ar->ija", panel["Z"], u["1.A"].astype(float),
                         u["1.B"].astype(float), optimize=True)
    x = panel["S"] + hidden(obj) - hidden(panel["old"])
    h = panel["H"].copy()
    h[:, :, :4] = x * .5 * (1 + erf(x / np.sqrt(2)))
    z = np.einsum("ijk,k->ij", h, panel["W"])
    z += (h @ obj["3.A"][0].astype(float)) * float(obj["3.B"].item()) + panel["b"]
    p = np.exp(z - z.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    assert k == v == 1.
    q = panel["beta"] + panel["alpha"] * p
    table = panel["V"][panel["ids"] % 4] * v * 15 / 16
    a = np.zeros((len(z), 2, 2))
    for j, side in enumerate([1, -1]):
        for right in (1, 2):
            u = side * panel["M"] + (table[:, right - 1] - panel["cost"])[:, None]
            a[:, right - 1, j] = np.sum(q * np.maximum(-4., np.minimum(4., u)), 1) - table[:, right]
    return z, q, a


def main(archive):
    raw = (HERE / "task.txt").read_bytes()
    assert sha(raw) == SEALED
    rows = {}
    for line in raw.decode().splitlines()[-26:]:
        key, *numbers = line.split()
        rows[key] = list(map(float, numbers))
    selected = {key: solve(vec) for key, vec in rows.items()}
    agent = validate(json.loads((HERE / "answers.json").read_text()), anonymize())
    assert selected == agent
    fields = {}
    m = world(archive)
    for title, panel in [("archived_holdout", m), ("synthetic", random_panel(m))]:
        reference = run(panel, panel["current"], 1., 1.)
        valid, edits, maxdiff = 0, 0, np.zeros(3)
        for key, faults in anonymize().items():
            ops = selected[key]
            if ops == ["REJECT"]:
                continue
            instance = weights(panel, faults, ops)
            test = run(panel, *instance)
            err = np.array([np.max(abs(a - b)) for a, b in zip(reference, test)])
            assert np.max(err) < 1e-10
            maxdiff = np.maximum(maxdiff, err)
            valid += 1
            edits += int(ops != ["KEEP"])
        fields[title] = dict(n=len(panel["ids"]), safe_graphs=valid, edited_graphs=edits,
                             max_abs_logit_posterior_advantage=maxdiff.tolist())
    assert valid == 22 and edits == 18
    result = dict(lookup_matches_agent=len(agent), panels=fields)
    (HERE / "independent.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    main(p.parse_args().archive)
