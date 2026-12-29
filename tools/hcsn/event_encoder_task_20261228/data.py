"""Prepare official subject-disjoint HAR windows without extracting ZIP paths."""
import argparse
import hashlib
import io
import json
import time
import zipfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = ROOT / "research/hcsn_continuation_20261228/encoder/PROTOCOL.json"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(archive, output):
    begin = time.perf_counter()
    protocol = json.loads(PROTOCOL.read_text())
    if digest(archive) != protocol["archive_sha256"]:
        raise ValueError("official archive bytes differ from frozen protocol")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    outer = zipfile.ZipFile(archive)
    inner_names = [x for x in outer.namelist() if x.endswith("UCI HAR Dataset.zip")]
    source = zipfile.ZipFile(io.BytesIO(outer.read(inner_names[0]))) if inner_names else outer
    prefix = "UCI HAR Dataset/"

    def read(part):
        values = [np.loadtxt(io.BytesIO(source.read(prefix + part + "/Inertial Signals/" + name + "_" + part + ".txt")), dtype=np.float32)
                  for name in protocol["channels"]]
        x = np.stack(values, axis=-1)
        y = np.loadtxt(io.BytesIO(source.read(prefix + part + "/y_" + part + ".txt")), dtype=np.int64) - 1
        subject = np.loadtxt(io.BytesIO(source.read(prefix + part + "/subject_" + part + ".txt")), dtype=np.int64)
        if x.shape[1:] != (128, 9) or len(x) != len(y) or len(y) != len(subject):
            raise ValueError("unexpected official dimensions")
        if not np.isfinite(x).all() or not np.array_equal(np.unique(y), np.arange(6)):
            raise ValueError("nonfinite inputs or missing activity labels")
        return x, y, subject

    x, y, subject = read("train")
    xt, yt, st = read("test")
    validation = np.isin(subject, protocol["validation_subjects_from_official_train"])
    training = ~validation
    if set(subject[training]) & set(subject[validation]) or set(subject) & set(st):
        raise ValueError("subject leakage")
    if not set(protocol["validation_subjects_from_official_train"]) <= set(subject):
        raise ValueError("declared validation subject missing")
    mean = x[training].mean(axis=(0, 1), dtype=np.float64)
    scale = x[training].std(axis=(0, 1), dtype=np.float64)
    if np.any(scale <= 0):
        raise ValueError("degenerate training channel")

    def normalize(values):
        return (np.clip((values.astype(np.float64) - mean) / scale, -5, 5) / 5).astype(np.float32)

    indices = np.arange(len(y), dtype=np.int64)
    splits = {"train": (normalize(x[training]), y[training], subject[training], indices[training]),
              "validation": (normalize(x[validation]), y[validation], subject[validation], indices[validation]),
              "test": (normalize(xt), yt, st, np.arange(len(yt), dtype=np.int64))}
    manifest = {"protocol_sha256": digest(PROTOCOL), "source_sha256": digest(__file__),
                "archive_sha256": digest(archive), "channels": protocol["channels"],
                "training_mean": mean.tolist(), "training_standard_deviation": scale.tolist(),
                "normalization_fitted_subjects": sorted(set(subject[training].tolist())),
                "license": "CC BY 4.0", "citation": "Reyes-Ortiz et al. (2013), UCI HAR, DOI 10.24432/C54S4K", "splits": {}}
    for name, (inputs, labels, subjects, rows) in splits.items():
        path = output / (name + ".npz")
        np.savez_compressed(path, inputs=inputs, labels=labels, subjects=subjects, original_rows=rows)
        manifest["splits"][name] = {"path": path.name, "sha256": digest(path), "bytes": path.stat().st_size,
                                   "shape": list(inputs.shape), "subjects": sorted(set(subjects.tolist())),
                                   "class_counts": np.bincount(labels, minlength=6).tolist()}
    manifest["preparation_seconds"] = time.perf_counter() - begin
    (output / "DATA.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = prepare(args.archive, args.output)
    print(json.dumps({"splits": result["splits"], "preparation_seconds": result["preparation_seconds"]}))
