"""Opt-in real one-audio call at the original complete-checkpoint READY boundary."""
import hashlib
import os
import time
from audio_mailbox import Mailbox, canonical
from audio_memory import PROFILE as MEMORY_PROFILE, ready_memory
from full_common import identity, require

PROFILE = "hepta.omni.audio-owned-mailbox.v1"


def digest(value):
    return hashlib.sha256(canonical(value).rstrip(b"\n")).hexdigest()


def preflight(args, result):
    require(args.audio_control is not None and args.audio_run_id and
            len(args.audio_run_id) <= 128 and args.audio_run_id.isascii() and
            all(c.isalnum() or c in "-_." for c in args.audio_run_id),
            "explicit_audio_owner_run")
    require(args.audio_memory_profile == MEMORY_PROFILE, "audio_memory_profile_unsupported")
    result["audio_memory_profile"] = {"profile": MEMORY_PROFILE, "explicit_observed_accounting": True,
                                      "future_bound_claimed": False, "limits_changed": False}


def manifest_for(args, result, gate):
    checkpoint = {k: gate[k] for k in
                  ("all_shards_verified", "tensor_keys", "audio_keys", "original_shard_bytes", "shards")}
    sources, inputs = result["identity_before"]["sources"], result["identity_before"]["inputs"]
    ready_closure = identity(args.output / "loaded_closure/ready.json", 8 << 20)
    manifest = {"model_id": "omni-audio-text-2233ee1", "maximum_tokens": 32,
        "weights_digest": digest(checkpoint),
        "tokenizer_digest": digest({k: v for k, v in inputs.items() if
            k.startswith("assets/text/") or k == "model_code/tokenization_dream.py"}),
        "preprocessor_digest": digest({"inputs": {k: v for k, v in inputs.items() if
            k.startswith("assets/audio/")}, "source": sources["audio_input.py"]}),
        "quantization_digest": digest({"installer": inputs["loader/install_candidate.py"],
            "meta": inputs["loader/meta_candidate.py"], "overlay": sources["torch_overlay.py"]}),
        "runtime_digest": digest({"source_freeze": args.freeze_sha256,
            "executable": result["environment_before"]["executable"],
            "ready_closure": ready_closure}),
        "device_digest": digest({key: result["cuda_before"][key] for key in
            ("name", "total", "capability")})}
    manifest["model_digest"] = digest({"revision": "2233ee1ae2aa2b63e00466197afdeea0ca9e0901",
                                      "manifest": manifest})
    return manifest


def serve(args, result, journal, model, tokenizer, torch, modules, installer):
    from audio_owner_binding import freeze_binding
    from audio_text_request import run_audio_text
    from checkpoint_http import SHARDS
    gate = getattr(model, "ndu_stream_loading_report", None)
    require(installer.model is model and installer.ready and type(gate) is dict and
            gate["all_shards_verified"] is True and gate["tensor_keys"] == 1260 and
            gate["audio_keys"] == 921 and gate["original_shard_bytes"] == 16075690238 and
            gate["shards"] == [{"name": n, "bytes": b, "sha256": s} for n, b, s in SHARDS] and
            not model.training and all(not p.requires_grad for p in model.parameters()),
            "actual_complete_checkpoint_ready")
    for tensor in list(model.parameters()) + list(model.buffers()):
        require(tensor.device.type == "cpu" or
                (tensor.device.type == "cuda" and tensor.device.index == 0),
                "model_devices_covered_by_profile")
    memory = ready_memory(torch)
    require(memory["device_total_bytes"] == result["cuda_before"]["total"], "same_ready_device_capacity")
    checkpoint = {k: gate[k] for k in
                  ("all_shards_verified", "tensor_keys", "audio_keys", "original_shard_bytes", "shards")}
    manifest = manifest_for(args, result, checkpoint)
    box = Mailbox(args.audio_control)
    result["audio_control_state"] = {"dispatch_attempted": False, "request": None}
    try:
        ready = {"schema": PROFILE + ".ready", "run_id": args.audio_run_id,
                 "source_publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
                 "pid": os.getpid(), "manifest": manifest, "manifest_digest": digest(manifest),
                 "checkpoint": checkpoint,
                 "memory": memory}
        ready_pin = box.write("READY.json", ready)
        result["audio_control_state"]["ready"] = ready_pin
        deadline = min(args.started_monotonic + 3400, time.monotonic() + 60)
        request = None
        while time.monotonic() < deadline:
            if box.read("CANCEL.json") is not None:
                raise RuntimeError("audio_cancelled_before_dispatch")
            request = box.read("REQUEST.json")
            if request is not None:
                break
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        require(request is not None, "audio_request_wait_timeout")
        value, request_pin = request
        require(set(value) == {"schema", "run_id", "ready_sha256", "binding"} and
                value["schema"] == PROFILE + ".request" and value["run_id"] == args.audio_run_id and
                value["ready_sha256"] == ready_pin["sha256"], "same_audio_owner_request")
        binding = freeze_binding(value["binding"])
        require(binding["model_digest"] == manifest["model_digest"] and
                binding["model_manifest_digest"] == digest(manifest), "actual_loaded_model_binding")
        remaining = binding["deadline_ms"] / 1000 - time.time()
        require(0 < remaining <= 60, "audio_unix_deadline_at_dispatch")
        result["audio_control_state"]["request"] = request_pin
        result["audio_control_state"]["dispatch_attempted"] = True
        result["audio"] = run_audio_text(model, tokenizer, torch, modules["torchaudio"],
            modules["funasr.utils.load_utils"].extract_fbank, installer,
            args.inputs / "assets/audio/owner_sample.wav", args.output,
            min(args.started_monotonic + 3400, time.monotonic() + remaining),
            journal, owner_binding=binding)
        require(box.read("REQUEST.json") == request, "audio_request_bytes_unchanged")
        require(box.read("CANCEL.json") is None, "audio_cancelled_before_return")
        result["audio_memory_after"] = ready_memory(torch)
        require(result["audio_memory_after"]["device_total_bytes"] == memory["device_total_bytes"],
                "same_actual_device_capacity_after_dispatch")
    finally:
        result["audio_mailbox_io"] = {"read_calls": box.read_calls, "read_bytes": box.read_bytes,
                                    "write_calls": box.write_calls, "write_bytes": box.write_bytes}
        box.close()
