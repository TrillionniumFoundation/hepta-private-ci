"""SOURCE ONLY candidate: fixed real MNIST test data to x128/target64.

No downloader, model, sampler, training, or test-result-driven selection.
Integer area sums are followed explicitly by binary64 division and float32 cast.
"""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import stat
import struct
import sys

import numpy as np

COUNT, SEED, ID_BASE = 10000, 20261220, 2000000
PINS = {
    "images": ("t10k-images-idx3-ubyte.gz", 1648877,
               "8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6",
               (2051, COUNT, 28, 28)),
    "labels": ("t10k-labels-idx1-ubyte.gz", 4542,
               "f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6",
               (2049, COUNT)),
}


def require(condition, name):
    if not bool(condition):
        raise ValueError(name)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_pinned(path, kind):
    name, size, expected, header = PINS[kind]
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size == size,
            "compressed_file_kind_or_length_" + kind)
    compressed = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, k) == getattr(after, k) for k in fields),
            "input_changed_during_read_" + kind)
    require(len(compressed) == size and digest(compressed) == expected,
            "compressed_sha256_" + kind)
    payload_size = COUNT * (28 * 28 if kind == "images" else 1)
    total = 4 * len(header) + payload_size
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
        raw = stream.read(total + 1)
    require(len(raw) == total, "idx_exact_decompressed_length_" + kind)
    require(struct.unpack(">" + "I" * len(header), raw[:4 * len(header)]) == header,
            "idx_magic_dimensions_" + kind)
    value = np.frombuffer(raw, dtype=np.uint8, offset=4 * len(header)).copy()
    value = value.reshape((COUNT, 28, 28) if kind == "images" else (COUNT,))
    if kind == "labels":
        require((value <= 9).all(), "label_range")
    return value, dict(filename=name, bytes=size, sha256=expected,
                       decompressed_bytes=total, decompressed_sha256=digest(raw))


def area_targets(images):
    require(images.shape == (COUNT, 28, 28) and images.dtype == np.uint8,
            "area_input_layout")
    weights = np.array([[max(0, min(2*i+2, 7*a+7)-max(2*i, 7*a))
                         for i in range(28)] for a in range(8)], dtype=np.int64)
    require((weights.sum(axis=1) == 7).all(), "area_axis_mass")
    out = np.empty((COUNT, 64), dtype="<f4")
    for a in range(8):
        ii = np.flatnonzero(weights[a])
        for b in range(8):
            jj = np.flatnonzero(weights[b])
            block = images[:, ii[:, None], jj[None, :]].astype(np.int64)
            numerator = (block * weights[a, ii][None, :, None]
                         * weights[b, jj][None, None, :]).sum(axis=(1, 2), dtype=np.int64)
            require(((numerator >= 0) & (numerator <= 12495)).all(), "area_range")
            out[:, 8*a+b] = (numerator.astype(np.float64) / np.float64(12495)).astype("<f4")
    return out, weights.tolist()


def fixed_corruptions(target):
    require(target.shape == (COUNT, 64) and target.dtype == np.dtype("<f4"),
            "corruption_target_layout")
    ids = np.arange(ID_BASE, ID_BASE + COUNT, dtype="<i8")
    x, sigma = np.empty((COUNT, 128), dtype="<f4"), np.empty(COUNT, dtype="<f4")
    for row, sample_id in enumerate(ids):
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([SEED, int(sample_id)])))
        sd = (0.05, 0.2, 0.4)[int(rng.integers(3))]
        noisy = np.clip(target[row] + rng.normal(0.0, sd, 64), 0.0, 1.0)
        visible = rng.random(64) >= 0.3
        x[row, :64], x[row, 64:], sigma[row] = noisy * visible, visible, sd
    require(np.isfinite(x).all() and ((x >= 0) & (x <= 1)).all(), "input_range")
    return x, ids, sigma


def array_identity(value):
    return dict(shape=list(value.shape), dtype=value.dtype.str,
                payload_sha256=digest(np.ascontiguousarray(value).tobytes()))


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def prepare(images_path, labels_path, output):
    require(platform.python_version() == "3.14.4" and np.__version__ == "2.3.5"
            and sys.byteorder == "little", "candidate_runtime_version")
    source_before = digest(Path(__file__).read_bytes())
    output.mkdir(parents=True, exist_ok=False)
    try:
        images, image_info = read_pinned(images_path, "images")
        labels, label_info = read_pinned(labels_path, "labels")
        target, area_weights = area_targets(images)
        x, ids, sigma = fixed_corruptions(target)
        bundles = {"inputs.npz": dict(x=x, id=ids),
                   "targets.npz": dict(target=target, label=labels.astype("<i8"), id=ids)}
        files = {}
        for name, arrays in bundles.items():
            path = output / name
            with path.open("xb") as stream:
                np.savez_compressed(stream, **arrays)
                stream.flush(); os.fsync(stream.fileno())
            files[name] = dict(bytes=path.stat().st_size, sha256=digest(path.read_bytes()),
                               arrays={key: array_identity(value) for key, value in arrays.items()})
        require(digest(images_path.read_bytes()) == image_info["sha256"]
                and digest(labels_path.read_bytes()) == label_info["sha256"], "input_after_identity")
        require(digest(Path(__file__).read_bytes()) == source_before, "source_after_identity")
        result = dict(schema="hepta.ndu.mnist-test-adapter.v1", complete=True,
                      count=COUNT, original_test_rows=[0, COUNT-1], id_range=[ID_BASE, ID_BASE+COUNT-1],
                      sources=[image_info, label_info], source_sha256=source_before,
                      numpy=np.__version__, python=platform.python_version(),
                      area_weights=area_weights, area_denominator=12495,
                      corruption_seed=SEED, sigma_identity=array_identity(sigma),
                      files=files, model_forward_calls=0, training_updates=0,
                      attribution="MNIST: Yann LeCun and Corinna Cortes; CVDF mirror; CC BY-SA 3.0",
                      license_url="https://creativecommons.org/licenses/by-sa/3.0/",
                      changes="Full-canvas area average 28x28 to 8x8, normalization, fixed noise/masking")
        write_json(output / "RESULT.json", result)
        members = {p.name: dict(bytes=p.stat().st_size, sha256=digest(p.read_bytes()))
                   for p in sorted(output.iterdir())}
        write_json(output / "MANIFEST.json", dict(members=members, complete=True))
        return result
    except BaseException as error:
        write_json(output / "FAILURE.json", dict(complete=False, type=type(error).__name__,
                                                message=str(error), model_forward_calls=0))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepared = prepare(args.images, args.labels, args.output)
    print(json.dumps(dict(complete=prepared["complete"], count=prepared["count"]), sort_keys=True))
