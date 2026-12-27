"""Pinned Qwen restoration plus one exact signed-test-fixture body forward.

Not an authenticated Episode, user-utility trial, or trained Cell. No resource
limit changes. The declared managed weight is read-only input; exact pinned
small assets are checked against original pins. No package/network install.
This is a new preinstalled backend identity, not the historical Python stack.
"""
from pathlib import Path
import base64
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
import sys
import tarfile
import tempfile
import time
import traceback
import zlib

REPOSITORY = "Qwen/Qwen3-0.6B"
REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"
MODEL_SOURCE = "qwen-lm/qwen-3/transformers/0.6b/1"
MODEL_SOURCE_METADATA_SHA256 = "a1432c83a34dfd97c4fe9dc67e81bc292830cc92fb5819c8535aee2c47efdbe8"
MODEL_SOURCE_FILE_LIST_SHA256 = "8caa3caea5313362f76063151171e0135b5ba76ac732b9458873a7f7fdd67736"
ASSETS = [{'filename': 'LICENSE', 'bytes': 11343, 'sha256': '832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e'}, {'filename': 'README.md', 'bytes': 13965, 'sha256': '1ab64a26fcb3b461423b89a433a8c858f1bf8d4086f979cbb3ff878d47cf20e9'}, {'filename': 'config.json', 'bytes': 726, 'sha256': '660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd'}, {'filename': 'generation_config.json', 'bytes': 239, 'sha256': '2325da0f15bb848e018c5ae071b7943332e9f871d6b60e2ed22ca97d4cb993d2'}, {'filename': 'merges.txt', 'bytes': 1671853, 'sha256': '8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5'}, {'filename': 'model.safetensors', 'bytes': 1503300328, 'sha256': 'f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b'}, {'filename': 'tokenizer.json', 'bytes': 11422654, 'sha256': 'aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'}, {'filename': 'tokenizer_config.json', 'bytes': 9732, 'sha256': 'd5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101'}, {'filename': 'vocab.json', 'bytes': 2776833, 'sha256': 'ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910'}]
PACKAGES = {"transformers": "5.20.2", "tokenizers": "0.23.3", "safetensors": "0.8.0", "huggingface_hub": "1.33.0"}
EXACT_HF_METADATA = {"LICENSE":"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","README.md":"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","tokenizer_config.json":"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"}
PRESTAGED_HF_BYTES = 35040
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
    # Only the synthetic ObjectiveFunction body, never a live user run or grant.
    body = b'{"objectiveId":"capture.1","requestDigest":"6d9279bad1f32f01e516b27c075a53d2c5d6f35804d6312eadeaff40a3299b97","principalScope":{"scopeId":"principal.production","scopeDigest":"3333333333333333333333333333333333333333333333333333333333333333"},"successPredicates":[{"id":"task.success","axis":"task.success.ratio","relation":"gte","boundQ32":2147483648,"evidenceSource":"observer.task"}],"terminalConditions":[{"id":"task.terminal","axis":"task.terminal","relation":"eq","boundQ32":4294967296,"evidenceSource":"observer.task"}],"hardConstraints":[{"id":"resource.effects.6","class":"principal","axis":"resource.effects","relation":"lte","boundQ32":0,"evidenceSource":"profile.resource"},{"id":"resource.network.5","class":"principal","axis":"resource.network","relation":"lte","boundQ32":0,"evidenceSource":"profile.resource"},{"id":"risk.abstention","class":"principal","axis":"risk.abstention.value","relation":"eq","boundQ32":1,"evidenceSource":"profile.risk"},{"id":"risk.compensation","class":"principal","axis":"risk.compensation.value","relation":"eq","boundQ32":0,"evidenceSource":"profile.risk"},{"id":"risk.rollback","class":"principal","axis":"risk.rollback.value","relation":"eq","boundQ32":1,"evidenceSource":"profile.risk"},{"id":"risk.class","class":"principal","axis":"risk.value","relation":"eq","boundQ32":0,"evidenceSource":"profile.risk"},{"id":"resource.compute.3","class":"environment","axis":"resource.compute","relation":"lte","boundQ32":50000,"evidenceSource":"profile.resource"},{"id":"resource.memory.4","class":"environment","axis":"resource.memory","relation":"lte","boundQ32":4096,"evidenceSource":"profile.resource"},{"id":"latency.ceiling","class":"task","axis":"latency.micros","relation":"lte","boundQ32":5000,"evidenceSource":"observer.clock"},{"id":"resource.time.1","class":"task","axis":"resource.time","relation":"lte","boundQ32":10000,"evidenceSource":"profile.resource"},{"id":"resource.tokens.2","class":"task","axis":"resource.tokens","relation":"lte","boundQ32":1000,"evidenceSource":"profile.resource"}],"evidenceRequirements":[{"id":"evidence.quality","axis":"evidence.confidence","minimumConfidencePpm":900000,"evidenceSource":"observer.evidence","terminal":true}],"allowedActionClasses":[{"id":"abstain","confirmation":"not_required"},{"id":"action.read","confirmation":"not_required"}],"forbiddenActionClasses":[],"softUtilityDimensions":[],"resourceEndowment":{"timeMicros":10000,"tokenCount":1000,"computeMicros":50000,"memoryBytes":4096,"networkBytes":0,"externalEffectCount":0},"deadlineUnixMs":253402300799000,"revision":1}'
    if len(body) != 2576 or sha(body) != "8b3e8c8228263c0281cfdd2b76b0dac2e4234c776ed747c83c14e394d2be2159":
        raise RuntimeError("repository AuthBus fixture changed")
    return body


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
    temporary = tempfile.TemporaryDirectory(prefix="hepta-qwen-managed-profile-cpu-v6-")
    root = Path(temporary.name)
    evidence = root / "evidence"
    evidence.mkdir()
    result = {"schema": "hepta.objective-qwen-managed-profile-restore.cpu-v6", "ok": False,
        "user_episodes": 0, "new_task_utility_samples": 0, "authenticated_agentd_source": False,
        "training_updates": 0, "model_loads": 0, "forward_attempts": 0, "forward_completed": 0,
        "downloaded_bytes": 0, "downloads": [], "package_install_attempts": 0,
        "resource_limits_changed": False, "old_native_3072_head_used": False,
        "declared_model_source": MODEL_SOURCE, "managed_weight_bytes_written": 0,
        "backend_epoch": "preinstalled-provider-cpu-v6", "uses_historical_backend": False,
        "prestaged_original_metadata_bytes": PRESTAGED_HF_BYTES, "mounted_small_bytes_read": 0,
        "small_asset_verification": [], "network_enabled_by_task": False,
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
        if before != PACKAGES or platform.python_version() != "3.13.18":
            raise RuntimeError("preinstalled managed CPU V6 environment differs from frozen backend; no installations")
        if set(EXACT_HF_METADATA) != {"LICENSE", "README.md", "tokenizer_config.json"}:
            raise RuntimeError("unexpected prestaged metadata roster")
        model_dir = root / "assets" / "qwen"
        model_dir.mkdir(parents=True)
        for row in ASSETS:
            deadline()
            name = row["filename"]
            target = model_dir / name
            if name == "model.safetensors":
                target.symlink_to(managed_weight)
                if not target.is_symlink() or target.resolve(strict=True) != managed_weight.resolve(strict=True):
                    raise RuntimeError("managed weight input view binding failed")
                continue
            begun = time.monotonic()
            item = {"filename": name, "expected_bytes": row["bytes"], "expected_sha256": row["sha256"], "verified": False}
            result["small_asset_verification"].append(item)
            if name in EXACT_HF_METADATA:
                item["origin"] = "prestaged-exact-public-hf-revision"
                inflater = zlib.decompressobj()
                data = inflater.decompress(base64.b64decode(EXACT_HF_METADATA[name], validate=True), row["bytes"] + 1)
                if not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
                    raise RuntimeError("prestaged metadata decoding boundary")
            else:
                item["origin"] = "declared-managed-input"
                source_path = managed_weight.parent / name
                if source_path.resolve(strict=True).parent != managed_weight.resolve(strict=True).parent:
                    raise RuntimeError("managed small asset resolves outside declared model directory")
                with source_path.open("rb") as stream:
                    data = stream.read(row["bytes"] + 1)
                result["mounted_small_bytes_read"] += len(data)
            item.update(actual_sha256=sha(data), bytes_read=len(data), wall_seconds=time.monotonic() - begun)
            if len(data) != row["bytes"] or sha(data) != row["sha256"]:
                raise RuntimeError("pinned small asset identity mismatch: " + name)
            with target.open("xb") as stream:
                stream.write(data)
            item["verified"] = True
        if len(result["small_asset_verification"]) != 8 or not all(item["verified"] for item in result["small_asset_verification"]):
            raise RuntimeError("incomplete exact asset set")
        result["verified_asset_count"] = 9
        record("SMALL_ASSET_VERIFICATION.json", result["small_asset_verification"])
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
        if torch.__version__ != "2.11.0+cpu" or torch.version.cuda is not None or torch.cuda.is_available():
            raise RuntimeError("explicit CPU V6 task requires exact CPU-only torch; no device fallback")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.manual_seed(4379)
        result["resources"].update(device="cpu", cuda=None, torch_threads=torch.get_num_threads(), torch_interop=torch.get_num_interop_threads(),
                                  deterministic=torch.are_deterministic_algorithms_enabled(), machine=platform.machine(), processor=platform.processor())
        if result["resources"]["torch_threads"] != 1 or result["resources"]["torch_interop"] != 1:
            raise RuntimeError("CPU V6 single-thread execution binding")
        record("RUNTIME.json", result)
        body = fixture()
        values = [byte * 65536 for byte in body]
        decoded, text = decode_input(values)
        assert decoded == body
        (evidence / "INPUT_FIXTURE.json").write_bytes(body)
        torch.set_float32_matmul_precision("highest")
        tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": PREFIX + text}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
        tokens = tokenizer.encode(prompt, add_special_tokens=False)
        if not 1 <= len(tokens) <= 1024:
            raise RuntimeError("prompt token limit; no truncation")
        deadline()
        begun = time.monotonic()
        result["model_loads"] += 1
        model = AutoModelForCausalLM.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False, dtype=torch.float32, attn_implementation="eager")
        model.requires_grad_(False).eval().to("cpu")
        result["model_load_seconds"] = time.monotonic() - begun
        if any(p.device.type != "cpu" or p.dtype != torch.float32 or p.requires_grad for p in model.parameters()):
            raise RuntimeError("explicit CPU V6 model execution identity")
        if model.config._attn_implementation != "eager":
            raise RuntimeError("actual model dtype/attention differs from CPU V6 policy")
        if model.config.hidden_size != 1024:
            raise RuntimeError("pinned hidden dimension mismatch")
        identity = {"schema": "hepta.objective-qwen-backend.preinstalled-cpu-v6", "repository": REPOSITORY, "revision": REVISION, "assets": ASSETS,
            "source_sha256": result["source_sha256"], "declared_model_source": MODEL_SOURCE, "managed_weight_sha256": result["managed_weight"]["sha256"], "input_profile": INPUT_PROFILE, "prompt_prefix": PREFIX, "output_profile": OUTPUT_PROFILE,
            "dependencies": result["dependencies_actual"], "python": platform.python_version(), "device": result["resources"]["device"], "cuda": torch.version.cuda,
            "dtype": "float32", "attention": "eager", "tf32": False, "max_prompt_tokens": 1024,
            "torch_threads": 1, "torch_interop_threads": 1, "deterministic_algorithms": True, "seed": 4379,
            "machine": platform.machine(), "processor": platform.processor(),
            "model_class": type(model).__qualname__, "model_source_sha256": sha(Path(inspect.getsourcefile(type(model))).read_bytes()),
            "tokenizer_class": type(tokenizer).__qualname__, "tokenizer_source_sha256": sha(Path(inspect.getsourcefile(type(tokenizer))).read_bytes())}
        encoder_digest = sha(canonical(identity))
        record("ENCODER_IDENTITY.json", {"identity": identity, "encoder_digest": encoder_digest})
        record("PROMPT.json", {"body_sha256": sha(body), "prompt": prompt, "prompt_sha256": sha(prompt.encode()), "token_ids": tokens, "no_truncation": True})
        deadline()
        begun = time.monotonic()
        if result["verified_asset_count"] != 9 or result["managed_weight"]["verified"] is not True:
            raise RuntimeError("pre-forward exact asset verification missing")
        result["forward_attempts"] += 1
        with torch.inference_mode():
            hidden = model.model(input_ids=torch.tensor([tokens], dtype=torch.long, device="cpu"), use_cache=False, return_dict=True).last_hidden_state[0, -1, :].float().cpu().tolist()
        result["forward_completed"] += 1
        result["forward_device"] = "cpu"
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
        record("ACTUAL_FORWARD.json", {"source_authentication": "not-supplied-to-cloud-repository-signed-fixture-body-only", "request_id": "fixture.objective-qwen.preinstalled-cpu-v6",
            "generation": 6, "encoder_digest": encoder_digest, "input_digest": input_digest, "input_features_q24": values,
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
