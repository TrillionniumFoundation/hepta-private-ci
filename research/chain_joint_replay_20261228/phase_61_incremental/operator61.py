"""Three controlled updates on the public routing corpus. No activation or reward."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from scipy.linalg import solve_triangular
from scipy.sparse import csr_matrix

COMMIT = "878b8f9bbdd03b642ff9745283126232fa83210e"
PINS = {
    "calibration.json": "f55bb94b62b420e09f4d7664ec29741c08343cbf0e92c7ae5157b751138f1f1a",
    "consumer.json": "7c2acc284d33072f1d73cd1fabc2965dd12c8a09e21b32463ca411592b8f91de",
    "evaluation-bundle.json": "0c2329ade949a2e03314042e95c94da0bc6998c667f5975c0f0ef0906826a376",
    "evaluation_a.json": "5ece99bf78e5d17b2dfc30d34d169475ff755d50015879535f49bdb1eb90aa54",
    "evaluation_b.json": "7d7b97708eb1f60f647a4b9fc44d08abdd997449404460f64bb470198e009a7d",
    "model.json": "d139275f9dde1932e0aed71f7a1bff45fa8384d56017d0d1dcd13464e301b59c",
    "train.json": "2bb4fea35615e572bfca7d784141a7cb5078bd8bafe354b275806ede607248af"
}
TEST = ("evaluation_a", "evaluation_b", "consumer")
BLOCKS = ("train", "calibration", *TEST)
WIDTH = 16384
RIDGE = 0.25


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def put(path, data):
    with path.open("xb") as out:
        out.write(data)
    require(path.read_bytes() == data, path.name)


def read_checked(path):
    data = path.read_bytes()
    require(digest(data) == PINS[path.name], path.name)
    return json.loads(data)


def snippets(root, filenames):
    # Same boundaries, comment deletion and normalization as model_loop.corpus.
    result = {}
    for filename in sorted(filenames):
        raw = subprocess.check_output(["git", "show", COMMIT + ":" + filename], cwd=root, text=True)
        text = re.sub(r"(?m)^\s*//.*$", "", raw)
        positions = [m.start() for m in re.finditer(
            r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+[A-Za-z_]\w*", text)] or [0]
        for start, stop in zip(positions, positions[1:] + [len(text)]):
            part = text[start:stop][:4096]
            if len(part) >= 80:
                norm = re.sub(r"\s+", " ", part).strip()
                result[digest(norm.encode())] = norm
    return result


def lexical(texts, split):
    # No crate path, file name, task ID or partition ID in model features.
    ptr, ids, values = [0], [], []
    for text in texts:
        tokens = re.findall(r"[a-zA-Z_][a-zA-Z_0-9]*", text.lower())
        tokens = [t for t in tokens if not t.startswith("trnm") and t not in {"m00", "m04", "m10"}][:1024]
        if split:
            tokens = [v for t in tokens for v in t.split("_") if len(v) > 1
                      and not v.startswith("trnm") and v not in {"m00", "m04", "m10"}]
        counts = {}
        for word in tokens:
            key = int.from_bytes(hashlib.sha256(word.encode()).digest()[:2], "little") % WIDTH
            counts[key] = counts.get(key, 0) + 1
        cols = sorted(counts)
        ids.extend(cols)
        a = np.log1p([counts[k] for k in cols])
        values.extend(a / max(np.linalg.norm(a), 1e-12))
        ptr.append(len(ids))
    return csr_matrix((values, ids, ptr), shape=(len(texts), WIDTH))


def gram(block, ordered):
    native = np.asarray([r["x"][:-1] for r in ordered], dtype=np.float64)
    native /= np.maximum(np.linalg.norm(native, axis=1, keepdims=True), 1e-12)
    x = native @ native.T
    terms = [block[r["source_content_sha256"]] for r in ordered]
    unigram, parts = lexical(terms, False), lexical(terms, True)
    u = (unigram @ unigram.T).toarray()
    v = (parts @ parts.T).toarray()
    mix = 0.50 * u + 0.25 * v + 0.25 * x
    return {"signed_256": x, "lexical": u, "mixture": mix,
            "quadratic": 0.5 * (mix + mix * mix)}


def schedule(rows):
    # Whole files are assigned before fitting. Labels only stratify train files.
    labels = {}
    for row in rows:
        require(labels.setdefault(row["file"], row["label"]) == row["label"], "file label")
    rounds = {}
    for label in range(3):
        files = sorted((k for k in labels if labels[k] == label),
                       key=lambda k: digest(("batch61/" + k).encode()))
        for i, file in enumerate(files):
            rounds[file] = i % 3
    groups = [[r for r in rows if rounds[r["file"]] == i] for i in range(3)]
    require(all({r["label"] for r in group} == {0, 1, 2} for group in groups), "training support")
    return groups


def solve(lower, y):
    mid = solve_triangular(lower, y, lower=True)
    return solve_triangular(lower.T, mid, lower=False)


def extend(previous, full):
    if previous is None:
        return np.linalg.cholesky(full)
    i = len(previous)
    cross = solve_triangular(previous, full[:i, i:], lower=True)
    delta = np.linalg.cholesky(full[i:, i:] - cross.T @ cross)
    result = np.zeros_like(full)
    result[:i, :i] = previous
    result[i:, :i] = cross.T
    result[i:, i:] = delta
    return result


def fit(root, data, out):
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == COMMIT, "revision")
    inputs = {k: read_checked(data / (k + ".json")) for k in BLOCKS}
    files, ids, content = set(), set(), set()
    for rows in inputs.values():
        names = set(r["file"] for r in rows)
        require(not names & files, "overlap by file")
        files |= names
        for row in rows:
            require(row["id"] not in ids and row["source_content_sha256"] not in content, "exact overlap")
            ids.add(row["id"])
            content.add(row["source_content_sha256"])
    batches = schedule(inputs["train"])
    train = [r for batch in batches for r in batch]
    test = [{k: row[k] for k in ("id", "x", "source_content_sha256")}
            for part in TEST for row in inputs[part]]
    require(len(test) == 784 and len(train) == 1376, "input lengths")
    kernels = gram(snippets(root, files), train + test)
    all_rows = [r["id"] for r in test]
    require(len(set(all_rows)) == len(all_rows), "test order")
    results = {"source": COMMIT, "training_sizes": [len(b) for b in batches],
               "file_counts": [len({r["file"] for r in b}) for b in batches],
               "order": digest(canonical(all_rows)), "primary": "quadratic", "curves": {}}
    out.mkdir(mode=0o700)
    for name, kernel in kernels.items():
        lower, records, end = None, [], 0
        for generation, batch in enumerate(batches, 1):
            end += len(batch)
            matrix = kernel[:end, :end] + RIDGE * np.eye(end)
            lower = extend(lower, matrix)
            # Class balancing is learned from this prefix only, using a uniform target prior.
            label = np.array([r["label"] for r in train[:end]], dtype=np.int64)
            y = np.eye(3)[label] * (end / (3 * np.bincount(label)))
            alpha = solve(lower, y)
            fresh = solve(np.linalg.cholesky(matrix), y)
            q = kernel[len(train):, :end]
            predicted = np.argmax(q @ alpha, axis=1)
            error = float(np.max(np.abs(q @ (alpha - fresh))))
            residual = float(np.max(np.abs(matrix @ alpha - y)))
            require(residual < 1e-8 and error < 1e-8, "residual")
            require(np.array_equal(predicted, np.argmax(q @ fresh, axis=1)), "fresh labels")
            state = out / (name + "-" + str(generation) + ".npy")
            with state.open("xb") as stream:
                np.save(stream, alpha, allow_pickle=False)
            records.append({"n": end, "generation": generation, "bytes": state.stat().st_size,
                            "state": digest(state.read_bytes()), "prediction": predicted.tolist(),
                            "fresh_error": error, "residual": residual})
        results["curves"][name] = records
    put(out / "predictions.json", canonical(results))
    print("fixed", digest(canonical(results)), results["training_sizes"], results["file_counts"])


def replay(root, data, out, expected):
    frozen = (out / "predictions.json").read_bytes()
    require(digest(frozen) == expected, "predictions pin")
    saved = json.loads(frozen)
    groups = {k: read_checked(data / (k + ".json")) for k in BLOCKS}
    train = [r for batch in schedule(groups["train"]) for r in batch]
    test = [r for p in TEST for r in groups[p]]
    require(saved["order"] == digest(canonical([r["id"] for r in test])), "paired order")
    files = {r["file"] for r in train + test}
    kernels = gram(snippets(root, files), train + test)
    for key, kernel in kernels.items():
        for generation in (3, 2, 1, 2, 3):
            record = saved["curves"][key][generation - 1]
            state = out / (key + "-" + str(generation) + ".npy")
            require(digest(state.read_bytes()) == record["state"], "stored coefficients")
            alpha = np.load(state, allow_pickle=False)
            require(alpha.shape == (record["n"], 3), "prefix shape")
            result = np.argmax(kernel[len(train):, :len(alpha)] @ alpha, axis=1)
            require(result.tolist() == record["prediction"], "cold prefix replay")
    print("numerical replay", len(kernels) * 5, len(test), expected)


def score(data, out, expected):
    frozen = (out / "predictions.json").read_bytes()
    require(digest(frozen) == expected, "scores pin")
    saved = json.loads(frozen)
    test = [r for part in TEST for r in read_checked(data / (part + ".json"))]
    require(saved["order"] == digest(canonical([r["id"] for r in test])), "order")
    labels = np.asarray([r["label"] for r in test])
    partition = np.asarray([r["split"] for r in test])
    source_files = sorted({r["file"] for r in test})
    clusters = np.array([source_files.index(r["file"]) for r in test])
    def metric(correct):
        return {"correct": int(correct.sum()), "macro_file": float(
            np.mean([correct[clusters == j].mean() for j in range(len(source_files))])),
            "by_partition": [int(correct[partition == part].sum()) for part in TEST]}
    scores, hits = {}, {}
    for name, rounds in saved["curves"].items():
        hits[name] = [np.asarray(r["prediction"]) == labels for r in rounds]
        scores[name] = [metric(hit) for hit in hits[name]]
        for previous, current, row in zip(hits[name], hits[name][1:], scores[name][1:]):
            row.update(gained=int((current & ~previous).sum()), lost=int((~current & previous).sum()))
    contrasts = {}
    focus = hits["quadratic"][-1]
    for name, rounds in hits.items():
        contrasts[name] = [int((focus & ~rounds[-1]).sum()), int((~focus & rounds[-1]).sum())]
    result = {"scores": scores, "paired_final": contrasts, "tasks": len(labels), "files": len(source_files),
              "prediction_pin": expected, "future_window": False, "decision": "NO_UPDATE"}
    put(out / "scores.json", canonical(result))
    print(canonical(result).decode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["fit", "replay", "score"])
    parser.add_argument("root", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--pin")
    opt = parser.parse_args()
    if opt.action == "fit":
        fit(opt.root, opt.data, opt.out)
    elif opt.action == "replay":
        replay(opt.root, opt.data, opt.out, opt.pin)
    else:
        score(opt.data, opt.out, opt.pin)
