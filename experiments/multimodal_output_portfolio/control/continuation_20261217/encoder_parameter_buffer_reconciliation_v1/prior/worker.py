"""Independent desktop CPU encoder gate; no download, installation, training or generation."""
import argparse
import hashlib
import importlib.metadata as md
import json
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import wave
import zipfile
import zlib

REV = "f9972ac22e696a105c482202646979e33e4b5a1e"
TF_REV = "c4c4605f961877852b89b97478536bb3a26b6fd1"
API_SHA = "b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
TF_PINS = {
    "__init__.py": "49fb16f2b49313c6a11e1795ec14718e7b6707ae",
    "processing_utils.py": "56bc8bb06fbc3b9f8bdd5508bae9e09e647e5268",
    "audio_utils.py": "4f4cfdd6e41f151e1e0c9a122c79b6d33a310558",
    "video_utils.py": "c35a534eb47f4f9eb68a656b98900f8a609b6e30",
    "video_processing_utils.py": "578cad3a0c2803892b7e3813805098ba96cb1e4d",
    "models/embedding_gemma2/modeling_embedding_gemma2.py": "0a3a1b0ddfd79b8945a803484f438647774e7c9a",
    "models/embedding_gemma2/processing_embedding_gemma2.py": "bb8e30a10de574acd6f34f4fdd7b95f9d4f84866",
    "models/embedding_gemma2/video_processing_embedding_gemma2.py": "edd2c4011842e683ca8a1eab86bb7f3d40fd7f46",
    "models/gemma4/feature_extraction_gemma4.py": "e1259fea2cc92e6052491ef376717c34ef3792ce",
    "models/auto/feature_extraction_auto.py": "4634829adcbcae6d2c988020ec55e9644d746e2c",
}
MODES = ("text", "image", "audio", "video")
ORDER = [(m, 0, "base") for m in MODES] + [(m, 1, "control") for m in MODES]
ORDER += [(m, 0, "repeat") for m in reversed(MODES)]
START, OUT = time.monotonic(), None
R = {"schema": "hepta.encoder.four-input-cpu-science.v1", "revision": REV, "forwards": 0,
     "encoder_numerical_gate_passed": False, "generation_accepted": False,
     "semantic_quality_accepted": False, "portfolio_policy_accepted": False,
     "training_performed": False, "model_downloaded": False}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def identity(path):
    with Path(path).open("rb") as f:
        a = os.fstat(f.fileno())
        sha, git = hashlib.sha256(), hashlib.sha1(b"blob " + str(a.st_size).encode() + b"\0")
        for chunk in iter(lambda: f.read(1048576), b""):
            sha.update(chunk)
            git.update(chunk)
        b = os.fstat(f.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(a) == stamp(b), "SOURCE_CHANGED_DURING_READ")
    return {"bytes": a.st_size, "sha256": sha.hexdigest(), "git": git.hexdigest()}


def loading_info_json(loading):
    """Preserve pinned loading diagnostics; sets become deterministic JSON arrays."""
    def set_default(value):
        if type(value) is not set:
            raise TypeError("Unsupported loading JSON type: " + type(value).__name__)
        key = lambda item: json.dumps(item, ensure_ascii=True, sort_keys=True, allow_nan=False)
        return sorted(value, key=key)
    return json.loads(json.dumps(loading, sort_keys=True, allow_nan=False, default=set_default))


def failure_fields(fields):
    """Bound stdout diagnostics; existing full/report field limits stay unchanged."""
    limits = {"error_type": 64, "error": 256, "traceback": 960}
    values = {key: fields[key] for key in limits}
    out = {key: value if len(value) <= limits[key] else
           value[:limits[key]//2] + value[-(limits[key]-limits[key]//2):]
           for key, value in values.items()}
    out["middle_omitted"] = [key for key in limits if len(values[key]) > limits[key]]
    out["original_character_counts"] = {key: len(value) for key, value in values.items()}
    return out


def save(name, data):
    raw = (json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()
    need(len(raw) <= 262144, "JSON_TOO_LARGE")
    p = OUT / name
    with p.with_name(p.name + ".preparing").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)


def assets(root, api):
    result = {}
    for row in api["siblings"]:
        p = root / row["rfilename"]
        need(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()), "ASSET_PATH:" + p.name)
        need(p.is_file() and p.stat().st_size == row["size"], "ASSET_SIZE:" + p.name)
        x = identity(p)
        need(x["sha256"] == row["lfs"]["sha256"] if "lfs" in row else x["git"] == row["blobId"], "ASSET_HASH:" + p.name)
        result[row["rfilename"]] = x
    return result


def chunk(tag, body):
    return tag + struct.pack("<I", len(body)) + body + b"\0" * (len(body) % 2)


def frame(left):
    return bytes(c for y in range(32) for x in range(32)
                 for c in ((255, 0, 0) if left <= x < left + 8 and 12 <= y < 20 else (0, 0, 255)))


def fixtures():
    frames = [frame(x) for x in (2, 8, 14, 20)]
    for bit in (0, 1):
        (OUT / f"{bit}.txt").write_text("A red square moves " + ("right to left." if bit else "left to right."), encoding="utf-8")
        rgb = frame(20 if bit else 2)
        rows = b"".join(b"\0" + rgb[i*96:(i+1)*96] for i in range(32))
        pc = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t+d))
        png = b"\x89PNG\r\n\x1a\n" + pc(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0))
        (OUT / f"{bit}.png").write_bytes(png + pc(b"IDAT", zlib.compress(rows, 9)) + pc(b"IEND", b""))
        period = 16 if bit else 32
        pcm = b"".join(struct.pack("<h", 8192 if i % period < period//2 else -8192) for i in range(16000))
        with wave.open(str(OUT / f"{bit}.wav"), "wb") as f:
            f.setparams((1, 2, 16000, 16000, "NONE", "not compressed"))
            f.writeframes(pcm)
        avih = struct.pack("<14I", 500000, 6144, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0)
        strh = struct.pack("<4s4sIHHIIIIIIIIhhhh", b"vids", b"DIB ", 0, 0, 0, 0, 1, 2, 0, 4, 3072, 0xffffffff, 0, 0, 0, 32, 32)
        strf = struct.pack("<IiiHHIIiiII", 40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0)
        hdrl = chunk(b"LIST", b"hdrl" + chunk(b"avih", avih) + chunk(b"LIST", b"strl" + chunk(b"strh", strh) + chunk(b"strf", strf)))
        chosen = frames[::-1] if bit else frames
        bgr = [bytes(f[(31-y)*96+x*3+c] for y in range(32) for x in range(32) for c in (2, 1, 0)) for f in chosen]
        movi = chunk(b"LIST", b"movi" + b"".join(chunk(b"00db", f) for f in bgr))
        idx = b"".join(struct.pack("<4sIII", b"00db", 16, 4+i*3080, 3072) for i in range(4))
        (OUT / f"{bit}.avi").write_bytes(chunk(b"RIFF", b"AVI " + hdrl + movi + chunk(b"idx1", idx)))
    save("media.json", {p.name: identity(p) for p in sorted(OUT.iterdir())})
    return frames


def decode(mode, bit, expected, np, av, Image, VideoMetadata):
    p = OUT / (str(bit) + {"text": ".txt", "image": ".png", "audio": ".wav", "video": ".avi"}[mode])
    info = {"file": p.name, **identity(p)}
    if mode == "text":
        return {"text": [p.read_text(encoding="utf-8")]}, info
    if mode == "image":
        with Image.open(p) as image:
            need(image.format == "PNG" and image.mode == "RGB" and image.size == (32, 32), "PNG_FORMAT")
            data = image.copy()
        need(data.tobytes() == frame(20 if bit else 2), "PNG_PIXELS")
        return {"images": [data], "images_kwargs": {"max_soft_tokens": 70}}, info
    if mode == "audio":
        with wave.open(str(p), "rb") as f:
            need(f.getparams()[:4] == (1, 2, 16000, 16000) and f.getcomptype() == "NONE", "WAV_FORMAT")
            raw = f.readframes(16001)
        need(len(raw) == 32000, "WAV_SIZE")
        info.update(pcm_sha256=hashlib.sha256(raw).hexdigest(), samples=16000, sampling_rate=16000)
        return {"audio": [np.frombuffer(raw, "<i2").astype(np.float32)/32768], "sampling_rate": 16000}, info
    with av.open(str(p)) as container:
        need(len(container.streams.video) == 1 and len(container.streams.audio) == 0, "AVI_STREAMS")
        stream = container.streams.video[0]
        stream.codec_context.thread_count = 1
        need(stream.frames == 4 and stream.average_rate == 2 and stream.width == stream.height == 32, "AVI_HEADER")
        frames = list(container.decode(video=0))
        need(len(frames) == 4, "AVI_DECODE_COUNT")
        pts = [None if f.pts is None else float(f.pts*f.time_base) for f in frames]
        data = np.stack([f.to_ndarray(format="rgb24") for f in frames])
        info.update(codec=stream.codec_context.name, fps=float(stream.average_rate), pts_seconds=pts,
                    duration_ticks=stream.duration, time_base=str(stream.time_base))
    need(pts == [0.0, 0.5, 1.0, 1.5] and data.shape == (4, 32, 32, 3), "AVI_TIMING_SHAPE")
    need(data.tobytes() == b"".join(expected[::-1] if bit else expected), "AVI_PIXELS")
    meta = VideoMetadata(total_num_frames=4, fps=2.0, width=32, height=32, duration=2.0,
                         video_backend="pyav", frames_indices=[0, 1, 2, 3])
    info["decoded_sha256"] = hashlib.sha256(data.tobytes()).hexdigest()
    return {"videos": [data], "videos_kwargs": {"video_metadata": [meta], "do_sample_frames": False,
            "max_soft_tokens": 70, "add_timestamps": False}, "return_metadata": True}, info


def deadline(signum, frame):
    raise TimeoutError("WORKER_DEADLINE")


def main():
    global OUT
    parser = argparse.ArgumentParser()
    for name in ("model-dir", "model-api", "runtime-lock", "output-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    need(platform.system() == "Linux" and args.model_dir.is_absolute() and args.model_dir.is_dir(), "EXISTING_LINUX_MODEL_INPUT_REQUIRED")
    need(args.output_dir.is_absolute() and not args.output_dir.exists(), "FRESH_OUTPUT_DIRECTORY_REQUIRED")
    args.output_dir.mkdir(mode=0o700)
    OUT = args.output_dir
    R["source"] = identity(__file__)
    R["rlimits_unchanged"] = {str(k): resource.getrlimit(k) for k in (resource.RLIMIT_AS, resource.RLIMIT_FSIZE, resource.RLIMIT_CPU)}
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 540)
    need(args.model_api.stat().st_size == 6684 and args.runtime_lock.stat().st_size <= 65536, "INPUT_METADATA_SIZE")
    raw = args.model_api.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == API_SHA, "FIXED_API_ORIGINAL")
    api = json.loads(raw)
    need(api["sha"] == REV and len(api["siblings"]) == 15, "MODEL_REVISION")
    R["assets_before"] = assets(args.model_dir, api)
    lock_raw = args.runtime_lock.read_bytes()
    lock = json.loads(lock_raw)
    canonical = lambda s: s.lower().replace("_", "-").replace(".", "-")
    installed = {canonical(d.metadata["Name"]): d.version for d in md.distributions() if d.metadata.get("Name")}
    R.update(environment=installed, runtime_lock_sha256=hashlib.sha256(lock_raw).hexdigest())
    required = {"torch", "torchvision", "transformers", "numpy", "pillow", "av", "huggingface-hub", "tokenizers", "safetensors"}
    need(lock.get("schema") == "hepta.encoder.environment-lock.v1" and lock.get("python") == platform.python_version(), "PYTHON_LOCK")
    need(required <= installed.keys() and lock.get("packages") == installed, "COMPLETE_ENVIRONMENT_LOCK")
    need(installed["transformers"] == "5.19.0" and lock.get("transformers_commit") == TF_REV, "TRANSFORMERS_VERSION")
    tfroot = Path(md.distribution("transformers").locate_file("transformers"))
    R["transformers_sources"] = {name: identity(tfroot/name) for name in TF_PINS}
    need(all(R["transformers_sources"][n]["git"] == pin for n, pin in TF_PINS.items()), "TRANSFORMERS_SOURCE_BYTES")
    for k, v in {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
                 "TOKENIZERS_PARALLELISM": "false", "CUBLAS_WORKSPACE_CONFIG": ":4096:8"}.items():
        os.environ[k] = v
    sys.dont_write_bytecode = True
    import numpy as np
    import torch
    import av
    from PIL import Image
    from transformers import AutoModel, AutoProcessor
    from transformers.video_utils import VideoMetadata
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(0)
    np.random.seed(0)
    torch.use_deterministic_algorithms(True)
    need(torch.version.cuda is None and installed["torch"] == "2.14.1+cpu"
         and installed["torchvision"] == "0.29.2+cpu", "FIXED_CPU_ONLY_BACKEND")
    mem = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    host_free = int(mem["MemAvailable"].split()[0])*1024
    R["backend"] = {"device": "cpu", "torch": torch.__version__, "cuda": torch.version.cuda,
                    "host_free_before": host_free, "cpu_threads": torch.get_num_threads(),
                    "interop_threads": torch.get_num_interop_threads(),
                    "ffmpeg": av.library_versions, "zlib": zlib.ZLIB_RUNTIME_VERSION,
                    "gpu_operations": 0, "memory_reserved": False}
    need(host_free >= 8*1024**3, "CPU_MEMORY_OBSERVATION")
    expected_frames = fixtures()
    processor = AutoProcessor.from_pretrained(str(args.model_dir), local_files_only=True, trust_remote_code=False)
    need(processor.feature_extractor.sampling_rate == 16000 and processor.feature_extractor.dither == 0, "AUDIO_PROCESSOR")
    model, loading = AutoModel.from_pretrained(str(args.model_dir), local_files_only=True, trust_remote_code=False,
                                              dtype=torch.float32, attn_implementation="eager", output_loading_info=True)
    R["loading_info"] = loading_info_json(loading)
    need(not any(loading.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")), "INCOMPLETE_LOAD")
    need(model.vision_tower is not None and model.audio_tower is not None, "ALL_TOWERS_REQUIRED")
    need(all(p.dtype == torch.float32 for p in model.parameters()), "FLOAT32_PARAMETERS")
    model = model.to("cpu").eval()
    need(all(p.device.type == "cpu" for p in model.parameters()), "CPU_PARAMETERS")
    R["parameters"] = sum(p.numel() for p in model.parameters())
    R["processor"] = {"class": type(processor).__name__, "tokenizer": type(processor.tokenizer).__name__,
                      "audio": type(processor.feature_extractor).__name__, "image": type(processor.image_processor).__name__,
                      "video": type(processor.video_processor).__name__, "tokenizer_length": len(processor.tokenizer)}
    R["modality_token_ids"] = {m: getattr(processor, m+"_token_id") for m in ("image", "audio", "video")}
    need(all(token == getattr(model.config, m+"_token_id") for m, token in R["modality_token_ids"].items()), "TOKEN_ALIGNMENT")
    counts, handles = {"vision": 0, "audio": 0, "language": 0}, []
    for name, module in (("vision", model.vision_tower), ("audio", model.audio_tower), ("language", model.language_model)):
        def hook(module, args, name=name):
            counts[name] += 1
        handles.append(module.register_forward_pre_hook(hook))
    records, vectors = [], []
    with (OUT/"vectors.f32le").open("xb", buffering=0) as binary, (OUT/"forwards.jsonl").open("xb", buffering=0) as logs:
        for i, (mode, bit, label) in enumerate(ORDER):
            need(time.monotonic()-START < 540, "FORWARD_DEADLINE")
            start = time.monotonic()
            args_in, media = decode(mode, bit, expected_frames, np, av, Image, VideoMetadata)
            inputs = processor(**args_in, return_tensors="pt", padding=True, truncation=False)
            video_meta = inputs.pop("video_metadata", None)
            special = {"text": set(), "image": {"pixel_values", "image_position_ids"}, "audio": {"input_features", "input_features_mask"},
                       "video": {"pixel_values_videos", "video_position_ids", "num_frames_per_video"}}[mode]
            need(special <= inputs.keys() and len({"pixel_values", "pixel_values_videos", "input_features"} & inputs.keys()) == int(mode != "text"), "MODALITY_INPUTS")
            if mode == "video":
                need(video_meta is not None and inputs["num_frames_per_video"].tolist() == [4], "ALL_VIDEO_FRAMES_REQUIRED")
            need(inputs["input_ids"].shape[0] == 1 and inputs["input_ids"].shape[1] <= 1024, "TOKEN_BUDGET")
            need(sum(v.numel()*v.element_size() for v in inputs.values()) <= 16*1024**2, "TENSOR_BUDGET")
            need(all(bool(torch.isfinite(v).all()) for v in inputs.values()), "NONFINITE_INPUT")
            shapes = {k: {"shape": list(v.shape), "dtype": str(v.dtype), "sha256": hashlib.sha256(v.cpu().contiguous().numpy().tobytes()).hexdigest()} for k, v in inputs.items()}
            before = counts.copy()
            moved = {k: v.to("cpu") for k, v in inputs.items()}
            with torch.inference_mode():
                hidden = model(**moved).last_hidden_state
                need(tuple(hidden.shape) == (1, inputs["input_ids"].shape[1], 768) and bool(torch.isfinite(hidden).all()), "HIDDEN_OUTPUT")
                mask = moved["attention_mask"].unsqueeze(-1).float()
                need(bool((mask.sum(1) > 0).all()), "EMPTY_POOLING_MASK")
                pooled = (hidden.float()*mask).sum(1)/mask.sum(1)
                need(bool(torch.isfinite(pooled).all()) and float(torch.linalg.vector_norm(pooled)) > 0, "INVALID_POOL")
                unit = torch.nn.functional.normalize(pooled, p=2, dim=-1)
            vector = np.stack([pooled[0].cpu().numpy(), unit[0].cpu().numpy()]).astype("<f4")
            need(bool(np.isfinite(vector).all()) and abs(float(np.linalg.norm(vector[1].astype(np.float64)))-1) <= 1e-5, "UNIT_VECTOR")
            delta = {k: counts[k]-before[k] for k in counts}
            need(delta == {"vision": int(mode in ("image", "video")), "audio": int(mode == "audio"), "language": 1}, "TOWER_COUNTS")
            raw_vector = vector.tobytes()
            binary.write(raw_vector)
            os.fsync(binary.fileno())
            row = {"index": i, "modality": mode, "case": label, "media": media, "inputs": shapes,
                   "input_ids": inputs["input_ids"].tolist(), "attention_mask": inputs["attention_mask"].tolist(),
                   "tower_calls": delta, "video_metadata_returned": video_meta is not None, "hidden_shape": list(hidden.shape),
                   "vector_offset": i*6144, "vector_bytes": 6144, "vector_sha256": hashlib.sha256(raw_vector).hexdigest(),
                   "elapsed_seconds": time.monotonic()-start}
            logs.write((json.dumps(row, sort_keys=True, allow_nan=False)+"\n").encode())
            os.fsync(logs.fileno())
            records.append(row)
            vectors.append(vector)
            R["forwards"] = i+1
            save("progress.json", R)
            del inputs, moved, hidden, pooled, unit
    for handle in handles:
        handle.remove()
    comparison = {}
    for mode in MODES:
        i, j, k = [next(n for n, (m, b, c) in enumerate(ORDER) if m == mode and c == label) for label in ("base", "repeat", "control")]
        error = float(np.max(np.abs(vectors[i][1]-vectors[j][1])))
        need(records[i]["media"] == records[j]["media"] and records[i]["inputs"] == records[j]["inputs"] and error <= 1e-6, "REPEATABILITY")
        need(records[i]["media"]["sha256"] != records[k]["media"]["sha256"] and records[i]["inputs"] != records[k]["inputs"], "CONTROL_INPUTS_NOT_DISTINCT")
        comparison[mode] = {"repeat_max_abs": error, "control_l2": float(np.linalg.norm(vectors[i][1]-vectors[k][1])),
                            "control_cosine": float(vectors[i][1].astype(np.float64) @ vectors[k][1].astype(np.float64))}
    matrix = np.stack([v[1] for v in vectors[:4]]).astype(np.float64)
    R.update(comparisons=comparison, cross_modal_cosine_descriptive_only=(matrix@matrix.T).tolist(),
             gpu_peak_allocated_bytes=None, gpu_peak_reserved_bytes=None, gpu_operations=0)
    R["assets_after"] = assets(args.model_dir, api)
    need(R["assets_before"] == R["assets_after"] and R["forwards"] == 12 and time.monotonic()-START <= 540, "FINAL_IDENTITY_OR_DEADLINE")
    R["encoder_numerical_gate_passed"] = True


if __name__ == "__main__":
    code = 2
    try:
        main()
        code = 0
    except BaseException as exc:
        R.update(encoder_numerical_gate_passed=False, error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
        print(json.dumps({"primary_error": failure_fields(R), "forwards": R["forwards"],
                          "encoder_numerical_gate_passed": False}, sort_keys=True, allow_nan=False), flush=True)
    finally:
        signal.signal(signal.SIGALRM, deadline)
        signal.setitimer(signal.ITIMER_REAL, 30)
        use = resource.getrusage(resource.RUSAGE_SELF)
        R.update(cpu_seconds=use.ru_utime+use.ru_stime, maxrss_bytes_linux=use.ru_maxrss*1024, elapsed_seconds=time.monotonic()-START)
        if OUT is not None:
            try:
                save("result.json", R)
                files = sorted(p for p in OUT.iterdir() if p.is_file())
                inventory = {p.name: identity(p) for p in files}
                need(max(v["bytes"] for v in inventory.values()) <= 262144 and sum(v["bytes"] for v in inventory.values()) <= 1048576, "OUTPUT_LIMIT_RAW_PRESERVED")
                save("artifact_manifest.json", inventory)
                bundle = OUT.parent/"encoder_bundle.zip"
                with zipfile.ZipFile(bundle, "x", compression=zipfile.ZIP_STORED) as archive:
                    for p in files + [OUT/"artifact_manifest.json"]:
                        archive.write(p, p.name)
                receipt = {"exit_code": code, "encoder_numerical_gate_passed": R["encoder_numerical_gate_passed"],
                           "bundle": identity(bundle), "forwards": R["forwards"], "elapsed_seconds": time.monotonic()-START,
                           "generation_accepted": False, "semantic_quality_accepted": False, "portfolio_policy_accepted": False}
                need(receipt["elapsed_seconds"] <= 570 and receipt["bundle"]["bytes"] <= 1572864, "PUBLICATION_LIMIT")
                with (OUT.parent/"encoder_receipt.json").open("x") as f:
                    json.dump(receipt, f, sort_keys=True, allow_nan=False)
                    f.write("\n")
            except BaseException as exc:
                code = 2
                failure = failure_fields({"error_type": type(exc).__name__, "error": str(exc),
                                          "traceback": traceback.format_exc()})
                failure["publication_error"] = failure.pop("error_type")
                failure["detail"] = failure.pop("error")
                failure["raw_preserved"] = True
                print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"exit_code": code, "forwards": R["forwards"], "encoder_numerical_gate_passed": code == 0 and R["encoder_numerical_gate_passed"]}))
    raise SystemExit(code)
