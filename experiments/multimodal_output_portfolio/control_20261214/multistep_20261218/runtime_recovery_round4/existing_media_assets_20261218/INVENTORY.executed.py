"""Bounded read-only inventory of already deployed MUNI assets and named caches."""
import collections
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
BASE = Path("/home/qian-qi")
START = time.monotonic()
report = {
    "schema": "muni-existing-media-assets-readonly-v1",
    "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "python": platform.python_version(), "prefix": sys.prefix,
    "network_operations": 0, "model_imports": 0, "model_calls": 0,
    "file_writes": 0, "environment_mutations": 0,
    "scope": "One known task asset root and explicitly named model/data caches; not a machine-wide absence proof.",
}

def small_json(path, maximum=524288):
    path = Path(path)
    if not path.is_file():
        return {"absent": True, "path": str(path)}
    data = path.read_bytes()
    if len(data) > maximum:
        raise ValueError("bounded JSON too large: " + str(path))
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "value": json.loads(data)}

def stat_row(path):
    path = Path(path)
    try:
        s = path.lstat()
        row = {"path": str(path), "bytes": s.st_size, "mtime_ns": str(s.st_mtime_ns),
               "kind": "symlink" if stat.S_ISLNK(s.st_mode) else "directory" if stat.S_ISDIR(s.st_mode) else "file"}
        return row
    except FileNotFoundError:
        return {"path": str(path), "absent": True}
    except OSError as exc:
        return {"path": str(path), "error_type": type(exc).__name__, "errno": exc.errno}

def inventory_tree(root, depth=3, maximum=180):
    root = Path(root)
    state = {"root": str(root), "root_status": stat_row(root), "entries": [],
             "max_depth": depth, "max_entries": maximum, "truncated": False,
             "symlinks_followed": False}
    if not root.is_dir() or root.is_symlink():
        return state
    todo = [(root, 0)]
    while todo:
        current, level = todo.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError as exc:
            state["entries"].append({"path": str(current), "error_type": type(exc).__name__})
            continue
        for p in entries:
            if p.name.startswith(".") or p.name in {"token", "stored_tokens", "credentials", "credential"}:
                continue
            if len(state["entries"]) >= maximum:
                state["truncated"] = True
                return state
            item = stat_row(p)
            state["entries"].append(item)
            if item.get("kind") == "directory" and level < depth:
                todo.append((p, level + 1))
    return state

admission = small_json(ROOT / "admission_prepared_v3/admission.json")
if admission["sha256"] != "7065e79927b01ec4b8a769d8d17152fdcdf314fd09d9c4415c2fd1ab92052371":
    raise ValueError("original admission changed")
a = admission.pop("value")
report["admission_binding"] = admission
report["task_paths"] = a["paths"]
report["bound_weights_current_stat"] = [stat_row(a["paths"][n]) for n in ("muni_checkpoint", "clip_checkpoint")]
report["task_assets"] = inventory_tree(ROOT / "assets", 3, 100)
report["source_names"] = [p.name for p in sorted((ROOT / "sources").iterdir()) if p.is_file()]
report["original_image_manifest"] = small_json(ROOT / "sources/image_assets.json")
report["original_image_metadata"] = small_json(Path(a["scientific_output"]) / "image_metadata.json")
report["muni_inventory_summary"] = small_json(ROOT / "inventory/summary.json")
report["muni_weight_map"] = small_json(ROOT / "components/WEIGHT_MAP.json")
inv = small_json(ROOT / "inventory/tensor_inventory.json")
counts = collections.Counter()
names = ("text_encoder_net", "image_encoder_net", "audio_encoder_net", "prior_net",
         "image_decoder_net", "audio_decoder_net", "text_prefix_projector", "text_decoder_net")
for row in inv["value"]["tensors"]:
    matches = [name for name in names if name in row["key"].split(".")]
    counts[matches[0] if len(matches) == 1 else "other"] += 1
report["muni_checkpoint_tensor_inventory"] = {
    "path": inv["path"], "bytes": inv["bytes"], "sha256": inv["sha256"],
    "total_tensors": len(inv["value"]["tensors"]), "counts_by_named_module": dict(counts),
    "metadata_read_only": True, "checkpoint_loaded_this_inventory": False,
}
packages = ("torch", "torchvision", "numpy", "Pillow", "einops", "transformers",
            "sentence-transformers", "diffusers", "accelerate", "huggingface-hub",
            "safetensors", "torchaudio", "soundfile", "librosa", "laion-clap",
            "audioldm", "scikit-image", "scipy", "omegaconf", "timm", "pyarrow")
versions = {}
for name in packages:
    try:
        versions[name] = {"version": importlib.metadata.version(name)}
    except importlib.metadata.PackageNotFoundError:
        versions[name] = {"installed_in_this_venv": False}
report["package_metadata_only"] = versions
hf = BASE / ".cache/huggingface/hub"
report["huggingface_hub_status"] = stat_row(hf)
matching = []
if hf.is_dir() and not hf.is_symlink():
    for p in sorted(hf.iterdir()):
        if p.name.startswith("models--") and re.search(r"gemma|clap|audioldm|unclip|muni|flowbind", p.name, re.I):
            matching.append(p)
report["named_huggingface_models"] = [inventory_tree(p, 3, 160) for p in matching[:20]]
report["matching_huggingface_model_count"] = len(matching)
report["named_caches"] = [inventory_tree(BASE / rel, 2, 80) for rel in (
    ".cache/clip", ".cache/torch/hub/checkpoints", ".cache/scikit-image", ".cache/skimage")]
env_paths = {}
for name in ("DATA_ROOT", "CKPT_ROOT"):
    val = os.environ.get(name)
    if val and val.startswith("/") and "\n" not in val and "://" not in val:
        env_paths[name] = {"configured_absolute_path": val, "root_status": stat_row(val)}
    else:
        env_paths[name] = {"configured_absolute_path": None, "not_bound_as_absolute_path": True}
report["documented_data_checkpoint_roots"] = env_paths
report["configured_project_paths"] = []
for name, row in env_paths.items():
    val = row["configured_absolute_path"]
    if val:
        sub = "image_text_audio/eval" if name == "DATA_ROOT" else "flowbind"
        report["configured_project_paths"].append(inventory_tree(Path(val) / sub, 2, 100))
report["elapsed_seconds"] = time.monotonic() - START
print(json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False))
