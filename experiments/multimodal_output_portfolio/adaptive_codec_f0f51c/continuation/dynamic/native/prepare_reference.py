"""Separate the no-image training template from the actor-balanced codec offset."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from train_coverage import PARENT, frozen_context
from train_rate import open_tables

META = Path(__file__).with_name("reference_v1.json")


def stamp(data):
    return hashlib.sha256(data).hexdigest()


def prepare(repo, root, books, target):
    _, _, const, train, *_ = frozen_context(repo, root)
    _, plans = open_tables(books)
    image = np.ascontiguousarray(const.template, dtype="<f8")
    np.testing.assert_array_equal(image, train["frames"][:, 11].mean(0))
    assert image.shape == (32, 32, 3) and np.isfinite(image).all()
    offset = np.ascontiguousarray(plans["P", 384].fixed, dtype="<f8")
    np.testing.assert_array_equal(offset, plans["G", 384].fixed)
    record = {
        "training_template": stamp(image.tobytes()),
        "codec_offset": stamp(offset.tobytes()),
        "max_abs": float(np.max(np.abs(image - offset.reshape(image.shape)))),
        "shape": list(image.shape),
        "dtype": image.dtype.str,
        "bytes": image.nbytes,
        "source": stamp(Path(__file__).read_bytes()),
        "training_record": stamp(PARENT.read_bytes()),
    }
    if META.exists() and json.loads(META.read_text()) != record:
        raise ValueError("reference drift")
    with target.open("xb") as f:
        f.write(image.tobytes())
    if not META.exists():
        META.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("repo", "root", "books", "target"):
        parser.add_argument(label, type=Path)
    os.umask(0o077)
    prepare(**vars(parser.parse_args()))
