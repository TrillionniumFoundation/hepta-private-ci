"""Source, prior-study identity, and software checks for one frozen cache study."""
import hashlib
import json
import os
import sys
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASELINE = ROOT.parent / "snips-lexical64-20261129"
THREAD_KEYS = (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def source_check():
    manifest_raw = (ROOT / "HARNESS_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)
    for item in manifest["files"]:
        raw = (ROOT / item["path"]).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("new study source changed: " + item["path"])
    config = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    pins = json.loads((ROOT / "BASELINE_SOURCE_MANIFEST.json").read_bytes())
    if pins["source_commit"] != config["baseline"]["source_commit"]:
        raise ValueError("baseline source commit mismatch")
    for item in pins["files"]:
        raw = (BASELINE / item["path"]).read_bytes()
        git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"] or git_blob != item["git_blob"]:
            raise ValueError("byte-exact baseline source changed: " + item["path"])
    old_manifest_sha = sha((BASELINE / "HARNESS_MANIFEST.json").read_bytes())
    if old_manifest_sha != config["baseline"]["harness_sha256"] or old_manifest_sha != pins["baseline_harness_sha256"]:
        raise ValueError("old harness identity changed")
    selection_raw = (ROOT / "BASELINE_SELECTION.json").read_bytes()
    if sha(selection_raw) != config["baseline"]["selection_sha256"]:
        raise ValueError("old selection bytes changed")
    selection = json.loads(selection_raw)
    if selection["harness_manifest_sha256"] != old_manifest_sha or selection["holdout_evaluated"] is not False:
        raise ValueError("old selection does not belong to the OLD frozen harness")
    selected = selection["selected"]
    if selected["learning_rate"] != config["fixed_head"]["sgd_learning_rate"] or selected["epochs"] != config["fixed_head"]["sgd_epochs"]:
        raise ValueError("old selected hyperparameters changed")
    return config, sha(manifest_raw), selection


def software_check(np):
    if any(os.environ.get(key) != "1" for key in THREAD_KEYS):
        raise ValueError("single-thread environment changed")
    actual = {
        "python_version": sys.version, "numpy_version": np.__version__,
        "numpy_build": np.__config__.CONFIG, "zlib_version": zlib.ZLIB_VERSION,
        "zlib_runtime_version": zlib.ZLIB_RUNTIME_VERSION,
        "python_implementation": sys.implementation.name,
        "pointer_size": struct.calcsize("P"),
        "python_hash_seed": os.environ.get("PYTHONHASHSEED"),
        "hash_info": {name: str(getattr(sys.hash_info, name)) for name in (
            "width", "modulus", "inf", "nan", "imag", "algorithm", "hash_bits", "seed_bits", "cutoff",
        )},
        "hash_marker_utf8": "snips-dict4096-environment-v1",
        "hash_marker_result_decimal": str(hash(b"snips-dict4096-environment-v1")),
    }
    expected = json.loads((ROOT / "ENVIRONMENT_LOCK.json").read_bytes())
    if actual != expected:
        raise ValueError("frozen interpreter, numerical libraries, hash-seed marker or software identity changed")
    return sha(encoded(actual))


def write_synced(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise ValueError("write/readback mismatch: " + str(path))
    return {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}


def fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
