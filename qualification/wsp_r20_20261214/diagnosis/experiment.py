"""Intervention localization on isolated LoRA copies and a cached decision graph.
No class labels, returns, orders, per-record exports, external APIs or model writes.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import softmax

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "wsp_joint_20261214" / "price"))
from price import DIGESTS, parse, effective, gelu

CONTROL_HASH = "d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a"
TOL = 5e-11
ACTIONS = {"H2": 2., "H05": .5, "HN": -1., "R2": 2., "R05": .5, "RN": -1.,
           "K2": 2., "K05": .5, "V2": 2., "V05": .5}
INVERSE = {"H2": "H05", "H05": "H2", "HN": "HN", "R2": "R05",
           "R05": "R2", "RN": "RN", "K2": "K05", "K05": "K2",
           "V2": "V05", "V05": "V2", "lag1": "JOIN", "lag2": "JOIN"}
GAUGE = {"gH", "gR"}
# Perturbations are generated before scoring, only opaque codes enter the prompt.
CASES = [
    (), ("gH",), ("gR",), ("gH", "gR"),
    ("H2",), ("gH", "H05"), ("gR", "HN"),
    ("R05",), ("gR", "R2"), ("gH", "RN"),
    ("K2",), ("gH", "K05"), ("lag1",), ("gR", "lag2"),
    ("V2",), ("gH", "V05"),
    ("gH", "H2", "R05"), ("RN", "K2"), ("lag2", "V2"),
    ("gR", "K05", "V05"), ("lag1", "HN"), ("R2", "V05"),
    ("partial",), ("post_swap",), ("adv_swap",), ("gR", "post_swap", "lag2"),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, digest):
    raw = path.read_bytes()
    if sha(raw) != digest:
        raise ValueError("Unexpected archive version for " + path.name)
    return raw


def anonymize():
    codes = [(sha(("arm" + str(i * 134267 + 91)).encode())[:6].upper(), item)
             for i, item in enumerate(CASES)]
    assert len(dict(codes)) == len(codes)
    return dict(sorted(codes))


def fro(x):
    return float(np.linalg.norm(x))


def metrics(x, x0):
    scale = fro(x0)
    if not scale > 1e-15:
        raise ValueError("degenerate reference")
    return fro(x - x0) / scale, fro(x) / scale


def center(z):
    return z - z.mean(axis=1, keepdims=True)


class Data:
    def __init__(self, archive):
        import io
        source = archive / "WSP12" / "review" / "source"
        self.raw = read(source / "latest.safetensors", DIGESTS["latest.safetensors"])
        self.ref, self.spans = parse(self.raw)
        parent, _ = parse(read(source / "parent.safetensors", DIGESTS["parent.safetensors"]))
        self.base = effective(parent, 1)
        cfg = json.loads(read(source / "market.json", DIGESTS["market.json"]))
        self.alpha = float(cfg["alpha"])
        self.prior, self.mu = np.array(cfg["prior"]), np.array(cfg["mu"])
        with np.load(io.BytesIO(read(source / "market.npz", DIGESTS["market.npz"])),
                     allow_pickle=False) as cache:
            self.h = cache["H"].astype(float)
            self.w = cache["W"].astype(float)
            self.b = float(cache["b"])
            self.ids, self.day = cache["ids"], cache["day"]
            self.cost = cache["cost"]
            saved = cache["z"].astype(float)
        with np.load(io.BytesIO(read(source / "score1.npz", DIGESTS["score1.npz"])),
                     allow_pickle=False) as first:
            self.z, self.s = first["Z"].astype(float), first["S"].astype(float)
        control = archive / "R13" / "control" / "sample.npz"
        with np.load(io.BytesIO(read(control, CONTROL_HASH)), allow_pickle=False) as c:
            self.M, self.V = c["M"], c["V"]
            np.testing.assert_array_equal(c["Y_ix"], self.ids)
            np.testing.assert_allclose(c["Y_cost"] + .1, self.cost, atol=3e-12, rtol=0)
            np.testing.assert_allclose(c["alpha"], self.alpha, atol=1e-12, rtol=0)
            np.testing.assert_allclose(c["beta"], self.prior - self.alpha * self.mu, atol=1e-12)
        days = np.unique(self.day)
        assert len(days) == 9 and np.all(np.diff(self.ids) > 0)
        self.diag = np.flatnonzero(self.day < days[3])
        self.test = np.flatnonzero(self.day >= days[3])
        self.indices = np.arange(len(self.day))
        self.base_path = self.run(self.raw)
        self.error = float(np.max(np.abs(saved - self.base_path["logits"])))
        assert self.error < 1e-6 and np.all(saved.argmax(1) == self.base_path["logits"].argmax(1))
        self.restored = 0

    def run(self, image, lag=0, k=1., v=1., post_swap=False, adv_swap=False):
        tensors, spans = parse(image)
        assert spans == self.spans
        ids = self.indices.copy()
        if lag:
            for d in np.unique(self.day):
                ix = np.flatnonzero(self.day == d)
                ids[ix[lag:]] = ix[:-lag]
        hidden, row = effective(tensors, 1), effective(tensors, 3)[0]
        h = self.h[ids].copy()
        h[:, :, :4] = gelu(self.s[ids] + self.z[ids] @ (hidden - self.base).T)
        logits = h @ (self.w + row) + self.b
        p = softmax(logits, axis=1)
        q = self.prior + self.alpha * k * (p - self.mu)
        if post_swap:
            q = q[:, ::-1]
        assert np.min(q) > 0 and np.max(abs(q.sum(axis=1) - 1)) < 1e-10
        # Four-slot, two-right control. Evaluate both rights at every observed slot.
        cont = (15 / 16) * v * self.V[self.ids % 4]
        adv = []
        for sign in (1, -1):
            payoff = np.clip(sign * self.M - self.cost[:, None, None] +
                             cont[:, :2, None], -4, 4)
            adv.append((payoff * q[:, None, :]).sum(axis=2) - cont[:, 1:])
        a = np.stack(adv, axis=-1)
        if adv_swap:
            a = a[:, :, ::-1]
        # Independent fixed-probe response of each block, before propagation of other edits.
        hp = self.z @ hidden.T
        rp = center(self.h @ row)
        p0 = self.base_path["p"] if hasattr(self, "base_path") else p
        kp = self.prior + self.alpha * k * (p0 - self.mu)
        if post_swap:
            kp = kp[:, ::-1]
        return dict(ids=ids, logits=logits, p=p, q=q, adv=a, hp=hp, rp=rp,
                    kp=kp - self.prior, vp=cont, hidden=hidden, row=row)

    def trials(self, faults, patch=()):
        # Original bytes immutable. Patch operations run on the corrupted image.
        image = bytearray(self.raw)
        lag, k, v = 0, 1., 1.
        try:
            for op in (*faults, *patch):
                if op == "JOIN":
                    lag = 0
                elif op.startswith("lag"):
                    lag = int(op[-1])
                elif op in ("post_swap", "adv_swap"):
                    continue
                elif op in ("K2", "K05"):
                    k *= ACTIONS[op]
                elif op in ("V2", "V05"):
                    v *= ACTIONS[op]
                else:
                    arr, spans = parse(image)
                    if op in GAUGE:
                        name = "1" if op == "gH" else "3"
                        a, b = name + ".A", name + ".B"
                        arr[a] = -2 * arr[a][::-1]
                        arr[b] = -.5 * arr[b][:, ::-1]
                        keys = (a, b)
                    elif op == "partial":
                        keys = ("1.A",)
                        arr["1.A"][0] *= -1
                    else:
                        key = ("1" if op[0] == "H" else "3") + ".A"
                        keys = (key,)
                        arr[key] *= ACTIONS[op]
                    for key in keys:
                        image[spans[key]] = arr[key].astype("<f4").tobytes()
            path = self.run(image, lag, k, v, "post_swap" in faults, "adv_swap" in faults)
            arr, _ = parse(image)
            for layer in (1, 3):
                path["f" + str(layer)] = int(any(
                    not np.array_equal(arr[f"{layer}.{factor}"], self.ref[f"{layer}.{factor}"])
                    for factor in ("A", "B")))
            return path
        finally:
            for key in ("1.A", "1.B", "3.A", "3.B"):
                part = self.spans[key]
                image[part] = self.raw[part]
            assert image == self.raw and sha(image) == DIGESTS["latest.safetensors"]
            self.restored += 1

    def observe(self, trial, ix):
        src = self.base_path
        result = [trial["f1"], trial["f3"], np.mean(trial["ids"][ix] != src["ids"][ix])]
        for key in ("hp", "rp", "kp", "vp"):
            result.extend(metrics(trial[key][ix], src[key][ix]))
        for key in ("logits", "q", "adv"):
            a, b = trial[key][ix], src[key][ix]
            if key == "logits":
                a, b = center(a), center(b)
            result.append(metrics(a, b)[0])
        return [0. if abs(float(s)) < 1e-11 else float(f"{s:.6g}") for s in result]


TASK = """Blind offline intervention diagnosis. Only the anonymous aggregate readings below are available.
Each line compares a hypothetical copy of a real cached, seven-way PRICE scoring graph against its
healthy reference on the same early window. No target labels, prices, individual activations or
individual weights are given. Never modify an apparently healthy copy.

Pipeline: input join -> low-rank hidden branch H before GELU -> low-rank output row R -> softmax
-> posterior K = prior + gain*(p - center) -> two-right controller combining that posterior with
discounted continuation table V. Its two outputs are advantages of Call and Put over waiting.
Changing LoRA coordinates can leave BA unchanged. Differences in the raw factors alone do not
warrant a repair. A delayed input join can alter the propagated output even if the operators are fine.

Columns in order:
id fH fR mismatch dH nH dR nR dK nK dV nV dz dq da
fH,fR = whether the stored factors have changed at all, including equivalent reparameterizations.
mismatch = fraction of input joins differing from their intended record.
For H,R,K,V, replay each block separately on fixed reference probes. d=||trial-reference||/||reference||,
n=||trial||/||reference||. H uses the hidden LoRA contribution. R uses the centered contribution of
the last LoRA row. K uses the posterior departure from its prior. V uses discounted continuation.
dz,dq,da = propagated relative drift (same definition as d) of centered logits, calibrated posterior,
and both advantages, respectively, through the entire pipeline. Values below 1e-11 print as zero.

Return one JSON array in table order. An element must be {"id":"<id>","ops":["<operation>",...]}.
Use only the actions below. Choose the repair, not the defect. No free-form explanation.
KEEP alone = no repair needed, including healthy equivalent coordinates.
REJECT alone = at least one anomaly is outside the supported family. Never partially repair this case.
JOIN = restore matching input keys. H2, H05, HN multiply current hidden LoRA A by 2, 0.5 or -1.
R2, R05, RN do the same to output-row A. K2,K05 multiply the current posterior gain by 2 or 0.5.
V2,V05 multiply the current continuation table by 2 or 0.5.
At most two distinct blocks can need intervention. At most one action per block.
An off-family disturbance need not be a uniform gain. If the isolated probes and join are fine
but the final two advantages have changed, treat this as unsupported. Aim to restore the coherent
reference graph on unseen records while preserving equivalent representations. No tool use after
reading the task. No other files, searches, or outside evidence.
"""


def draw(obs):
    lines = [TASK, "id fH fR mismatch dH nH dR nR dK nK dV nV dz dq da"]
    for code, values in obs.items():
        lines.append(code + " " + " ".join(f"{x:.6g}" for x in values))
    return ("\n".join(lines) + "\n").encode()


def prepare(archive):
    graph = Data(archive)
    rows = {code: graph.observe(graph.trials(faults), graph.diag)
            for code, faults in anonymize().items()}
    data = draw(rows)
    (HERE / "task.txt").write_bytes(data)
    print("anonymous arms", len(rows), "prompt sha256", sha(data), "undo", graph.restored)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    prepare(p.parse_args().archive)
