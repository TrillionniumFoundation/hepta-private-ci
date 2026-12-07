"""Download exactly the public pinned assets; retain preparation cost and hashes."""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import time

from .model_protocol import MODELS, file_sha


def prepare(output):
    from huggingface_hub import HfApi, hf_hub_download

    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    manifest = {"schema": "hepta.verify1.model-preparation.v1", "status": "STARTED", "models": [],
                "huggingface_hub": importlib.metadata.version("huggingface-hub")}
    required = {"model.safetensors", "config.json", "tokenizer.json", "tokenizer_config.json"}
    allowed = required | {"generation_config.json", "special_tokens_map.json", "vocab.json", "merges.txt", "LICENSE", "README.md"}
    try:
        for key, expected in MODELS.items():
            info = HfApi().model_info(expected["repo"], revision=expected["revision"], files_metadata=True)
            if info.sha != expected["revision"]:
                raise ValueError("Hub resolved a different revision")
            available = {entry.rfilename: entry for entry in info.siblings}
            if not required <= set(available):
                raise ValueError("pinned model is missing required assets")
            directory = root / key
            directory.mkdir()
            entry = {"repo_id": expected["repo"], "revision": info.sha, "directory": str(directory), "files": [],
                     "absent_optional_files": sorted(allowed - set(available)), "absence_source": "pinned Hub file roster"}
            manifest["models"].append(entry)
            for name in sorted(allowed):
                if name not in available:
                    continue
                cached = hf_hub_download(expected["repo"], name, revision=expected["revision"])
                target = directory / name
                shutil.copyfile(cached, target)
                actual = file_sha(target)
                metadata = available[name]
                lfs = getattr(metadata, "lfs", None)
                expected_lfs = lfs.get("sha256") if isinstance(lfs, dict) else getattr(lfs, "sha256", None)
                if expected_lfs is not None and actual != expected_lfs:
                    raise ValueError("pinned LFS hash mismatch")
                if name == "config.json" and actual != expected["config_sha256"]:
                    raise ValueError("pinned config hash mismatch")
                entry["files"].append({"filename": name, "status": "VERIFIED", "bytes": target.stat().st_size,
                                       "sha256": actual, "expected_lfs_sha256": expected_lfs})
        manifest["status"] = "READY"
    except BaseException as error:
        manifest.update(status="FAILED", error={"type": type(error).__name__, "message": str(error)})
        raise
    finally:
        manifest["wall_seconds"] = time.perf_counter() - started
        path = root / "manifest.json"
        path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    path, sha = prepare(arguments.output)
    print(json.dumps({"manifest": str(path), "sha256": sha}))
