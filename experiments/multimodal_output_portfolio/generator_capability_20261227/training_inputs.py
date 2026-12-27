"""Shared, target-blind corruption schedule and strict fit/development loader.

This module never downloads data and exposes no sealed-data loading API.
Inputs are canonical float32 pixels; the trainer makes its own float64 copy.
"""

import hashlib
import json
from pathlib import Path

import numpy as np


EPOCHS = 8
VISITS_PER_EPOCH = 50000
SOURCE_CODE = {"old": 0, "new": 1}
FIXED_SEEDS = {"development": 2026122714, "sealed": 2026122715}
SIGMAS = (0.05, 0.2, 0.4)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_identity(value):
    value = np.ascontiguousarray(value)
    header = json.dumps({"shape": list(value.shape), "dtype": value.dtype.str},
                        sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes()).hexdigest()


def _integer(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name + " must be a Python integer in the declared range")
    return value


def _clean(value):
    value = np.asarray(value)
    if (value.dtype != np.dtype("<f4") or value.ndim != 2 or value.shape[1] != 64
            or len(value) == 0 or not np.isfinite(value).all()
            or np.any(value < 0) or np.any(value > 1)):
        raise ValueError("Expected nonempty canonical float32 pixels [N,64] in [0,1]")
    return value


def _ids(value, rows=None):
    value = np.asarray(value)
    if (value.dtype != np.dtype("<i8") or value.ndim != 1 or len(value) == 0
            or np.any(value < 0) or len(np.unique(value)) != len(value)
            or (rows is not None and len(value) != rows)):
        raise ValueError("Expected nonempty unique nonnegative int64 row IDs")
    return value


def epoch_order(pool_ids, epoch, *, source):
    """Return 50000 integer indices into one eligible pool for epoch 0..7.

    Each cycle is a fresh permutation of the complete pool. No excluded row is
    reintroduced. S_probe/S_encoder and all three checkpoints use source='new'.
    The checkpoint, arm, labels and image contents do not enter the RNG key.
    """
    ids = _ids(pool_ids)
    _integer(epoch, "epoch", 0, EPOCHS - 1)
    if source not in SOURCE_CODE:
        raise ValueError("source must be 'old' or 'new'")
    chunks, remaining, cycle = [], VISITS_PER_EPOCH, 0
    while remaining:
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(
            [2026122712, SOURCE_CODE[source], epoch, cycle])))
        take = min(remaining, len(ids))
        chunks.append(rng.permutation(len(ids))[:take].astype("<i8"))
        remaining -= take
        cycle += 1
    return np.concatenate(chunks)


def _draw(clean, keys):
    observed = np.empty((len(clean), 128), dtype="<f4")
    sigmas = np.empty(len(clean), dtype="<f4")
    for row, key in enumerate(keys):
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(key)))
        sigma = SIGMAS[int(rng.integers(3))]
        noisy = np.clip(clean[row] + rng.normal(0.0, sigma, 64), 0.0, 1.0)
        visible = rng.random(64) >= 0.3
        observed[row, :64] = noisy * visible
        observed[row, 64:] = visible
        sigmas[row] = sigma
    return observed, sigmas


def corrupt(clean, *, epoch, visit_start):
    """Return (x float32[N,128], noise_sigma float32[N]) for contiguous visits.

    The complete stream key is [2026122713, epoch, global_visit_index]. Thus
    batching/resumption and arm/checkpoint identity cannot change corruption.
    """
    clean = _clean(clean)
    _integer(epoch, "epoch", 0, EPOCHS - 1)
    _integer(visit_start, "visit_start", 0, VISITS_PER_EPOCH - 1)
    if visit_start + len(clean) > VISITS_PER_EPOCH:
        raise ValueError("Batch exceeds the registered virtual epoch")
    return _draw(clean, ([2026122713, epoch, visit_start + j]
                         for j in range(len(clean))))


def fixed_corruption(clean, ids, *, role):
    """Create fixed development or sealed inputs without reading any labels."""
    clean = _clean(clean)
    ids = _ids(ids, len(clean))
    if role not in FIXED_SEEDS:
        raise ValueError("Unknown fixed-corruption role")
    return _draw(clean, ([FIXED_SEEDS[role], int(row_id)] for row_id in ids))


def validate_dataset(data, role):
    """Validate the entire public training schema, rejecting extra fields."""
    if role not in ("old_fit", "new_fit", "development"):
        raise ValueError("The training API accepts fit and development roles only")
    required = {"id", "target", "label"}
    if role == "development":
        required |= {"x", "noise_sigma"}
    if set(data) != required:
        raise ValueError("Unexpected training-dataset schema")
    clean = _clean(data["target"])
    _ids(data["id"], len(clean))
    labels = np.asarray(data["label"])
    if (labels.dtype != np.dtype("<i8") or labels.shape != (len(clean),)
            or np.any(labels < 0) or np.any(labels > 9)):
        raise ValueError("Expected digit labels as int64 in [0,9]")
    if role == "old_fit" and len(clean) != 1078:
        raise ValueError("The original fit pool must contain exactly 1078 rows")
    if role == "new_fit" and not 45000 <= len(clean) <= 50000:
        raise ValueError("New fit retention is below the registered threshold")
    if role == "development":
        if not 4500 <= len(clean) <= 5000:
            raise ValueError("Development retention is below the registered threshold")
        x, sigma = np.asarray(data["x"]), np.asarray(data["noise_sigma"])
        if (x.dtype != np.dtype("<f4") or x.shape != (len(clean), 128)
                or not np.isfinite(x).all() or np.any(x < 0) or np.any(x > 1)
                or not np.isin(x[:, 64:], [0, 1]).all()
                or np.any(x[:, :64][x[:, 64:] == 0] != 0)
                or sigma.dtype != np.dtype("<f4") or sigma.shape != (len(clean),)
                or not np.isin(sigma, np.asarray(SIGMAS, dtype="<f4")).all()):
            raise ValueError("Malformed fixed development corruption")
    return data


def load_training(directory, role, *, expected_manifest_sha256):
    """Load only a pinned, explicitly whitelisted training-role archive.

    Workers must receive this directory alone, never the curator's source or
    sealed directories. That packaging boundary, not Python path filtering,
    keeps sealed images/labels outside the training environment.
    """
    directory = Path(directory)
    if role not in ("old_fit", "new_fit", "development"):
        raise ValueError("The training loader cannot open sealed or source data")
    expected_files = {"TRAINING_IDENTITY.json", "old_fit.npz", "new_fit.npz",
                      "development.npz"}
    if {p.name for p in directory.iterdir()} != expected_files:
        raise ValueError("Training directory is not the exact whitelisted package")
    manifest_path = directory / "TRAINING_IDENTITY.json"
    if sha256(manifest_path) != expected_manifest_sha256:
        raise ValueError("Published training manifest identity mismatch")
    manifest = json.loads(manifest_path.read_text())
    if (manifest.get("schema") != "hepta.ndu.capability-training-inputs.v1"
            or manifest.get("roles") != ["old_fit", "new_fit", "development"]
            or manifest.get("contains_sealed_or_source_data") is not False):
        raise ValueError("Invalid training package contract")
    contract = manifest["files"][role + ".npz"]
    path = directory / (role + ".npz")
    if path.stat().st_size != contract["bytes"] or sha256(path) != contract["sha256"]:
        raise ValueError("Training archive identity mismatch")
    with np.load(path, allow_pickle=False) as archive:
        data = {name: archive[name].copy() for name in archive.files}
    validate_dataset(data, role)
    actual = {name: {"dtype": a.dtype.str, "shape": list(a.shape),
                     "sha256": array_identity(a)} for name, a in data.items()}
    if actual != contract["arrays"]:
        raise ValueError("Training array identity mismatch")
    return data
