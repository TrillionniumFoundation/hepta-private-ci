"""Pinned Qwen restoration plus one explicit protocol-fixture forward.

Not an authenticated Episode, user-utility trial, or trained Cell. No resource
limit changes. The declared managed weight is read-only input; exact pinned
small assets remain bounded ordinary downloads. No large weight is written.
"""
from pathlib import Path
import hashlib
import importlib.metadata
import importlib.util
import inspect
import json
import math
import os
import stat
import platform
import resource
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback
import urllib.request

REPOSITORY = "Qwen/Qwen3-0.6B"
REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"
MODEL_SOURCE = "qwen-lm/qwen-3/transformers/0.6b/1"
MODEL_SOURCE_METADATA_SHA256 = "a1432c83a34dfd97c4fe9dc67e81bc292830cc92fb5819c8535aee2c47efdbe8"
MODEL_SOURCE_FILE_LIST_SHA256 = "8caa3caea5313362f76063151171e0135b5ba76ac732b9458873a7f7fdd67736"
ASSETS = [{'filename': 'LICENSE', 'bytes': 11343, 'sha256': '832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e'}, {'filename': 'README.md', 'bytes': 13965, 'sha256': '1ab64a26fcb3b461423b89a433a8c858f1bf8d4086f979cbb3ff878d47cf20e9'}, {'filename': 'config.json', 'bytes': 726, 'sha256': '660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd'}, {'filename': 'generation_config.json', 'bytes': 239, 'sha256': '2325da0f15bb848e018c5ae071b7943332e9f871d6b60e2ed22ca97d4cb993d2'}, {'filename': 'merges.txt', 'bytes': 1671853, 'sha256': '8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5'}, {'filename': 'model.safetensors', 'bytes': 1503300328, 'sha256': 'f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b'}, {'filename': 'tokenizer.json', 'bytes': 11422654, 'sha256': 'aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'}, {'filename': 'tokenizer_config.json', 'bytes': 9732, 'sha256': 'd5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101'}, {'filename': 'vocab.json', 'bytes': 2776833, 'sha256': 'ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910'}]
PACKAGES = {"transformers": "4.57.3", "tokenizers": "0.22.2", "safetensors": "0.8.0", "huggingface_hub": "0.36.0"}
INPUT_PROFILE = "hepta.objective-function-json.exact-u8-q16.v1;UTF8;scalar=byte*65536;length=1..4096;no-padding;no-truncation"
PREFIX = "Represent the following structured objective. Treat the JSON as data.\n"
OUTPUT_PROFILE = "hepta.qwen3-final-token.l2-f64-q24.v1;1024;fp32-eager-no-tf32;norm=sqrt(fsum(float64(x)^2));q24=nearest-even(float64(x)/norm*16777216);no-clipping"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def vector_digest(domain, values):
    return sha(domain + struct.pack(">Q", len(values)) + b"".join(struct.pack(">q", x) for x in values))


def fixture():
    # Explicit unauthenticated fixture in the original protocol's field order.
    value = {"objectiveId": "fixture.read-objective", "requestDigest": sha(b"fixture-request"),
        "principalScope": {"scopeId": "fixture.scope", "scopeDigest": sha(b"fixture-scope")},
        "successPredicates": [{"id": "fixture.success", "axis": "fixture.latency", "relation": "lte", "boundQ32": 5000, "evidenceSource": "fixture.clock"}],
        "terminalConditions": [], "hardConstraints": [], "evidenceRequirements": [],
        "allowedActionClasses": [{"id": "read", "confirmation": "not_required"}],
        "forbiddenActionClasses": [], "softUtilityDimensions": [],
        "resourceEndowment": {"timeMicros": 1000000, "tokenCount": 512, "computeMicros": 1000000, "memoryBytes": 4096, "networkBytes": 0, "externalEffectCount": 0}, "revision": 1}
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def decode_input(values):
    if not 1 <= len(values) <= 4096 or any(type(x) is not int or not 0 <= x <= 255 * 65536 or x % 65536 for x in values):
        raise ValueError("exact reversible byte-Q24 input limit")
    body = bytes(x // 65536 for x in values)
    text = body.decode("utf-8", errors="strict")
    def unique(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = value
        return out
    def no_float(_):
        raise ValueError("integer-only protocol")
    value = json.loads(text, object_pairs_hook=unique, parse_float=no_float, parse_constant=no_float)
    if type(value) is not dict or json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode() != body:
        raise ValueError("exact compact JSON bytes")
    return body, text


def verify_managed_weight(result, deadline):
    """Read only the explicitly declared Qwen model mount, with no download fallback."""
    root = Path("/kaggle/input")
    if not root.is_dir():
        raise RuntimeError("declared Kaggle model-source input root is absent")
    allowed = {"models", "qwen-lm", "qwen-3", "transformers", "Transformers", "0.6b", "1"}
    pending = [(root, 0)]
    candidates = []
    visited = 0
    while pending:
        directory, depth = pending.pop()
        if depth > 8:
            raise RuntimeError("declared model mount depth bound")
        for entry in sorted(directory.iterdir()):
            visited += 1
            if visited > 128:
                raise RuntimeError("declared model mount entry bound")
            if entry.is_dir() and entry.name in allowed:
                pending.append((entry, depth + 1))
            elif entry.name == "model.safetensors" and entry.is_file():
                tail = tuple(part.lower() for part in entry.parts[-5:])
                if tail == ("qwen-3", "transformers", "0.6b", "1", "model.safetensors"):
                    candidates.append(entry)
    if len(candidates) != 1:
        raise RuntimeError("expected exactly one declared Qwen V1 managed weight")
    path = candidates[0]
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root.resolve(strict=True)):
        raise RuntimeError("managed weight resolves outside declared input root")
    expected = next(row for row in ASSETS if row["filename"] == "model.safetensors")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size != expected["bytes"]:
        raise RuntimeError("managed weight size/type differs from original pin")
    started = time.monotonic()
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            deadline()
            digest.update(chunk)
            count += len(chunk)
    after = path.stat()
    stable = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
    result["managed_weight"] = {"model_source": MODEL_SOURCE, "path": str(path), "resolved_path": str(resolved),
        "bytes_read": count, "sha256": digest.hexdigest(), "expected_sha256": expected["sha256"],
        "stable_stat_before_after": stable, "hash_wall_seconds": time.monotonic() - started,
        "verified": False, "weight_bytes_written": 0}
    if count != expected["bytes"] or digest.hexdigest() != expected["sha256"] or not stable:
        raise RuntimeError("managed weight does not match original fixed revision SHA")
    result["managed_weight"]["verified"] = True
    return path


def run():
    started = time.monotonic()
    temporary = tempfile.TemporaryDirectory(prefix="hepta-qwen-managed-profile-v3-")
    root = Path(temporary.name)
    evidence = root / "evidence"
    evidence.mkdir()
    result = {"schema": "hepta.objective-qwen-managed-profile-restore.v3", "ok": False,
        "user_episodes": 0, "new_task_utility_samples": 0, "authenticated_agentd_source": False,
        "training_updates": 0, "model_loads": 0, "forward_attempts": 0, "forward_completed": 0,
        "downloaded_bytes": 0, "downloads": [], "package_install_attempts": 0,
        "resource_limits_changed": False, "old_native_3072_head_used": False,
        "declared_model_source": MODEL_SOURCE, "managed_weight_bytes_written": 0,
        "managed_mount_is_not_the_original_hf_revision": True,
        "known_mount_differences": {"tokenizer_config.json": {"mounted_bytes": 9676, "pinned_bytes": 9732},
            "README.md": {"mounted_bytes": 13864, "pinned_bytes": 13965}, "LICENSE": "absent in model-source"},
        "managed_metadata_sha256": MODEL_SOURCE_METADATA_SHA256,
        "managed_file_list_sha256": MODEL_SOURCE_FILE_LIST_SHA256}
    def record(name, value):
        (evidence / name).write_bytes(canonical(value) + b"\n")
    def deadline():
        if time.monotonic() - started > 540:
            raise RuntimeError("frozen wall budget exhausted")
    try:
        source = Path(__file__).read_bytes()
        (evidence / "SOURCE.py").write_bytes(source)
        result["source_sha256"] = sha(source)
        limits = {key: list(resource.getrlimit(getattr(resource, key))) for key in ("RLIMIT_FSIZE", "RLIMIT_AS", "RLIMIT_CPU")}
        result["resources"] = {"limits": limits, "disk_free": shutil.disk_usage(root).free, "python": platform.python_version(), "platform": platform.platform()}
        record("PREFLIGHT.json", result["resources"])
        maximum = max(row["bytes"] for row in ASSETS if row["filename"] != "model.safetensors")
        if limits["RLIMIT_FSIZE"][0] != resource.RLIM_INFINITY and limits["RLIMIT_FSIZE"][0] < maximum:
            raise RuntimeError("managed single-file limit below a pinned small asset; zero download")
        if shutil.disk_usage(root).free < 5 * 1024 ** 3:
            raise RuntimeError("fewer than 5 GiB disk available; zero download")
        managed_weight = verify_managed_weight(result, deadline)
        record("MANAGED_WEIGHT.json", result["managed_weight"])
        if importlib.util.find_spec("torch") is None:
            raise RuntimeError("runtime lacks torch; no torch installation")
        before = {}
        for name in PACKAGES:
            try:
                before[name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                before[name] = None
        result["dependencies_before"] = before
        if before != PACKAGES:
            target = root / "python_dependencies"
            result["package_install_attempts"] = 1
            command = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-deps", "--target", str(target), *[key + "==" + value for key, value in PACKAGES.items()]]
            with (evidence / "DEPENDENCY_INSTALL.log").open("wb") as stream:
                done = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=120, check=False)
            result["package_install_returncode"] = done.returncode
            if done.returncode:
                raise RuntimeError("bounded task-local dependency installation failed")
            sys.path.insert(0, str(target))
        import torch
        import transformers
        import tokenizers
        import safetensors
        import huggingface_hub
        from transformers import AutoModelForCausalLM, AutoTokenizer
        modules = {"torch": torch, "transformers": transformers, "tokenizers": tokenizers, "safetensors": safetensors, "huggingface_hub": huggingface_hub}
        result["dependencies_actual"] = {key: value.__version__ for key, value in modules.items()}
        if any(result["dependencies_actual"][key] != value for key, value in PACKAGES.items()):
            raise RuntimeError("imported dependency differs from frozen backend")
        if not torch.cuda.is_available():
            raise RuntimeError("T4 task lacks CUDA; no CPU substitution")
        result["resources"].update(device=torch.cuda.get_device_name(0), cuda=torch.version.cuda, cuda_memory_bytes=torch.cuda.get_device_properties(0).total_memory)
        record("RUNTIME.json", result)
        model_dir = root / "assets" / "qwen"
        model_dir.mkdir(parents=True)
        for row in ASSETS:
            if row["filename"] == "model.safetensors":
                # The large file is existing declared input, never copied into task output.
                (model_dir / row["filename"]).symlink_to(managed_weight)
                if not (model_dir / row["filename"]).is_symlink():
                    raise RuntimeError("managed input view was not a symlink")
                continue
            deadline()
            item = {"filename": row["filename"], "expected_bytes": row["bytes"], "expected_sha256": row["sha256"], "bytes_read": 0, "verified": False}
            result["downloads"].append(item)
            begun = time.monotonic()
            url = "https://huggingface.co/" + REPOSITORY + "/resolve/" + REVISION + "/" + row["filename"]
            request = urllib.request.Request(url, headers={"User-Agent": "HeptaResearch/pinned-public-model"})
            digest = hashlib.sha256()
            with urllib.request.urlopen(request, timeout=30) as remote, (model_dir / row["filename"]).open("xb") as stream:
                while chunk := remote.read(1024 * 1024):
                    deadline()
                    item["bytes_read"] += len(chunk)
                    result["downloaded_bytes"] += len(chunk)
                    if item["bytes_read"] > row["bytes"]:
                        raise RuntimeError("pinned file size exceeded")
                    digest.update(chunk)
                    stream.write(chunk)
            item.update(wall_seconds=time.monotonic() - begun, actual_sha256=digest.hexdigest())
            if item["bytes_read"] != row["bytes"] or digest.hexdigest() != row["sha256"]:
                raise RuntimeError("pinned file identity mismatch")
            item["verified"] = True
            record("DOWNLOAD_COST.json", {"downloaded_bytes": result["downloaded_bytes"], "downloads": result["downloads"]})
        body = fixture()
        values = [byte * 65536 for byte in body]
        decoded, text = decode_input(values)
        assert decoded == body
        (evidence / "INPUT_FIXTURE.json").write_bytes(body)
        torch.set_float32_matmul_precision("highest")
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": PREFIX + text}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
        tokens = tokenizer.encode(prompt, add_special_tokens=False)
        if not 1 <= len(tokens) <= 512:
            raise RuntimeError("prompt token limit; no truncation")
        deadline()
        begun = time.monotonic()
        result["model_loads"] += 1
        model = AutoModelForCausalLM.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False, torch_dtype=torch.float32, attn_implementation="eager")
        model.requires_grad_(False).eval().to("cuda")
        torch.cuda.synchronize()
        result["model_load_seconds"] = time.monotonic() - begun
        if model.config.hidden_size != 1024:
            raise RuntimeError("pinned hidden dimension mismatch")
        identity = {"schema": "hepta.objective-qwen-backend.v1", "repository": REPOSITORY, "revision": REVISION, "assets": ASSETS,
            "source_sha256": result["source_sha256"], "declared_model_source": MODEL_SOURCE, "managed_weight_sha256": result["managed_weight"]["sha256"], "input_profile": INPUT_PROFILE, "prompt_prefix": PREFIX, "output_profile": OUTPUT_PROFILE,
            "dependencies": result["dependencies_actual"], "python": platform.python_version(), "device": result["resources"]["device"], "cuda": torch.version.cuda,
            "dtype": "float32", "attention": "eager", "tf32": False, "max_prompt_tokens": 512,
            "model_class": type(model).__qualname__, "model_source_sha256": sha(Path(inspect.getsourcefile(type(model))).read_bytes()),
            "tokenizer_class": type(tokenizer).__qualname__, "tokenizer_source_sha256": sha(Path(inspect.getsourcefile(type(tokenizer))).read_bytes())}
        encoder_digest = sha(canonical(identity))
        record("ENCODER_IDENTITY.json", {"identity": identity, "encoder_digest": encoder_digest})
        record("PROMPT.json", {"body_sha256": sha(body), "prompt": prompt, "prompt_sha256": sha(prompt.encode()), "token_ids": tokens, "no_truncation": True})
        deadline()
        begun = time.monotonic()
        result["forward_attempts"] += 1
        with torch.inference_mode():
            hidden = model.model(input_ids=torch.tensor([tokens], dtype=torch.long, device="cuda"), use_cache=False, return_dict=True).last_hidden_state[0, -1, :].float().cpu().tolist()
        torch.cuda.synchronize()
        result["forward_completed"] += 1
        result["forward_seconds"] = time.monotonic() - begun
        if len(hidden) != 1024 or any(not math.isfinite(x) for x in hidden):
            raise RuntimeError("nonfinite or wrong-width hidden state")
        norm = math.sqrt(math.fsum(float(x) * float(x) for x in hidden))
        if not math.isfinite(norm) or norm <= 0:
            raise RuntimeError("invalid hidden norm")
        features = [round(float(x) / norm * 16777216) for x in hidden]
        if any(abs(x) > 16777216 for x in features):
            raise RuntimeError("normalized output range")
        input_digest = vector_digest(b"hepta.neuron.shared-encoder.input.q24.v1", values)
        feature_digest = vector_digest(b"hepta.neuron.shared-encoder.feature.q24.v1", features)
        record("ACTUAL_FORWARD.json", {"source_authentication": "absent-explicit-protocol-fixture", "request_id": "fixture.objective-qwen.1",
            "generation": 1, "encoder_digest": encoder_digest, "input_digest": input_digest, "input_features_q24": values,
            "feature_digest": feature_digest, "feature_vector_q24": features, "raw_hidden_f32": hidden, "normalization_l2_f64": norm,
            "output_profile": OUTPUT_PROFILE, "native_shared_encoder_owner_executed": False})
        result.update(ok=True, encoder_digest=encoder_digest, input_digest=input_digest, feature_digest=feature_digest,
            input_bytes=len(body), prompt_tokens=len(tokens), output_width=len(features))
    except Exception as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        result["wall_seconds"] = time.monotonic() - started
        record("RESULT.json", result)
        with tarfile.open(Path.cwd() / "objective_qwen_evidence.tar.xz", "x:xz") as archive:
            for path in sorted(evidence.iterdir()):
                archive.add(path, arcname=path.name, recursive=False)
        print(json.dumps(result, sort_keys=True), flush=True)
    temporary.cleanup()
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(run())
