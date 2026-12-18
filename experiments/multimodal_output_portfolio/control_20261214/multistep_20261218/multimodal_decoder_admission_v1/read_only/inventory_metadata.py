"""Bounded MUNI asset metadata audit; no model imports or content decoding."""
import importlib.metadata as md
import json
import os
from pathlib import Path
import platform
import stat
import sys
import time

start = time.monotonic()
home = Path.home()
repositories = [
    "32V--MUNI", "yeonwoo378--flowbind", "google--embeddinggemma-300m",
    "google--gemma-3-1b-pt", "sd2-community--stable-diffusion-2-1-unclip-small",
    "cvssp--audioldm-m-full", "stabilityai--stable-cascade-prior",
    "stabilityai--stable-cascade",
]
wanted = {
    "torch", "torchvision", "torchaudio", "numpy", "pillow", "einops", "omegaconf",
    "transformers", "diffusers", "sentence-transformers", "peft", "accelerate",
    "huggingface-hub", "soundfile", "librosa", "resampy", "open-clip-torch",
    "openai-clip", "laion-clap", "timm", "safetensors", "tokenizers",
}
names = {
    "config.json", "model_index.json", "scheduler_config.json", "tokenizer.json",
    "tokenizer_config.json", "special_tokens_map.json", "added_tokens.json",
    "vocab.json", "merges.txt", "preprocessor_config.json", "generation_config.json",
    "sentence_bert_config.json", "modules.json",
}
suffixes = (".pt", ".pth", ".safetensors", ".bin", ".model", ".index.json")
skip = {".git", "__pycache__", "venv", ".venv", "node_modules", "results",
        "results_v1", "results_v2", "science", "EVALUATION_ONLY_TARGETS",
        "EVALUATION_ONLY_ENDPOINTS", "original_extracted_v1"}
out = {
    "schema": "muni-output-cache-metadata-v1", "host_label": sys.argv[1],
    "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "python": sys.version, "platform": platform.platform(),
    "model_imports": 0, "model_forward_calls": 0, "weight_content_bytes_read": 0,
    "network_requests": 0, "packages_changed": False, "atomic_snapshot": False,
    "roots": [], "files": [], "errors": [], "limit_hits": [], "task_roots": [],
    "environment_cache_paths": {}, "package_metadata": [],
}
entries = 0
seen = set()


def available():
    ok = time.monotonic() - start <= 20 and entries < 30000 and len(out["files"]) < 1500
    if not ok and not out["limit_hits"]:
        out["limit_hits"].append("wall20s/entries30000/files1500")
    return ok


def walk(path, root, depth=0):
    global entries
    if not available():
        return
    try:
        with os.scandir(path) as it:
            children = sorted(it, key=lambda x: x.name)
        for child in children:
            if not available():
                return
            entries += 1
            p = Path(child.path)
            if child.is_dir(follow_symlinks=False):
                if child.name in skip:
                    continue
                if depth == 10:
                    out["limit_hits"].append("depth10:" + str(p))
                else:
                    walk(p, root, depth + 1)
            elif child.name in names or child.name.endswith(suffixes):
                st = p.lstat()
                item = {"path": str(p), "bytes": st.st_size, "mtime_ns": st.st_mtime_ns,
                        "regular": stat.S_ISREG(st.st_mode), "symlink": p.is_symlink()}
                if item["symlink"]:
                    resolved = p.resolve(strict=False)
                    item["resolved_path"] = str(resolved)
                    item["target_within_scan_root"] = resolved.is_relative_to(root.resolve())
                    if item["target_within_scan_root"]:
                        try:
                            target = p.stat()
                            item.update(target_bytes=target.st_size,
                                        target_regular=stat.S_ISREG(target.st_mode),
                                        target_mtime_ns=target.st_mtime_ns)
                        except OSError as exc:
                            item["target_error"] = type(exc).__name__
                out["files"].append(item)
    except OSError as exc:
        out["errors"].append({"path": str(path), "error": type(exc).__name__})


def scan(path, kind):
    path = path.expanduser().absolute()
    if str(path) in seen:
        return
    seen.add(str(path))
    row = {"path": str(path), "kind": kind}
    out["roots"].append(row)
    try:
        st = path.lstat()
        row.update(exists=True, symlink=stat.S_ISLNK(st.st_mode), directory=stat.S_ISDIR(st.st_mode))
        if row["directory"]:
            errors, limits = len(out["errors"]), len(out["limit_hits"])
            walk(path, path)
            row["complete"] = errors == len(out["errors"]) and limits == len(out["limit_hits"]) and available()
        else:
            row["complete"] = False
    except FileNotFoundError:
        row.update(exists=False, complete=True)
    except OSError as exc:
        row["error"] = type(exc).__name__


def packages(site):
    versions = {}
    for dist in md.distributions(path=[str(site)]):
        if not available():
            break
        name = dist.metadata.get("Name", "")
        if name.lower().replace("_", "-") in wanted:
            versions[name] = dist.version
    out["package_metadata"].append({"site_packages": str(site), "versions": versions})


if sys.argv[1] not in {"desktop", "rog"}:
    raise SystemExit("Unexpected operator host label")
task_parent = home / "HeptaRuntimeTasks"
try:
    tasks = sorted(p for p in task_parent.iterdir() if p.name.startswith("ndu-") and p.is_dir() and not p.is_symlink())
except FileNotFoundError:
    tasks = []
except OSError as exc:
    out["errors"].append({"path": str(task_parent), "error": type(exc).__name__})
    tasks = []
for task in tasks:
    out["task_roots"].append(str(task))
    for name in ("assets", "weights", "checkpoints", "models", "flowbind", "cache"):
        path = task / name
        if path.exists() or path.is_symlink() or task.name == "ndu-natural36-desktop-20261217-v1":
            scan(path, "task_asset_directory")
    for site in (task / "venv/lib").glob("python*/site-packages"):
        packages(site)
hf = [home / ".cache/huggingface/hub"]
for key in ("HF_HOME", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "TRANSFORMERS_CACHE",
            "TORCH_HOME", "XDG_CACHE_HOME", "CKPT_ROOT"):
    value = os.environ.get(key)
    if value:
        out["environment_cache_paths"][key] = value
        if key == "HF_HOME":
            hf.append(Path(value) / "hub")
        elif key in {"HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "TRANSFORMERS_CACHE"}:
            hf.append(Path(value))
        elif key == "XDG_CACHE_HOME":
            hf.append(Path(value) / "huggingface/hub")
        elif key == "TORCH_HOME":
            scan(Path(value) / "hub/checkpoints", "torch_environment_cache")
        elif key == "CKPT_ROOT":
            scan(Path(value) / "flowbind", "configured_flowbind")
for root in hf:
    for repo in repositories:
        scan(root / ("models--" + repo), "named_huggingface_repository")
scan(home / ".cache/clip", "default_clip_cache")
scan(home / ".cache/torch/hub/checkpoints", "default_torch_checkpoint_cache")
for base in (home / ".local/lib", Path(sys.prefix) / "lib"):
    for site in base.glob("python*/site-packages"):
        packages(site)
out["entries_considered"] = entries
out["complete"] = not out["errors"] and not out["limit_hits"] and all(x.get("complete", False) for x in out["roots"])
out["elapsed_seconds"] = time.monotonic() - start
out["ended_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
print(json.dumps(out, sort_keys=True, separators=(",", ":"), allow_nan=False))
