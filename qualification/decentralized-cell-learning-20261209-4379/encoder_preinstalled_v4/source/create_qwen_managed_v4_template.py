from pathlib import Path
import hashlib

root = Path(__file__).resolve().parent
raw = (root / 'qwen_profile_restore_v3.py').read_bytes()
assert hashlib.sha256(raw).hexdigest() == '5aab252ea8f2570a32629a43ffb5d83863809b85fdbe8adaa1ea8987da503156'
s = raw.decode()
s = s.replace('small assets remain bounded ordinary downloads. No large weight is written.', 'small assets are checked against original pins. No package/network install.\nThis is a new preinstalled backend identity, not the historical Python stack.')
s = s.replace('import hashlib\n', 'import base64\nimport hashlib\n', 1).replace('import urllib.request\n', 'import zlib\n')
s = s.replace('import subprocess\n', '')
s = s.replace('PACKAGES = {"transformers": "4.57.3", "tokenizers": "0.22.2", "safetensors": "0.8.0", "huggingface_hub": "0.36.0"}', '''PACKAGES = {"transformers": "5.20.2", "tokenizers": "0.23.3", "safetensors": "0.8.0", "huggingface_hub": "1.33.0"}
EXACT_HF_METADATA = __PINNED_HF_METADATA_V4__
PRESTAGED_HF_BYTES = 35040''')
s = s.replace('hepta-qwen-managed-profile-v3-', 'hepta-qwen-managed-profile-v4-')
s = s.replace('hepta.objective-qwen-managed-profile-restore.v3', 'hepta.objective-qwen-managed-profile-restore.v4')
s = s.replace('"declared_model_source": MODEL_SOURCE, "managed_weight_bytes_written": 0,', '''"declared_model_source": MODEL_SOURCE, "managed_weight_bytes_written": 0,
        "backend_epoch": "preinstalled-provider-v4", "uses_historical_backend": False,
        "prestaged_original_metadata_bytes": PRESTAGED_HF_BYTES, "mounted_small_bytes_read": 0,
        "small_asset_verification": [], "network_enabled_by_task": False,''')
start = s.index('        if before != PACKAGES:')
end = s.index('        import torch\n', start)
s = s[:start] + '''        if before != PACKAGES or platform.python_version() != "3.13.18":
            raise RuntimeError("preinstalled managed V4 environment differs from frozen backend; no installations")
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
''' + s[end:]
start = s.index('        model_dir = root / "assets" / "qwen"', s.index('        record("RUNTIME.json", result)'))
end = s.index('        body = fixture()', start)
s = s[:start] + s[end:]
s = s.replace('torch_dtype=torch.float32, attn_implementation="eager"', 'dtype=torch.float32, attn_implementation="eager"')
s = s.replace('hepta.objective-qwen-backend.v1', 'hepta.objective-qwen-backend.preinstalled-v4')
s = s.replace('"generation": 1, "encoder_digest": encoder_digest', '"generation": 4, "encoder_digest": encoder_digest')
s = s.replace('"request_id": "fixture.objective-qwen.1"', '"request_id": "fixture.objective-qwen.preinstalled-v4"')
s = s.replace('        if model.config.hidden_size != 1024:', '''        if next(model.parameters()).dtype != torch.float32 or model.config._attn_implementation != "eager":
            raise RuntimeError("actual model dtype/attention differs from V4 policy")
        if model.config.hidden_size != 1024:''')
s = s.replace('        result["forward_attempts"] += 1', '''        if result["verified_asset_count"] != 9 or result["managed_weight"]["verified"] is not True:
            raise RuntimeError("pre-forward exact asset verification missing")
        result["forward_attempts"] += 1''')
assert s.count('__PINNED_HF_METADATA_V4__') == 1
assert 'subprocess' not in s and 'urllib' not in s and 'pip' not in s
assert s.count('model.model(input_ids=') == 1
assert s.count('record("RUNTIME.json", result)') == 1
compile(s, 'qwen_profile_restore_v4.template.py', 'exec')
(root / 'qwen_profile_restore_v4.template.py').write_text(s)
print(len(s.encode()), hashlib.sha256(s.encode()).hexdigest())
