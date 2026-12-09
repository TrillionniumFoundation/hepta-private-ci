"""Run one Kaggle CPU assessment on a public read-only model mount."""
import base64
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import time
import traceback
import zlib

out = Path.cwd()
source_root = out / "country_query"
source_root.mkdir()
payload = json.loads(zlib.decompress(base64.b64decode(SOURCE_BUNDLE)))
for name, encoded in payload.items():
    destination = source_root / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(base64.b64decode(encoded))
status = {"backend":"heptaruntime-kaggle-cpu", "start":time.time(), "declared_model":"qwen-lm/qwen-3/transformers/0.6b/1",
          "source_sha256":{n:hashlib.sha256((source_root/n).read_bytes()).hexdigest() for n in sorted(payload)}}
for package in ("torch","transformers","tokenizers","numpy"):
    try:
        status[package] = version(package)
    except PackageNotFoundError:
        status[package] = None
try:
    mount = Path("/kaggle/input")
    candidates = []
    for path in mount.glob("**/config.json"):
        if len(path.relative_to(mount).parts)>12:
            continue
        try:
            c = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if c.get("model_type")=="qwen3" and c.get("hidden_size")==1024 and (path.parent/"model.safetensors").is_file():
            candidates.append(path.parent)
    status["candidate_directories"]=[str(p) for p in candidates]
    if len(candidates)!=1:
        raise RuntimeError("Public Qwen model not uniquely mounted")
    sys.path.insert(0,str(source_root))
    from model_study import run
    with tempfile.TemporaryDirectory(prefix="hepta-country-functional-") as overlay:
        # The one 9732-byte original file is a declared source input, not a
        # model download. The full weights stay on the requested public mount.
        config_root=Path(overlay)
        manifest=json.loads((source_root/"model-pin.json").read_text())
        for entry in manifest["files"]:
            name=entry["filename"]
            if name in ("README.md","LICENSE"):
                continue
            original=(source_root/"original-tokenizer-config.json") if name=="tokenizer_config.json" else candidates[0]/name
            (config_root/name).symlink_to(original)
        run(config_root,source_root/"results")
    status["status"]="complete"
except Exception as exc:
    status["status"]="unavailable_or_failed"
    status["error_type"]=type(exc).__name__
    status["error"]=str(exc)
    status["traceback"]=traceback.format_exc()
finally:
    events=source_root/"results/operations.jsonl"
    entries=[json.loads(v) for v in events.read_text().splitlines()] if events.exists() else []
    status["forward_starts"]=sum(v.get("event")=="begin" for v in entries)
    status["forward_completions"]=sum(v.get("event")=="done" for v in entries)
    status["seconds"]=time.time()-status["start"]
    (out/"report.json").write_text(json.dumps(status,sort_keys=True,indent=2)+"\n")
    with tarfile.open(out/"originals.tar.gz","w:gz",compresslevel=6) as archive:
        for p in sorted(source_root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                archive.add(p,arcname=str(p.relative_to(source_root)),recursive=False)
        archive.add(out/"report.json",arcname="cloud-report.json")
    print(json.dumps(status),flush=True)
