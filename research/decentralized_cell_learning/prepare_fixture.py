"""Repackage the pinned public MASSIVE regression fixture; never run a teacher."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import time
import zlib

import numpy as np

ROOT = Path(__file__).resolve().parent
COMMIT = "e828ef331cb7d99a1d19146be0e1f9329294f345"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(root, stem, spec, dtype):
    pieces = []
    for offset in range(0, spec["stored_bytes"], 33000):
        index, checksum, encoded = json.loads(
            (root / f"{stem}_{offset // 33000:02}.json").read_text())
        piece = base64.b64decode(encoded, validate=True)
        assert index == offset and sha(piece) == checksum
        assert len(piece) == min(33000, spec["stored_bytes"] - offset)
        pieces.append(piece)
    compressed = b"".join(pieces)
    assert sha(compressed) == spec["stored_sha256"]
    size = int(np.prod(spec["shape"])) * np.dtype(dtype).itemsize
    decoder = zlib.decompressobj()
    raw = decoder.decompress(compressed, size + 1)
    assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
    assert len(raw) == size and sha(raw) == spec["unpacked_sha256"]
    return np.frombuffer(raw, dtype=dtype).reshape(spec["shape"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="verified files from the pinned source directory")
    args = parser.parse_args()
    tick = time.perf_counter_ns()
    receipt_path = args.source / "source_receipts.json"
    if not receipt_path.exists():
        receipt_path = ROOT / "fixture_provenance.json"
    receipt = json.loads(receipt_path.read_text())
    assert receipt["commit"] == COMMIT
    for item in receipt["files"]:
        raw = (args.source / item["path"]).read_bytes()
        assert len(raw) == item["size_bytes"] and sha(raw) == item["sha256"]
        header = b"blob " + str(len(raw)).encode() + b"\0"
        assert hashlib.sha1(header + raw).hexdigest() == item["git_blob_sha"]
    # These original, digest-verified readers reproduce the original menu semantics.
    sys.path.insert(0, str(args.source.resolve()))
    from massive_capture import N, PANEL, TOTAL, reconstruct
    from massive_panel import body, flatten
    panel_bytes = (args.source / "massive_panel.json").read_bytes()
    assert sha(panel_bytes) == PANEL
    panel = json.loads(panel_bytes)
    examples = flatten(panel)
    labels = np.array([row[3] for row in examples], dtype=np.int64)
    language = np.array([row[2] for row in examples], dtype=np.int64)
    split = np.array([("train", "dev", "test").index(row[0]) for row in examples])
    predictions, source_profiles = [], {}
    for key in "sqm":
        meta = json.loads((args.source / f"massive_{key}.json").read_text())
        assert meta["panel"] == PANEL and meta["key"] == key
        first = unpack(args.source, f"massive_{key}_domain", meta["streams"]["domain"], "<i4")
        detail = unpack(args.source, f"massive_{key}_action", meta["streams"]["action"], "<i4")
        pred, calibration = reconstruct(panel, first, detail)
        assert calibration == meta["calibration"] and sha(body(pred.tolist())) == meta["teacher"]
        predictions.append(pred[:, 1])
        source_profiles[key] = {k: meta[k] for k in ("source", "teacher", "profile")}
    teachers = np.column_stack(predictions)
    support = np.zeros(TOTAL, dtype=np.uint8)
    support[:N] = ((teachers[:N] == labels[:N, None]) @ np.array([1, 2, 4])).astype(np.uint8)
    assert np.count_nonzero(support) == 114
    meta = json.loads((args.source / "massive_m.json").read_text())
    features = unpack(args.source, "massive_m_features", meta["streams"]["features"], "i1")
    assert features.shape == (3504, 63) and np.max(abs(features.astype(int))) <= 124
    repeated = np.zeros(TOTAL, dtype=bool)
    repeated[split == 2] = [flag == "1" for flag in panel["exact"]]
    assert repeated.sum() == 2
    target = ROOT / "massive_fixture.npz"
    np.savez_compressed(target, features_int8=features, labels=labels, language=language,
                        split=split, source_id=np.array([int(row[1]) for row in examples]),
                        support=support, teachers=teachers, repeated=repeated,
                        action_ids=np.array(panel["actions"]), domains=np.array(panel["domains"]),
                        action_domain=np.array(panel["owners"]), locales=np.array(panel["locales"]))
    receipt.update(fixture_sha256=sha(target.read_bytes()), panel_sha256=PANEL,
                   encoder_source=meta["source"], feature_axes=meta["features"]["axes"],
                   counts={"total": TOTAL, "training_demonstrations": 114, "duplicate_test_rows": 2},
                   historical_teacher_profiles=source_profiles,
                   historical_measurements_not_reexecuted=True,
                   preparation_elapsed_ns=time.perf_counter_ns() - tick,
                   license="MASSIVE derived data: Amazon.com, Inc. or affiliates, CC BY 4.0",
                   original_source="https://github.com/alexa/massive")
    (ROOT / "fixture_provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt["counts"]))


if __name__ == "__main__":
    main()
