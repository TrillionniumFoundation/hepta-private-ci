"""Verified native templates and role-restricted learner inputs."""
from fractions import Fraction
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import tarfile
import numpy as np
from allocator import predict, sha, write


def read(path):
    return json.loads(Path(path).read_text())


def load_archive(archive, folder, expected):
    archive, folder = Path(archive), Path(folder)
    assert sha(archive) == expected
    folder.mkdir(exist_ok=False)
    with tarfile.open(archive) as tar:
        tar.extractall(folder, filter="data")
    manifest = read(folder / "MANIFEST.json")
    for filename, (length, digest) in manifest.items():
        path = folder / filename
        assert path.stat().st_size == length and sha(path) == digest, filename
    spec = importlib.util.spec_from_file_location("native_reference", folder / "independent/physical_reference.py")
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    refs = read(folder / "TARGETS.json")
    decoded = [native.read_output(folder / "media", r) for r in refs]
    with np.load(folder / "targets.npz", allow_pickle=False) as arrays:
        for j, (modalities, text) in enumerate(decoded):
            assert tuple(arrays["text"][j]) == text
            for kind, values in zip(("image", "audio", "video"), modalities):
                assert np.array_equal(arrays[kind][j].ravel(), values)
    gram = np.empty((64, 64))
    for i in range(64):
        ai, ti = decoded[i]
        for j in range(i + 1):
            aj, tj = decoded[j]
            distance = Fraction(sum(u != v for u, v in zip(ti, tj)))
            for a, b, scale in zip(ai, aj, (255, 32767, 255)):
                d = a - b
                distance += Fraction(int(d @ d), len(d) * scale * scale)
            value = sum(math.exp(-float(distance * band)) for band in (Fraction(1, 2), Fraction(50, 9), Fraction(50))) / 3
            gram[i, j] = gram[j, i] = value
    assert np.max(np.abs(np.diag(gram) - 1)) == 0
    assert np.linalg.eigvalsh(gram).min() > -2e-12
    return gram, native, dict(archive_sha256=sha(archive), members_verified=len(manifest),
                            native_templates_decoded=64, native_modalities_decoded=256,
                            minimum_gram_eigenvalue=float(np.linalg.eigvalsh(gram).min()))


def target(group):
    q = np.zeros(64)
    for row in group["observable_law"]:
        q[row["representative_config_id"]] += float(Fraction(*map(int, row["weight"])))
    assert abs(q.sum() - 1) < 1e-14
    return q


def score_vectors(p, q, gram):
    terminal = (1 / (1 + gram + 5 / 76)) @ q
    inverse = terminal / (1 + 3 * terminal / 16)
    delta = p - q
    return float(p @ inverse), float(delta @ gram @ delta)


def coefficients(row, model, gram, group):
    active = model["active"]
    prediction = predict(model, row["context"], row["mask"], gram[np.ix_(active, active)])
    p0, p1 = np.zeros(64), np.zeros(64)
    p0[active], p1[active] = prediction["p0"], prediction["p1"]
    d, q = p1 - p0, target(group)
    w0, r0 = score_vectors(p0, q, gram)
    w1, _ = score_vectors(p1, q, gram)
    return dict(index=row["index"], mass=float(Fraction(*map(int, group["input_mass"]))),
                W0=w0, delta_W=w1 - w0, R0=r0,
                L=float(2 * d @ gram @ (p0 - q)), D=float(d @ gram @ d))


def prepare(parent, gram, plan, inputs):
    parent, inputs = Path(parent), Path(inputs)
    inputs.mkdir(exist_ok=False)
    contexts = read(parent / "fit/CONTEXTS.json")
    folds = read(parent / "fit/FOLDS.json")
    models = {r["fold"]: r for r in read(parent / "fit/MODELS.json") if r["codebook"] == "train"}
    groups = {g["group_id"]: g for g in read(parent / "POSTERIOR.json")["groups"]}
    for fold in folds:
        k = fold["fold"]
        model = models[k]["model"]
        assert models[k]["fit"] == fold["fit"] and model["active"] == fold["fit_config"]
        assert set(fold["fit_config"]).isdisjoint(fold["test_config"])
        assert set(fold["dev_config"]).isdisjoint(fold["test_config"])
        dev = [contexts[i] for i in fold["dev"]]
        test = [contexts[i] for i in fold["test"]]
        fields = ("index", "context", "mask", "public_sha256")
        # TEST target laws are not included in this learner input, or in any model.
        restricted = dict(model=model, gram=gram[np.ix_(model["active"], model["active"])].tolist(),
                          dev_contexts=[{k: r[k] for k in fields} for r in dev],
                          test_contexts=[{k: r[k] for k in fields} for r in test],
                          dev_coefficients=[coefficients(r, model, gram, groups[r["group"]]) for r in dev])
        write(inputs / f"fold-{k}.json", restricted)
    write(inputs / "PROTOCOL.json", plan)
    write(inputs / "MANIFEST.json", {p.name: sha(p) for p in sorted(inputs.iterdir())})
