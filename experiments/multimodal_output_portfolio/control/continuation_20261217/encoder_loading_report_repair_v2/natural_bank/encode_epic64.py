"""Unexecuted candidate: exactly 16 x 4 frozen CPU forwards from damaged natural bytes."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback
import types

START, OUT = time.monotonic(), None
REPORT = {"schema": "epic16-natural-encoder64-v1", "complete": False, "forward_attempts": 0,
          "completed_forwards": 0, "completed_packets": 0, "accepted": False,
          "model_parameters_changed": False, "training_executed": False,
          "natural_semantic_quality_established": False, "portfolio_improvement_established": False}
SOURCE_NAMES = {"epic_bank_support.py", "epic_media_windows.py", "prepare_epic16.py",
                "encode_epic64.py", "neural_media_codecs.py"}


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


def bootstrap(expected):
    base = Path(__file__).resolve().parent
    manifest = base/"SOURCE_MANIFEST.json"
    if manifest.is_symlink() or manifest.stat().st_size > 65536:
        raise ValueError("bounded source manifest")
    raw = manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("externally frozen source closure")
    spec = json.loads(raw)
    if set(spec["sources"]) != SOURCE_NAMES:
        raise ValueError("exact source names")
    data = {}
    for name, item in spec["sources"].items():
        path = base/name
        if path.is_symlink() or path.stat().st_size > 65536:
            raise ValueError("bounded source")
        body = path.read_bytes()
        if len(body) != item["bytes"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
            raise ValueError("source identity")
        data[name] = body
    modules = {}
    for name in ("epic_bank_support", "neural_media_codecs", "epic_media_windows"):
        module = types.ModuleType(name)
        module.__file__ = str(base/(name+".py"))
        sys.modules[name] = module
        exec(compile(data[name+".py"], module.__file__, "exec"), module.__dict__)
        modules[name] = module
    return base, raw, data, modules


def stop(_signum, _frame):
    raise TimeoutError("ROOT remaining-duration alarm")


def assets(io, root, api):
    expected_names = {item["rfilename"] for item in api["siblings"]}
    io.need(len(expected_names) == 15 and
            {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()} == expected_names,
            "exact fifteen complete model assets")
    records = {}
    for item in api["siblings"]:
        name = item["rfilename"]
        path = io.child(root, name)
        value = io.hash_file(path, item["size"], OUT.check)
        io.need(value["bytes"] == item["size"], "complete asset size")
        if "lfs" in item:
            io.need(value["sha256"] == item["lfs"]["sha256"], "complete model LFS SHA")
        else:
            raw = io.read(path, 65536)
            io.need(io.git(raw) == item["blobId"], "model small-file Git identity")
        records[name] = value
    return records


def processor_arguments(mode, raw, codec, np, Image, VideoMetadata):
    valid, values, _ = codec.decode(mode, raw)
    codec.need(valid, "actual damaged input codec")
    if mode == 0:
        return {"text": [raw.decode("utf8", "strict")]}
    if mode == 1:
        return {"images": [Image.frombytes("RGB", (32, 32), bytes(values))],
                "images_kwargs": {"max_soft_tokens": 70}}
    if mode == 2:
        array = np.asarray(values, dtype=np.int16).astype(np.float32)/32768
        return {"audio": [array], "sampling_rate": 16000}
    array = np.asarray(values, dtype=np.uint8).reshape(4, 32, 32, 3)
    meta = VideoMetadata(total_num_frames=4, fps=4.0, width=32, height=32,
                         duration=1.0, video_backend="canonical-dib-codec-v1", frames_indices=[0, 1, 2, 3])
    return {"videos": [array], "videos_kwargs": {"video_metadata": [meta], "do_sample_frames": False,
            "max_soft_tokens": 70, "add_timestamps": False}, "return_metadata": True}


def one_forward(io, mode, raw, codec, np, Image, VideoMetadata, processor, model, torch, counts):
    # No packet ID, split, clean target, reward, or unobserved innovation is an argument.
    args_in = processor_arguments(mode, raw, codec, np, Image, VideoMetadata)
    inputs = processor(**args_in, return_tensors="pt", padding=True, truncation=False)
    meta = inputs.pop("video_metadata", None)
    special = (set(), {"pixel_values", "image_position_ids"}, {"input_features", "input_features_mask"},
               {"pixel_values_videos", "video_position_ids", "num_frames_per_video"})[mode]
    io.need(special <= inputs.keys() and
            len({"pixel_values", "pixel_values_videos", "input_features"} & inputs.keys()) == int(mode != 0),
            "actual processor modality branch")
    io.need(inputs["input_ids"].shape[0] == 1 and inputs["input_ids"].shape[1] <= 1024,
            "one bounded token sequence")
    io.need(sum(v.numel()*v.element_size() for v in inputs.values()) <= 16*1024*1024 and
            all(bool(torch.isfinite(v).all()) for v in inputs.values()), "finite bounded processor tensors")
    if mode == 3:
        io.need(meta is not None and inputs["num_frames_per_video"].tolist() == [4], "four video frames")
    row = {"modality": io.MODES[mode], "input_sha256": io.sha(raw),
           "input_ids": inputs["input_ids"].tolist(), "attention_mask": inputs["attention_mask"].tolist(),
           "processor_tensors": {k: {"shape": list(v.shape), "dtype": str(v.dtype),
               "sha256": io.sha(v.cpu().contiguous().numpy().tobytes())} for k, v in inputs.items()},
           "video_metadata_returned": meta is not None}
    REPORT["pending_forward"]["processor_record"] = row
    moved = {k: v.to("cpu") for k, v in inputs.items()}
    before = dict(counts)
    OUT.check()
    REPORT["forward_attempts"] += 1
    with torch.inference_mode():
        hidden = model(**moved).last_hidden_state
        io.need(tuple(hidden.shape) == (1, inputs["input_ids"].shape[1], 768) and
                bool(torch.isfinite(hidden).all()), "complete finite hidden shape")
        mask = moved["attention_mask"].unsqueeze(-1).float()
        io.need(bool((mask.sum(1) > 0).all()), "nonempty pooling mask")
        pooled = (hidden.float()*mask).sum(1)/mask.sum(1)
        io.need(bool(torch.isfinite(pooled).all()) and float(torch.linalg.vector_norm(pooled)) > 0,
                "nonzero finite pooled vector")
        unit = torch.nn.functional.normalize(pooled, p=2, dim=-1)
    vector = np.stack([pooled[0].cpu().numpy(), unit[0].cpu().numpy()]).astype("<f4")
    io.need(bool(np.isfinite(vector).all()) and
            abs(float(np.linalg.norm(vector[1].astype(np.float64)))-1) <= 1e-5, "finite unit words")
    delta = {k: counts[k]-before[k] for k in counts}
    io.need(delta == {"vision": int(mode in (1, 3)), "audio": int(mode == 2), "language": 1},
            "actual tower calls")
    row.update(tower_calls=delta, hidden_shape=list(hidden.shape),
               raw_f32_sha256=io.sha(vector[0].tobytes()), unit_f32_sha256=io.sha(vector[1].tobytes()),
               unit_norm_f64_point=float(np.linalg.norm(vector[1].astype(np.float64))),
               hidden_and_processor_tensor_words_saved=False)
    return vector.tobytes(), row


def run(args):
    global OUT
    base, closure, sources, modules = bootstrap(args.source_manifest_sha256)
    io, codec = modules["epic_bank_support"], modules["neural_media_codecs"]
    need = io.need
    remaining = args.remaining_seconds-(time.monotonic()-START)
    OUT = io.Output(args.output_dir, remaining, 8*1024*1024)
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, OUT.deadline-time.monotonic()))
    media_root, model_root = io.root_path(args.media_root), io.root_path(args.model_dir)
    media_raw = io.read(media_root/"MEDIA_MANIFEST.json", 262144)
    result_raw = io.read(media_root/"result.json", 262144)
    need(io.sha(media_raw) == args.media_manifest_sha256 and io.sha(result_raw) == args.media_result_sha256,
         "ROOT fixed successful natural media result")
    media, result = io.parse(media_raw), io.parse(result_raw)
    need(media["schema"] == "epic16-canonical-damaged-media-v1" and media["complete"] is True and
         result["complete"] is True and result["exit_code"] == 0 and result["source_unchanged"] is True and
         result["originals_unchanged"] is True and result["decoded_contexts"] == 16 and
         result["encoder_forwards"] == 0 and media["candidate_manifest_git"] == io.MANIFEST_GIT and
         media["preparation_source_manifest_sha256"] == io.sha(closure) and
         result["media_manifest"]["sha256"] == io.sha(media_raw), "complete source-bound media preparation")
    lock_raw = io.read(Path(args.runtime_lock), 65536)
    api_raw = io.read(Path(args.model_api), 65536)
    lock = io.environment(lock_raw)
    need(io.sha(api_raw) == io.API_SHA, "frozen model metadata")
    api = io.parse(api_raw)
    need(api["sha"] == io.MODEL_REV and len(media["packets"]) == 16, "fixed model/cohort")
    OUT.put("evidence/media_manifest.original.json", media_raw, 262144)
    OUT.put("evidence/media_result.original.json", result_raw, 262144)
    OUT.put("evidence/runtime_lock.original.json", lock_raw, 65536)
    OUT.put("evidence/model_api.original.json", api_raw, 65536)
    OUT.put("evidence/source_manifest.original.json", closure, 65536)
    copies, packets = {}, []
    for i, packet in enumerate(media["packets"]):
        need(packet["video_id"] == io.IDS[i] and packet["participant_id"] == io.IDS[i].split("_")[0]
             and packet["split"] == ("eval" if i < 8 else "train") and packet["mask"] == [1, 1, 1, 1]
             and len(packet["inputs"]) == len(packet["targets"]) == 4, "exact natural packet order")
        for item in packet["inputs"]+packet["targets"]+[packet["provenance"]]:
            raw = io.checked(media_root, item, 65536)
            need(item["name"] not in copies, "one path one original")
            copies[item["name"]] = (dict(item), raw)
            OUT.put(item["name"], raw, 65536)
        packets.append({k: packet[k] for k in ("video_id", "participant_id", "split", "mask",
                                               "inputs", "targets", "provenance", "original")})
    REPORT["assets_before"] = assets(io, model_root, api)
    REPORT.update(runtime_lock_sha256=io.sha(lock_raw), model_revision=io.MODEL_REV,
                  source_manifest_sha256=io.sha(closure), media_manifest_sha256=io.sha(media_raw),
                  media_result_sha256=io.sha(result_raw), pending_forward=None)
    need(lock["transformers_commit"] == "c4c4605f961877852b89b97478536bb3a26b6fd1" and
         lock["packages"]["transformers"] == "5.19.0", "frozen actual Transformers ABI")
    tfroot = Path(importlib.metadata.distribution("transformers").locate_file("transformers"))
    tfraw = {}
    for name, identity in lock["transformers_sources"].items():
        body = io.read(io.child(tfroot, name), 262144)
        need(len(body) == identity["bytes"] and io.sha(body) == identity["sha256"] and
             io.git(body) == identity["git"], "actual Transformer source identity")
        tfraw[name] = body
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      TOKENIZERS_PARALLELISM="false")
    sys.dont_write_bytecode = True
    import numpy as np
    import torch
    from PIL import Image
    from transformers import AutoModel, AutoProcessor
    from transformers.video_utils import VideoMetadata
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(0)
    np.random.seed(0)
    torch.use_deterministic_algorithms(True)
    need(torch.__version__ == "2.14.1+cpu" and torch.version.cuda is None and
         lock["packages"]["torchvision"] == "0.29.2+cpu", "actual fixed CPU backend")
    mem = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    free = int(mem["MemAvailable"].split()[0])*1024
    REPORT["host_available_memory_before"] = free
    need(free >= 8*1024**3, "host memory observation; not reservation")
    load_start = time.monotonic()
    processor = AutoProcessor.from_pretrained(str(model_root), local_files_only=True, trust_remote_code=False)
    need(processor.feature_extractor.sampling_rate == 16000 and
         processor.feature_extractor.dither == 0, "fixed audio processor")
    model, loading = AutoModel.from_pretrained(str(model_root), local_files_only=True,
        trust_remote_code=False, dtype=torch.float32, attn_implementation="eager", output_loading_info=True)
    REPORT["loading_info"] = loading_info_json(loading)
    need(not any(loading.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")),
         "all actual model weights loaded")
    need(model.vision_tower is not None and model.audio_tower is not None and
         all(p.dtype == torch.float32 for p in model.parameters()), "all CPU F32 modality towers")
    model = model.to("cpu").eval()
    need(all(p.device.type == "cpu" for p in model.parameters()), "no device substitution")
    token_ids = {m: getattr(processor, m+"_token_id") for m in ("image", "audio", "video")}
    need(all(token == getattr(model.config, m+"_token_id") for m, token in token_ids.items()), "modality tokens")
    REPORT.update(model_loading_seconds=time.monotonic()-load_start,
        parameters=sum(p.numel() for p in model.parameters()), modality_token_ids=token_ids,
        processor_classes={"processor": type(processor).__name__, "tokenizer": type(processor.tokenizer).__name__,
            "audio": type(processor.feature_extractor).__name__, "image": type(processor.image_processor).__name__,
            "video": type(processor.video_processor).__name__},
        transformer_sources=lock["transformers_sources"], forward_records=[])
    counts, handles = {"vision": 0, "audio": 0, "language": 0}, []
    REPORT["actual_tower_calls"] = counts
    for name, module in (("vision", model.vision_tower), ("audio", model.audio_tower), ("language", model.language_model)):
        def hook(_module, _args, name=name):
            counts[name] += 1
        handles.append(module.register_forward_pre_hook(hook))
    for i, packet in enumerate(packets):
        unit_words, rows = [], []
        for mode in range(4):
            OUT.check()
            begin = time.monotonic()
            item = packet["inputs"][mode]
            raw = copies[item["name"]][1]
            REPORT["pending_forward"] = {"index": 4*i+mode, "packet_index": i,
                                         "modality": io.MODES[mode], "input": item}
            words, record = one_forward(io, mode, raw, codec, np, Image, VideoMetadata,
                                       processor, model, torch, counts)
            REPORT["pending_forward"]["returned_f32le_hex"] = words.hex()
            vector = OUT.put("forwards/%02d_%s.f32le" % (i, io.MODES[mode]), words, 6144)
            record.update(index=4*i+mode, packet_index=i, input=item, vectors=vector,
                          vector_layout="768 raw F32LE, then 768 unit F32LE",
                          model_revision=io.MODEL_REV, runtime_lock_sha256=io.sha(lock_raw),
                          elapsed_seconds=time.monotonic()-begin)
            saved = OUT.json("forwards/%02d_%s.json" % (i, io.MODES[mode]), record, 32768)
            rows.append({"modality": io.MODES[mode], "input_sha256": item["sha256"],
                         "unit_f32_sha256": io.sha(words[3072:]), "forward_record_sha256": saved["sha256"],
                         "forward_record": saved, "raw_and_unit_vectors": vector})
            unit_words.append(words[3072:])
            REPORT["forward_records"].append(saved)
            REPORT["completed_forwards"] += 1
            REPORT["pending_forward"] = None
        packet["encoder_rows"] = rows
        packet["embedding"] = OUT.put("packets/%02d/unit4x768.f32le" % i, b"".join(unit_words), 12288)
        REPORT["completed_packets"] = i+1
    for handle in handles:
        handle.remove()
    need(REPORT["forward_attempts"] == REPORT["completed_forwards"] == 64 and
         counts == {"vision": 32, "audio": 16, "language": 64}, "exact sixty-four actual forwards")
    REPORT["assets_after"] = assets(io, model_root, api)
    need(REPORT["assets_before"] == REPORT["assets_after"], "all model source bytes unchanged")
    need(all(io.checked(media_root, item, 65536) == raw for item, raw in copies.values()),
         "all original derived media bytes unchanged")
    need(io.read(media_root/"MEDIA_MANIFEST.json", 262144) == media_raw and
         io.read(media_root/"result.json", 262144) == result_raw and
         io.read(Path(args.runtime_lock), 65536) == lock_raw and
         io.read(Path(args.model_api), 65536) == api_raw, "all metadata unchanged")
    need(all(io.read(base/name, 65536) == body for name, body in sources.items()) and
         all(io.read(io.child(tfroot, name), 262144) == body for name, body in tfraw.items()),
         "candidate and actual Transformer sources unchanged")
    OUT.check()
    bank = {"schema": "epic16-neural-media-bank-v1", "candidate_manifest_git": io.MANIFEST_GIT,
            "model_parameters_changed": False, "packets": packets,
            "media_manifest_sha256": io.sha(media_raw), "runtime_lock_sha256": io.sha(lock_raw),
            "model_revision": io.MODEL_REV, "source_manifest_sha256": io.sha(closure),
            "actual_forward_count": 64, "first12_synthetic_rows_used": 0,
            "natural_population_or_semantic_quality_established": False}
    REPORT["bank_manifest"] = OUT.json("BANK_MANIFEST.json", bank, 262144)
    REPORT.update(complete=True, source_unchanged=True, inputs_unchanged=True,
                  bank_format_ready=True, actual_resource_admission_owned_by_root=True)


if __name__ == "__main__":
    code = 1
    try:
        ap = argparse.ArgumentParser()
        for key in ("media-root", "media-manifest-sha256", "media-result-sha256", "model-dir", "model-api",
                    "runtime-lock", "output-dir", "source-manifest-sha256"):
            ap.add_argument("--"+key, required=True)
        ap.add_argument("--remaining-seconds", type=float, required=True)
        run(ap.parse_args())
        code = 0
    except BaseException as exc:
        REPORT.update(complete=False, error_type=type(exc).__name__, error=str(exc)[:2048],
                      traceback=traceback.format_exc()[-16384:])
        print(json.dumps({"primary_error": failure_fields(REPORT),
                          "completed_forwards": REPORT["completed_forwards"], "complete": False},
                         sort_keys=True, allow_nan=False), flush=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        REPORT.update(exit_code=code, whole_process_wall_seconds=time.monotonic()-START)
        if OUT is not None:
            try:
                OUT.finish(REPORT)
            except BaseException as exc:
                code = 2
                failure = failure_fields({"error_type": type(exc).__name__, "error": str(exc),
                                          "traceback": traceback.format_exc()})
                failure["publication_error"] = failure.pop("error_type")
                failure["detail"] = failure.pop("error")
                failure["raw_prefix_preserved"] = True
                print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        print(json.dumps({"exit_code": code, "completed_forwards": REPORT["completed_forwards"],
                          "complete": code == 0 and REPORT["complete"], "accepted": False}))
    raise SystemExit(code)
