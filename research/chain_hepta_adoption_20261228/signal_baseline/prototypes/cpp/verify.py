"""Small deterministic CPU interoperability check. No training or external data."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from extract_fold import check, sha

DIM = 234
FLAGS = "-std=c++17 -O2 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -pedantic"
TOL = 1e-12


def synthetic(k, c, n, tie=False):
    # Integer grids divided by powers of two keep the synthetic bytes deterministic.
    rng = np.random.Generator(np.random.PCG64(10_000 * k + c))

    def grid(shape):
        return rng.integers(-1024, 1025, size=shape, dtype=np.int64) / 1024.0

    u, s = grid(9), 2 + grid(9)
    center, scale = grid(DIM), 1 + grid(DIM) / 2
    p = grid((k, DIM)) * 2
    w, b = grid((k, c)) / 4, grid(c) / 32
    if tie:
        w[:, 1:] = w[:, :1]
        b.fill(0)
    else:
        w[np.arange(c), np.arange(c)] += 1.5
    z = grid((n, DIM))
    z[:min(c, n)] = p[:min(c, n)]
    z[-1, :6] = [-8, -4, -3, 3, 4, 8]
    x = center + scale * z
    return (u, s, center, scale, p, w, b), x


def wire(arrays):
    return b"".join(np.asarray(a, "<f8").tobytes(order="C") for a in arrays)


def independent(arrays, x):
    # Use direct differences, independent of the norm expansion used by C++.
    _, _, center, scale, p, w, b = arrays
    y = np.clip((x - center) / scale, -4, 4)
    out = []
    for sample in y:
        d = np.mean(np.square(p - sample), axis=1)
        h = np.exp(-d)
        out.append(np.sum(((h + h**4) / 2)[:, None] * w, axis=0) + b)
    return np.asarray(out)


def compare(scores, expected):
    check(scores.shape == expected.shape, "shape agreement")
    check(np.isfinite(scores).all() and np.isfinite(expected).all(), "finite scores")
    error = np.max(np.abs(scores - expected), axis=1)
    check(np.max(error) <= TOL, "absolute numerical tolerance")
    labels, target = scores.argmax(axis=1), expected.argmax(axis=1)
    check(np.array_equal(labels, target), "top class")
    ordered = np.sort(expected, axis=1)
    gap = ordered[:, -1] - ordered[:, -2]
    separated = gap > 2 * error
    check(np.all(separated | (gap == 0)), "non-tied labels separated")
    return dict(max_absolute_error=float(max(error)), min_margin=float(min(gap)),
                first_max_agreements=int((labels == target).sum()),
                positive_margin_certified=int(separated.sum()), ties=int((gap == 0).sum()))


def execute(exe, fold, inputs, k, c, n, output):
    run = subprocess.run([exe, fold, inputs, str(k), str(c), output],
                         check=True, capture_output=True)
    check(json.loads(run.stdout) == dict(rows=n, prototypes=k, classes=c), "reader report")
    check(output.stat().st_size == n * c * 8, "wire size")
    return np.fromfile(output, dtype="<f8").reshape(n, c)


def load_helpers(reference):
    module_path = reference.resolve() / "members.py"
    spec = importlib.util.spec_from_file_location("reader_reference", module_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    check(Path(mod.signal.__file__).resolve() == reference.resolve() / "compact.py",
          "local reference module")
    return mod


def exercise(tmp, reference):
    exe = tmp / "score_fold"
    source = ROOT / "score_fold.cpp"
    subprocess.run(["g++", *FLAGS.split(), source, "-o", exe], check=True)
    adapter = load_helpers(reference) if reference else None
    origin = Path(adapter.signal.__file__) if adapter else Path(__file__)
    source_pin = sha(origin.read_bytes())
    cases = [(7, 3, 13, False), (456, 19, 5, False), (432, 12, 6, False), (5, 4, 3, True)]
    fixtures = [synthetic(*case) for case in cases]
    package = tmp / "model.bin"
    manifest = tmp / "manifest.json"
    frames = []
    with package.open("xb") as f:
        for ordinal, ((k, c, _, _), (arrays, _)) in enumerate(zip(cases, fixtures, strict=True)):
            raw = wire(arrays)
            frames.append(dict(fold=ordinal, offset=f.tell(), length=len(raw), sha=sha(raw),
                               prototypes=k, classes=c))
            f.write(raw)
    metadata = dict(frames=frames, data=sha(package.read_bytes()), source=source_pin,
                    format="fixed-signal-f64-le-v1")
    manifest.write_text(json.dumps(metadata, sort_keys=True, indent=1), encoding="ascii")
    pin = sha(manifest.read_bytes())
    loaded = adapter.load(tmp, pin) if adapter else None
    receipts = []
    for i, ((k, c, n, tie), (arrays, x)) in enumerate(zip(cases, fixtures, strict=True)):
        fold, desc, out = (tmp / f"{prefix}{i}.bin" for prefix in ("fold", "input", "out"))
        run = subprocess.run([sys.executable, "-ISBO", ROOT / "extract_fold.py", manifest,
                              package, pin, source_pin, str(i), fold], check=True, capture_output=True)
        check(json.loads(run.stdout) == frames[i], "selected member metadata")
        check(fold.read_bytes() == wire(arrays), "selected member bytes")
        desc.write_bytes(wire([x]))
        scores = execute(exe, fold, desc, k, c, n, out)
        labels = scores.argmax(axis=1)
        item = dict(**frames[i], rows=n, score_count=n * c, features_sha256=sha(desc.read_bytes()),
                    labels=labels.tolist(), independent=compare(scores, independent(arrays, x)))
        if tie:
            check((labels == 0).all() and (scores == scores[:, :1]).all(), "first tied index")
        if adapter:
            u, s, model = loaded[i]
            check(wire((u, s, *model)) == wire(arrays), "reference loader bytes")
            item["pinned_python"] = compare(scores, adapter.signal.scores(x, model))
        if i == 0:
            # The upstream axis scalers are already consumed when constructing descriptors.
            another = tmp / "other-axes.bin"
            another.write_bytes(wire((arrays[0] + 5, arrays[1] + 7, *arrays[2:])))
            extra = tmp / "same-descriptor-scores.bin"
            execute(exe, another, desc, k, c, n, extra)
            check(extra.read_bytes() == out.read_bytes(), "axis scaler independence")
            item["same_descriptor_axis_variant_byte_equal"] = True
        receipts.append(item)
    result = dict(schema="synthetic-fold-check-v1", source_sha256=sha(source.read_bytes()),
                  classifier_pin=source_pin, classifier="compact.py" if adapter else "verify.py",
                  manifest_sha256=pin, package_sha256=metadata["data"], package_bytes=package.stat().st_size,
                  descriptors=sum(row["rows"] for row in receipts),
                  scores=sum(row["score_count"] for row in receipts), tolerance=TOL, cases=receipts)
    if adapter:
        result["members_py_sha256"] = sha(Path(adapter.__file__).read_bytes())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="trusted local directory with members.py and compact.py")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        result = exercise(Path(tmp), parser.parse_args().reference)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
