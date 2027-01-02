"""Bounded admission for the one parent/cache identity; no real head loading."""
import hashlib
import json
from pathlib import Path
import zipfile
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def raw_sha(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def load_cache(directory, source_dir=None):
    directory = Path(directory)
    source_dir = Path(__file__).parent if source_dir is None else Path(source_dir)
    schema = json.loads((source_dir / "CACHE_SCHEMA.json").read_text())
    identity = json.loads((source_dir / "PINNED_IDENTITY.json").read_text())
    npz, metadata_file = directory / "CACHE_ARRAYS.npz", directory / "CACHE_METADATA.json"
    if any(p.stat().st_size > 4 * 1024**2 for p in (npz, metadata_file)):
        raise ValueError("cache file exceeds four MiB")
    metadata = json.loads(metadata_file.read_text())
    if set(schema["metadata_required"]) - set(metadata):
        raise ValueError("missing metadata fields")
    if metadata["schema"] != "hepta.fit-risk-cache.v1":
        raise ValueError("cache schema")
    for key, expected in identity.items():
        if metadata.get(key) != expected:
            raise ValueError("pinned parent or source identity: " + key)
    if (metadata["fit_parent_full_stream_sha256"] !=
            identity["expected_first_run_parent_stream_hashes"]["old_fit"] or
            metadata["edit_parent_full_stream_sha256"] !=
            identity["expected_first_run_parent_stream_hashes"]["target"]):
        raise ValueError("actual parent endpoint stream mismatch")
    if (metadata["cache_npz_sha256"] != sha(npz) or
            metadata["cache_input_bytes"] != npz.stat().st_size):
        raise ValueError("cache file identity")
    if metadata["endpoint_dtype"] != "<f8" or metadata["fits"] != 0:
        raise ValueError("parent endpoint dtype and no previous fit")
    if metadata["no_diagnostic_access"] is not True:
        raise ValueError("diagnostic input excluded")
    if set(metadata["array_records"]) != set(schema["arrays"]):
        raise ValueError("array record coverage")
    with zipfile.ZipFile(npz) as archive:
        infos = archive.infolist()
        if len(infos) != len(schema["arrays"]) or {q.filename for q in infos} != {
                name + ".npy" for name in schema["arrays"]}:
            raise ValueError("NPZ member coverage")
        for info in infos:
            spec = schema["arrays"][info.filename[:-4]]
            size = int(np.prod(spec["shape"])) * np.dtype(spec["dtype"]).itemsize
            if info.file_size > size + 4096:
                raise ValueError("NPZ uncompressed member limit")
    arrays = {}
    with np.load(npz, allow_pickle=False) as archive:
        for name, spec in schema["arrays"].items():
            value = archive[name]
            if (list(value.shape) != spec["shape"] or value.dtype.str != spec["dtype"] or
                    not np.isfinite(value).all()):
                raise ValueError("array shape/dtype/finite: " + name)
            record = {"shape": list(value.shape), "dtype": value.dtype.str,
                      "raw_sha256": raw_sha(value)}
            if metadata["array_records"][name] != record:
                raise ValueError("array byte identity: " + name)
            arrays[name] = value.copy()
    columns = arrays["active_columns"]
    if np.any(np.diff(columns) <= 0) or columns[0] < 0 or columns[-1] >= 50304:
        raise ValueError("active column IDs")
    for name in ("fit_labels", "edit_target_ids", "edit_outside_rival_id"):
        if np.any(arrays[name] < 0) or np.any(arrays[name] >= 50304):
            raise ValueError("token ID range")
    ids, counts = np.unique(arrays["fit_article_index"], return_counts=True)
    if not np.array_equal(ids, np.arange(128)) or not np.all(counts == 2):
        raise ValueError("original article map")
    if len(np.unique(arrays["fit_source_article_index"])) != 128:
        raise ValueError("source article identities must be unique")
    for name in ("fit_hidden", "edit_hidden", "protected_hidden"):
        a = arrays[name]
        if not np.array_equal(a, a.astype("<f4").astype("<f8")):
            raise ValueError("hidden not exact original F32 promotion")
    if arrays["variance"][0] <= 0:
        raise ValueError("positive original variance")
    return arrays, metadata


def input_inventory(directory):
    directory = Path(directory)
    records = []
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError("symlink in job input")
        if path.is_file():
            size = path.stat().st_size
            if size > 4 * 1024**2:
                raise ValueError("input file exceeds four MiB")
            records.append({"path": str(path.relative_to(directory)),
                            "bytes": size, "sha256": sha(path)})
    total = sum(item["bytes"] for item in records)
    if total > 8 * 1024**2:
        raise ValueError("complete independent job exceeds eight MiB")
    return {"total_bytes": total, "files": records}
