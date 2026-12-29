"""Generate deterministic window and head fixtures, then check two native consumers."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np


HERE = Path(__file__).resolve().parent
OPTIONS = "-std=c++17 -O2 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -pedantic"
EXPECTED_READER = "4f33bb20f436229e0bf8c0756bc9e0060a704a920f600f416ba7e813488ee739"
DESC_TOL = 1e-10
SCORE_TOL = 1e-11
PARTS = {
    "mean": (0, 12), "rms_log": (12, 24), "difference_log": (24, 36),
    "spectrum_log": (36, 108), "lag": (108, 168), "channel_pair": (168, 234),
}


def check(condition, description):
    if not condition:
        raise ValueError(description)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def synthetic():
    rng = np.random.Generator(np.random.PCG64(125090234))
    means = np.arange(-4, 5, dtype=np.float64) / 8
    scales = np.arange(3, 12, dtype=np.float64) / 8

    def noise(n):
        return rng.integers(-4096, 4097, size=(n, 125, 9), dtype=np.int64) / 4096.0

    constant = np.zeros((2, 125, 9))
    constant[1] = np.linspace(-2, 2, 9)
    mixed = noise(2)
    mixed[0, :, [0, 1, 2, 7]] = 0.5
    mixed[1, :, [0, 3, 6]] = -0.625
    small = noise(3) * np.array([2.0**-17, 2.0**-13, 2.0**-10])[:, None, None]
    small[1] += 0.125
    large = noise(2) * 12
    large[0, :5] = np.array([-6, -5, 0, 5, 6])[:, None]
    # Quantize tones before converting to raw units to stabilize fixture bytes.
    bins = np.array([[1, 2, 3, 4, 7, 8, 15, 16, 31],
                     [32, 33, 61, 62, 16, 30, 8, 10, 1],
                     [5, 9, 12, 19, 23, 38, 47, 52, 60]])
    phase = (2 * np.pi / 125) * np.arange(125)[None, :, None] * bins[:, None, :]
    tones = np.rint(32768 * np.sin(phase)) / 16384
    groups = {"varying": noise(4) * 3, "constant": constant, "mixed_constant": mixed,
              "small_range": small, "clip_and_boundary": large, "bin_edges": tones}
    windows = (np.concatenate(list(groups.values())) * scales + means).astype("<f4")

    # Fixed log-energy profiles produce distinct winners without fitting the windows.
    center = np.zeros(234)
    center[12:108] = -4
    spread = np.ones(234)
    spread[12:108] = 2
    p = np.zeros((7, 234))
    p[0, 12:108] = -2.50
    p[1, 12:108] = 0.75
    p[2, 12:108] = 1.50
    p[3, 12:108] = -2.00
    p[3, 12:36] = 1.25
    p[4:] = rng.integers(-1024, 1025, size=(3, 234)) / 1024.0
    weights = np.vstack((np.eye(4), rng.integers(-16, 17, size=(3, 4)) / 1024.0))
    bias = np.array([0.0, 0.0, 0.0, 0.0])
    fold = (means, scales, center, spread, p, weights, bias)
    return windows, fold, {name: len(part) for name, part in groups.items()}


def normalize(windows, mu, scale):
    centered = np.asarray(windows, np.float64) - mu
    z = centered / scale
    return (np.minimum(5, np.maximum(-5, z)) / 5).astype("<f4"), z


def numpy_describe(normal):
    result = []
    for row in normal.astype(np.float64):
        lengths = np.linalg.norm(row.reshape(125, 3, 3), axis=2)
        signals = np.column_stack([row, lengths])
        means = signals.mean(axis=0)
        deviations = signals - means
        rms = np.linalg.norm(deviations, axis=0) / np.sqrt(125)
        differences = np.linalg.norm(np.diff(signals, axis=0), axis=0) / np.sqrt(124)
        values = [means, np.log(0.0001 + rms), np.log(0.0001 + differences)]
        frequencies = np.fft.rfft(deviations, axis=0)
        for start in (1, 2, 4, 8, 16, 32):
            group = frequencies[start:min(2 * start, 63)]
            energy = np.linalg.norm(group, axis=0) * np.sqrt(2) / 125
            values.append(np.log(0.0001 + energy))
        adjusted = deviations / np.maximum(rms, 0.0001)
        for shift in (1, 4, 8, 16, 32):
            total = np.einsum("ij,ij->j", adjusted[shift:], adjusted[:-shift])
            values.append(total / (125 - shift))
        pairs = [adjusted[:, i].dot(adjusted[:, j]) / 125
                 for i in range(12) for j in range(i + 1, 12)]
        result.append(np.concatenate([*values, pairs]))
    return np.asarray(result)


def numpy_score(features, fold):
    _, _, center, spread, points, weights, offsets = fold
    z = np.clip((features - center) / spread, -4, 4)
    distance = np.square(z[:, None] - points).mean(axis=2)
    base = np.exp(-distance)
    return ((base + base**4) / 2).dot(weights) + offsets


def checked_error(observed, reference, tolerance):
    check(observed.shape == reference.shape, "matrix shape")
    errors = np.abs(observed - reference)
    check(np.isfinite(errors).all() and np.max(errors) <= tolerance, "absolute tolerance")
    return errors


def compare(features, output, expected, scores, partitions):
    ferr = checked_error(features, expected, DESC_TOL)
    serr = checked_error(output, scores, SCORE_TOL)
    labels = np.argmax(output, axis=1)
    check(np.array_equal(labels, np.argmax(scores, axis=1)), "class agreement")
    check(len(np.unique(labels)) >= 2, "exercise multiple classes")
    sorted_scores = np.sort(scores, axis=1)
    margin = sorted_scores[:, -1] - sorted_scores[:, -2]
    check(np.all(margin > 2 * serr.max(axis=1)), "observed per-row winner margin")
    groups = {}
    cursor = 0
    for name, count in partitions.items():
        rows = slice(cursor, cursor + count)
        groups[name] = dict(rows=count, feature_abs_max=float(ferr[rows].max()),
                            score_abs_max=float(serr[rows].max()), labels=labels[rows].tolist())
        cursor += count
    check(cursor == len(features), "row accounting")
    return dict(feature_abs_max=float(ferr.max()), score_abs_max=float(serr.max()),
                matched_labels=len(labels), min_margin=float(margin.min()),
                max_by_feature={name: float(ferr[:, lo:hi].max()) for name, (lo, hi) in PARTS.items()},
                groups=groups)


def run_json(*argv):
    process = subprocess.run(argv, check=True, capture_output=True)
    return json.loads(process.stdout)


def frame_bytes(fold):
    return b"".join(np.asarray(x, "<f8").tobytes() for x in fold)


def check_reference(path, tmp, fold, normal, features, output, partitions):
    spec = importlib.util.spec_from_file_location("fixture_loader", path / "members.py")
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    check(Path(loader.signal.__file__).resolve() == (path / "compact.py").resolve(), "reference path")
    source = digest((path / "compact.py").read_bytes())
    content = frame_bytes(fold)
    frame = dict(fold=0, offset=0, length=len(content), sha=digest(content),
                 prototypes=len(fold[4]), classes=len(fold[-1]))
    manifest = dict(format="fixed-signal-f64-le-v1", source=source, frames=[frame], data=frame["sha"])
    raw = json.dumps(manifest, indent=1, sort_keys=True).encode("ascii")
    (tmp / "manifest.json").write_bytes(raw)
    [(mu, scales, model)] = loader.load(tmp, digest(raw))
    check(frame_bytes((mu, scales, *model)) == content, "reference fold bytes")
    expected = loader.signal.descriptors(normal)
    scores = loader.signal.scores(expected, model)
    same_input = loader.signal.scores(features, model)
    result = compare(features, output, expected, scores, partitions)
    result.update(compact_sha256=source, members_sha256=digest((path / "members.py").read_bytes()),
                  score_abs_max_on_cpp_features=float(checked_error(output, same_input, SCORE_TOL).max()))
    return result


def exercise(tmp, reader, reference):
    descriptor = HERE / "describe_fold.cpp"
    check(digest(reader.read_bytes()) == EXPECTED_READER, "expected score_fold.cpp source")
    for source, binary in ((reader, "score"), (descriptor, "describe")):
        subprocess.run(["g++", *OPTIONS.split(), source, "-o", tmp / binary], check=True)
    windows, fold, partitions = synthetic()
    n, k, c = len(windows), len(fold[4]), len(fold[-1])
    raw, member = tmp / "windows.f32", tmp / "model.bin"
    extracted, normalized, scores = tmp / "features.f64", tmp / "normalized.f32", tmp / "scores.f64"
    windows.tofile(raw)
    member.write_bytes(frame_bytes(fold))
    check(run_json(tmp / "describe", member, raw, extracted, normalized) ==
          dict(rows=n, features=234), "descriptor metadata")
    check(run_json(tmp / "score", member, extracted, str(k), str(c), scores) ==
          dict(rows=n, classes=c, prototypes=k), "score metadata")
    normal, z = normalize(windows, fold[0], fold[1])
    check(normalized.read_bytes() == normal.tobytes(), "serialized FP32 normalization")
    check(extracted.stat().st_size == n * 1872 and scores.stat().st_size == n * c * 8, "array sizes")
    features = np.fromfile(extracted, "<f8").reshape(n, 234)
    output = np.fromfile(scores, "<f8").reshape(n, c)
    # Keep the order but change process boundaries, omitting the optional diagnostic file.
    fragments = []
    for i, segment in enumerate(np.array_split(windows, [1, 7, 13])):
        segment.tofile(tmp / f"split-{i}.f32")
        out = tmp / f"split-{i}.f64"
        check(run_json(tmp / "describe", member, tmp / f"split-{i}.f32", out) ==
              dict(rows=len(segment), features=234), "split metadata")
        fragments.append(out.read_bytes())
    check(b"".join(fragments) == extracted.read_bytes(), "descriptor split agreement")
    expected = numpy_describe(normal)
    result = dict(schema="fold-window-check-v1", reader_sha256=EXPECTED_READER,
                  describe_sha256=digest(descriptor.read_bytes()), member_sha256=digest(member.read_bytes()),
                  windows_sha256=digest(raw.read_bytes()), normalized_sha256=digest(normalized.read_bytes()),
                  feature_tolerance=DESC_TOL, score_tolerance=SCORE_TOL, prototypes=k, classes=c, rows=n,
                  normalized_fp32_values=normal.size, normalized_byte_matches=normal.nbytes,
                  feature_sha256=digest(extracted.read_bytes()), score_sha256=digest(scores.read_bytes()),
                  clipped_low=int((z < -5).sum()),
                  clipped_high=int((z > 5).sum()), at_limits=int((np.abs(z) == 5).sum()),
                  feature_count=features.size, score_count=output.size, split_byte_equal=True,
                  independent=compare(features, output, expected, numpy_score(expected, fold), partitions))
    if reference:
        result["pinned_python"] = check_reference(reference, tmp, fold, normal, features, output, partitions)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reader", type=Path, default=HERE.parent / "recap232" / "score_fold.cpp")
    parser.add_argument("--reference", type=Path, help="Trusted local reference module directory")
    parser.add_argument("--export", type=Path, help="New directory for synthetic inputs and outputs")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE) as directory:
        result = exercise(Path(directory), args.reader, args.reference)
        if args.export:
            args.export.mkdir(mode=0o700)
            for name in ("windows.f32", "model.bin", "normalized.f32", "features.f64", "scores.f64"):
                with (args.export / name).open("xb") as saved:
                    saved.write((Path(directory) / name).read_bytes())
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
