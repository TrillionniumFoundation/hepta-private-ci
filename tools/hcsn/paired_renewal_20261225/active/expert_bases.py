"""Equal transfer edits on ordinary neural networks and fully gradient-free bases."""

from pathlib import Path
import sys, json, hashlib, zipfile, math
import numpy as np
import torch
from byte_net import raw, split
from byte_direct import learn
from book_transfer import books, as_panel, adapt, neural, sparse, restore
from sparse_write import compile_table, Table, BYTE_CAP, COEFF_BYTES

NAMES = ["hybrid", "cross", "gru", "recency", "local", "two", "four", "small"]


def extract(inputs, archive):
    with zipfile.ZipFile(archive) as z:
        b = z.read("gutenberg/" + inputs["book"] + ".txt")
        if len(b) < 32770 + 4097:
            raise ValueError("data overlap")
        suffix = bytes(u if u < 128 else 63 for u in b[-4097:])
        inputs["tail_sha256"] = hashlib.sha256(suffix).hexdigest()
        inputs["separation"] = len(b) - 32770 - 4097
        return as_panel(suffix)


def posterior(a, b, data):
    from scipy.special import logsumexp

    y = data[1].numpy().ravel()
    left = a[np.arange(len(y)), y]
    right = b[np.arange(len(y)), y]
    target = np.stack([left, right, np.logaddexp(left, right) - math.log(2)], 1)
    measures = {"half": dict(bpb=float(-target[:, 2].mean() / math.log(2)), correct=0)}
    weights = {"half": np.full(len(y), 0.5)}
    for key, n in [("whole", len(y)), ("window", 64)]:
        logs = target.reshape(-1, n, 3).cumsum(1)
        history = np.zeros_like(logs)
        history[:, 1:] = logs[:, :-1]
        post = np.exp(history - logsumexp(history, axis=-1, keepdims=True))
        fraction = (post[:, :, 0] + 0.5 * post[:, :, 2]).ravel()
        mass = (post[:, :, 1] + 0.5 * post[:, :, 2]).ravel()
        predicted = (
            np.log(fraction * np.exp(left) + mass * np.exp(right)).reshape(-1, n).sum(1)
        )
        if (
            np.max(abs(predicted - logsumexp(logs[:, -1], axis=1) + math.log(3)))
            > 1.0e-7
        ):
            raise ArithmeticError("mixture identity")
        weights[key] = fraction
        measures[key] = dict(
            correct=0,
            blocks=len(logs),
            bpb=float(-predicted.sum() / len(y) / math.log(2)),
        )
    for j in range(0, len(y), 1024):
        x = slice(j, j + 1024)
        h, k = np.exp(a[x]), np.exp(b[x])
        for name, w in weights.items():
            prob = w[x, None] * h + (1 - w[x, None]) * k
            measures[name]["correct"] += int((prob.argmax(1) == y[x]).sum())
    return measures


def all_runs(source, archive, folder):
    torch.set_num_threads(1)
    train, _, old = split(raw(source), "cpu")
    train = bytes(train.tolist())
    full = compile_table(
        learn(np.frombuffer(train[:-1], "u1"), np.frombuffer(train[1:], "u1"))
    )
    counts = dict(
        two=full.truncate(2),
        four=full,
        small=Table.unpack(full.under(BYTE_CAP - COEFF_BYTES, "yield").pack()),
    )
    ordinary = restore(folder)
    if set(NAMES) - set(counts) - set(ordinary):
        raise ValueError("names")

    def calc(name, inputs):
        return (
            sparse(counts[name], inputs)
            if name in counts
            else neural(ordinary[name], inputs)
        )

    checked = {
        r["book"]: r
        for r in json.loads(Path("book_transfer.json").read_text())["records"]
    }
    out = dict(
        original={},
        count_parameters={
            k: dict(
                bytes=sum(
                    a.nbytes for a in (v.bias, v.codes, v.ptr, v.labels, v.values)
                )
                if k != "small"
                else v.footprint(),
                weights=len(v.values) + 128,
            )
            for k, v in counts.items()
        },
        neural_parameters={
            k: sum(p.numel() for p in ordinary[k].parameters())
            for k in NAMES
            if k in ordinary
        },
        records=[],
    )
    for info, support, query in books(archive, train):
        ref = checked[info["book"]]
        suffix = extract(info, archive)
        edit, meta = adapt(support)
        assert meta["sha256"] == ref["updates"]["direct"]["sha256"]
        row = dict(
            book=info["book"],
            author=info["author"],
            sha256=info["tail_sha256"],
            gap=info["separation"],
            bytes=meta["bytes"],
        )
        for key, data in [("old", old), ("query", query), ("tail", suffix)]:
            b, expert = sparse(edit, data)
            row[key] = {"expert": [expert["bpb"], expert["correct"]]}
            for name in NAMES:
                a, p = calc(name, data)
                if key == "old":
                    last = out["original"].setdefault(name, p["bpb"])
                    if last != p["bpb"]:
                        raise ArithmeticError("nonstationary")
                tests = posterior(a, b, data)
                if key == "query":
                    assert abs(ref["frozen"][name]["bpb"] - p["bpb"]) < 1e-10
                if key != "tail" and name == "hybrid":
                    for method, r in tests.items():
                        v = ref["updates"]["direct"][
                            "test" if key == "query" else "old"
                        ][method]
                        assert abs(v["bpb"] - r["bpb"]) < 1.0e-10
                for k in ["whole", "window"]:
                    if (
                        tests[k]["bpb"] - p["bpb"]
                        > tests[k]["blocks"] * math.log2(3) / p["n"] + 1.0e-10
                    ):
                        raise ArithmeticError("interference")
                row[key][name] = {
                    k: [r["bpb"], r["correct"]]
                    for k, r in {"fixed": p, **tests}.items()
                }
        out["records"].append(row)
        work = Path(folder) / "transfer_progress.json"
        temp = work.with_suffix(".next")
        temp.write_text(json.dumps(out, allow_nan=False) + "\n")
        temp.replace(work)
        print(
            row["book"],
            *(round(row["tail"][m]["window"][0], 4) for m in NAMES),
            flush=True,
        )
    return out


if __name__ == "__main__":
    out = all_runs(*sys.argv[1:])
    Path("expert_bases.json").write_text(
        json.dumps(out, allow_nan=False, separators=(",", ":")) + "\n"
    )
