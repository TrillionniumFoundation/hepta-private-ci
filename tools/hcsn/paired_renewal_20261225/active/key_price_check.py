"""Check the real HIA detector at every prefix against token matching and the price gate."""

from pathlib import Path
import tempfile
import sys
import json
from time import perf_counter
import hashlib
import numpy as np
import torch

from external_select import load, parts
from vocab_model import Backbone
from native_check import build
from packed_check import invoke
from subject_gate import geometry, keys
from key_price_src import D, Q, LOWER, PRICE, generate
from quotes import boundary, Q0, DQ


def negative(f, levels):
    x = np.zeros(D, dtype="<i8")
    m = np.array([*levels, *x], dtype="<i8")
    dst = np.empty(1, dtype="<i8")
    results = [
        int(invoke(f, x, m, dst, short)) for short in ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    ]
    bad = m.copy()
    bad[1] = bad[0]
    results.append(int(invoke(f, x, bad, dst)))
    for a in [1, Q + 1]:
        x[0] = a
        results.append(int(invoke(f, x, m, dst)))
    assert results == [255] * 6
    return results


def run(assembler, folder, src, cache):
    torch.set_num_threads(1)
    m = Backbone(folder)
    records = json.loads(Path("known_cases.json").read_text())
    data = load(src)
    subjects = [parts(data[r["id"]])[1] for n in ("known", "fresh") for r in records[n]]
    vectors, identity = geometry(m, subjects)
    quantized = (vectors * Q).round().long().numpy()
    floor = (identity["min_squared"] ** 0.5 - D**0.5 / Q) ** 2
    assert floor > LOWER / Q**2 > identity["cutoff"] and abs(quantized).max() <= Q
    levels = (
        (boundary(torch.tensor([Q0 - DQ / 2, Q0], dtype=torch.float64)) * PRICE)
        .round()
        .long()
        .tolist()
    )
    report = dict(
        cutoff=LOWER / Q**2, distance_floor=floor, levels=levels, source=identity
    )
    with tempfile.TemporaryDirectory() as tmp:
        f, meta = build(assembler, Path(tmp), "keyprice.hepta", generate, "keyprice")
        report.update(object=meta, invalid=negative(f, levels))
        for tag in ("known", "fresh"):
            history = hashlib.sha256()
            reference = json.loads((cache / (tag + "_routed.json")).read_text())
            assert reference["geometry"] == identity
            frames, words, calls, queries, seconds = 0, 0, 0, 0, 0.0
            max_seq, max_key = 0, 0
            for row, c in zip(records[tag], reference["rows"], strict=True):
                assert row["id"] == c["id"]
                p, subject, _, _, _, paraphrases, neighbors = parts(data[row["id"]])
                desc = keys(m, subject)
                cases = (
                    [p]
                    + [q + p for q in m.tasks["train_prefixes"]]
                    + m.tasks["dev_preservation"]
                    + [p, *paraphrases, *neighbors]
                )
                labels = c["dev_gate"]["exact"] + c["test_gate"]["exact"]
                packed = [
                    np.r_[np.array(levels, dtype="<i8"), quantized[list(k)].flatten()]
                    for k in desc
                ]
                for raw, answer in zip(cases, labels, strict=True):
                    ids = m.encode(raw)
                    x = quantized[ids].copy(order="C")
                    n = len(ids)
                    frames += n
                    queries += 1
                    max_seq = max(max_seq, n)
                    state = np.zeros(n, dtype=bool)
                    for k, memory in zip(desc, packed, strict=True):
                        length = len(k)
                        max_key = max(max_key, length)
                        expected = np.maximum.accumulate(
                            np.array(
                                [
                                    tuple(ids[i - length + 1 : i + 1]) == k
                                    if i + 1 >= length
                                    else False
                                    for i in range(n)
                                ]
                            )
                        )
                        actual = np.empty(n, dtype="<i8")
                        start = perf_counter()
                        code = invoke(f, x, memory, actual)
                        seconds += perf_counter() - start
                        if code or not np.array_equal(
                            actual, np.where(expected, levels[1], levels[0])
                        ):
                            raise ArithmeticError(row["id"], code)
                        state |= actual == levels[1]
                        calls += 1
                        words += n
                        history.update(actual.tobytes())
                    assert int(state[-1]) == answer
            report[tag] = dict(
                frames=frames,
                queries=queries,
                price_words=words,
                calls=calls,
                max_key=max_key,
                max_seq=max_seq,
                seconds=seconds,
                sha=history.hexdigest(),
                mismatch=0,
            )
    return report


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=1, allow_nan=False))
