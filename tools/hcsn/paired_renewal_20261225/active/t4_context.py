"""Build an anonymized relation routing map for independent accelerator remeasurement."""

from pathlib import Path
from hashlib import sha256
import json, sys
from relation_data import Corpus
from relation_tokens import prepare
from soft_record import encode
from relation_results import read
import numpy as np


def run(folder, dataset):
    c = Corpus(folder, dataset)
    packed = {}
    inputs = {}
    for mode in ["full", "half"]:
        packet, inv, seen = prepare(c, mode)
        packed[mode] = dict(
            inverse=encode(np.array(inv, dtype="<u2").reshape(-1, 16)),
            seen=encode(seen),
        )
        inputs[mode] = packet
    assert (
        sha256(json.dumps(inputs, separators=(",", ":")).encode()).hexdigest()
        == read("relation_t4_meta.json")["inputs"]
    )
    files = [
        "relation_data.py",
        "relation_tokens.py",
        "relation_select.py",
        "relation_physical.json",
        "relation_ids.json",
        "t4_context.py",
        "relation_t4_meta.json",
    ]
    return dict(
        source={p: sha256(Path(p).read_bytes()).hexdigest() for p in files},
        splits=packed,
        fields={
            k: encode(getattr(c, k))
            for k in ["entity", "template", "base", "new", "old", "relation"]
        },
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(*map(Path, sys.argv[1:3])), allow_nan=False, separators=(",", ":")
        )
    )
