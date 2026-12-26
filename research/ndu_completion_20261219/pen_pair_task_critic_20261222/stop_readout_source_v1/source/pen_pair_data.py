"""Fixed PenDigits data-only admission. No model, network, files or labels in inference rows."""
import csv
import hashlib
import io
import json
import stat
import zipfile

ARCHIVE_SHA256 = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
MODEL_SHA256 = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
ARCHIVE_CAP = 2 * 1024 * 1024
MEMBERS = (("pendigits.tra", 7494, 1024 * 1024),
           ("pendigits.tes", 3498, 512 * 1024))
DOMAIN = b"hepta-pen-pair-task-critic-v1\x00"
SIZES = {"critic_fit": 1024, "baseline_calibration": 256, "exposed_test": 512}


def need(condition, label):
    if not condition:
        raise ValueError(label)


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
