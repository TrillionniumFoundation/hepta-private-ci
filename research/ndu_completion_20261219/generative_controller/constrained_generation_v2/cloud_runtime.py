"""Finite Colab experiment. PLAN, INPUTS and module identities are embedded."""
import gc
import hashlib
import importlib.metadata as metadata
import io
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tarfile
import time
import traceback

from adapter import complete, prepare, prompt_text, verify_torch_boundary
from mask_fsa import current_caption_mask, require
from tokenizer_admission import admit_fixed_tokenizer

OUT = Path("ndu_constrained96_v2")
OUT.mkdir(exist_ok=False)
started = time.perf_counter()
records, attempts = [], []
stage = "initialization"
manifest = {"schema": "hepta.ndu.constrained96-run.v2", "passed": False,
            "model_training": False, "target_content_received": False,
            "reused_previously_scored_cohort": True, "plan": PLAN,
            "module_identities": MODULE_IDENTITIES}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(name, value):
    (OUT / name).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def checkpoint(next_stage):
    global stage
    stage = next_stage
    manifest.update(stage=stage, attempts=attempts,
                    verified_outputs=len(records), wall_seconds=time.perf_counter()-started)
    write("RUN_MANIFEST.json", manifest)


def download_verified_bytes(url, weight, client, deadline_seconds):
    """Reuse the existing bounded RAM transport; never persist a second weight file."""
    expected_bytes = weight["bytes"]
    buffer = io.BytesIO()
    digest = hashlib.sha256()
    received = 0
    deadline = time.monotonic()+deadline_seconds
    with client.get(url, stream=True, timeout=(10, 60)) as response:
        response.raise_for_status()
        declared = response.headers.get("Content-Length")
        require(declared is None or int(declared) == expected_bytes, "pinned model size differs")
        for block in response.iter_content(chunk_size=4*1024*1024):
            require(time.monotonic() <= deadline, "bounded model download expired")
            if not block:
                continue
            received += len(block)
            require(received <= expected_bytes, "pinned model byte bound exceeded")
            digest.update(block)
            buffer.write(block)
    require(received == expected_bytes and digest.hexdigest() == weight["sha256"],
            "pinned model identity differs")
    return buffer.getvalue()


write("PLAN.json", PLAN)
write("INPUTS.json", INPUTS)
write("OUTPUTS.json", {"records": [], "complete": False, "target_content_received": False})
write("TOKENIZER_ADMISSION.json", {"passed": False, "status": "not_attempted"})
write("ADAPTER_TENSOR_CHECKS.json", {"passed": False, "status": "not_attempted"})
write("MODEL_MANIFEST.json", {"complete": False})
write("PREDICTIONS_FIXED_BEFORE_SCORING.json", {"outputs_fixed": False})
(OUT / "dependencies.log").write_bytes(b"")
try:
    require(INPUTS["target_content_included"] is False and len(INPUTS["packets"]) == 96,
            "96 target-free packets are required")
    require([row["packet_index"] for row in INPUTS["packets"]] == list(range(96)),
            "frozen packet order differs")
    for row in INPUTS["packets"]:
        require(set(row) == {"packet_index", "damaged_text", "input_bytes", "input_sha256", "experimental_split"},
                "unexpected actor field")
        raw = current_caption_mask(row["damaged_text"])
        require(len(raw) == row["input_bytes"] and sha(raw) == row["input_sha256"],
                "damaged input identity differs")
    checkpoint("dependencies")
    pins = [f"{name}=={version}" for name, version in PLAN["libraries"].items() if name != "torch"]
    with (OUT / "dependencies.log").open("wb") as log:
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
                       + pins, stdout=log, stderr=subprocess.STDOUT, timeout=180, check=True)
    import requests
    import torch
    from huggingface_hub import hf_hub_url, snapshot_download
    from safetensors.torch import load as load_safetensors_bytes
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer, LogitsProcessorList
    manifest["libraries"] = {name: metadata.version(name) for name in PLAN["libraries"]}
    require(all(manifest["libraries"][name] == version for name, version in PLAN["libraries"].items()
                if name != "torch"), "pinned dependency versions differ")
    require(torch.cuda.is_available(), "requested CUDA device is unavailable")
    torch.set_num_threads(2)
    manifest["device"] = {"name": torch.cuda.get_device_name(0),
                          "capability": list(torch.cuda.get_device_capability(0)),
                          "total_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
                          "torch_cuda": torch.version.cuda}
    manifest["inherited_resource_limits"] = {
        name: list(resource.getrlimit(getattr(resource, name)))
        for name in ("RLIMIT_AS", "RLIMIT_DATA", "RLIMIT_FSIZE", "RLIMIT_CPU")
    }
    address_limit = resource.getrlimit(resource.RLIMIT_AS)[0]
    require(address_limit == resource.RLIM_INFINITY or address_limit >= 8589934592,
            "insufficient inherited address-space limit")
    checkpoint("download_tokenizer_metadata")
    metadata_started = time.perf_counter()
    model_path = Path(snapshot_download(
        PLAN["model"]["id"], revision=PLAN["model"]["revision"], token=False,
        cache_dir=str(OUT / "model_cache"),
        allow_patterns=["*.json", "merges.txt", "vocab.json", "LICENSE", "README.md"],
    ))
    model_files = [{"path": str(path.relative_to(model_path)), "bytes": path.stat().st_size,
                    "sha256": sha(path.read_bytes())}
                   for path in sorted(model_path.rglob("*")) if path.is_file()]
    manifest["metadata_download_seconds"] = time.perf_counter()-metadata_started
    checkpoint("actual_tokenizer_admission")
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=False, local_files_only=True)
    admission_started = time.perf_counter()
    admission = admit_fixed_tokenizer(tokenizer, model_path)
    manifest["tokenizer_admission_seconds"] = time.perf_counter()-admission_started
    write("TOKENIZER_ADMISSION.json", admission.receipt)
    # The actual pinned libraries and tensor warpers are exercised before weights.
    tensor_checks = verify_torch_boundary()
    write("ADAPTER_TENSOR_CHECKS.json", tensor_checks)
    checkpoint("download_pinned_public_weights")
    weight_started = time.perf_counter()
    weight = PLAN["model"]["weight"]
    weight_url = hf_hub_url(PLAN["model"]["id"], weight["path"], revision=PLAN["model"]["revision"])
    weight_bytes = download_verified_bytes(weight_url, weight, requests, 180)
    manifest["weight_download_seconds"] = time.perf_counter()-weight_started
    model_files.append(dict(weight, storage="bounded RAM; no weight file created"))
    write("MODEL_MANIFEST.json", {"model": PLAN["model"], "files": model_files, "complete": True})
    checkpoint("load_model")
    loading = time.perf_counter()
    config = AutoConfig.from_pretrained(model_path, trust_remote_code=False, local_files_only=True)
    state_dict = load_safetensors_bytes(weight_bytes)
    del weight_bytes
    model, loading_info = AutoModelForCausalLM.from_pretrained(
        None, config=config, state_dict=state_dict, torch_dtype=torch.float16,
        output_loading_info=True, low_cpu_mem_usage=False, attn_implementation="sdpa",
        trust_remote_code=False, local_files_only=True,
    )
    manifest["model_loading_info"] = loading_info
    require(all(not loading_info.get(key) for key in
                ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")),
            "incomplete model weights")
    del state_dict
    gc.collect()
    model = model.to("cuda").eval()
    torch.cuda.synchronize()
    manifest["load_seconds"] = time.perf_counter()-loading
    manifest["parameter_count"] = sum(p.numel() for p in model.parameters())
    manifest["parameter_dtypes"] = sorted({str(p.dtype) for p in model.parameters()})
    checkpoint("constrained_generation")
    for packet in INPUTS["packets"]:
        index = packet["packet_index"]
        seed = PLAN["generation"]["seed_base"]+index
        preparation_started = time.perf_counter()
        encoded, processor, settings = prepare(tokenizer, admission, packet["damaged_text"], "cuda")
        effective_settings, model_kwargs = model._prepare_generation_config(
            settings, use_model_defaults=False)
        requested_config = settings.to_dict()
        effective_config = effective_settings.to_dict()
        differences = [key for key in set(requested_config) | set(effective_config)
                       if requested_config.get(key) != effective_config.get(key)]
        require(not model_kwargs and set(differences) <= {"bos_token_id", "decoder_start_token_id"},
                "unexpected effective generation-config change")
        preparation_seconds = time.perf_counter()-preparation_started
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.cuda.synchronize()
        attempt = {"packet_index": index, "experimental_split": packet["experimental_split"],
                   "seed": seed, "dispatch_intent_recorded": True,
                   "synchronized_completed": False, "verified_output_retained": False,
                   "physical_cost_if_interrupted": "unknown, never assumed zero",
                   "use_model_defaults": False,
                   "effective_generation_config": effective_config,
                   "legacy_special_token_defaults_applied": differences,
                   "resolved_sequence_max_length": len(processor.prompt_ids)+processor.machine.maximum_new_tokens,
                   "preparation_seconds": preparation_seconds,
                   "maximum_new_tokens": processor.machine.maximum_new_tokens}
        attempts.append(attempt)
        checkpoint("constrained_generation")
        before = torch.cuda.Event(enable_timing=True)
        after = torch.cuda.Event(enable_timing=True)
        call_started = time.perf_counter()
        before.record()
        with torch.inference_mode():
            generated = model.generate(**encoded, generation_config=settings,
                                       use_model_defaults=False,
                                       logits_processor=LogitsProcessorList([processor]))
        after.record()
        torch.cuda.synchronize()
        wall_seconds = time.perf_counter()-call_started
        attempt.update(synchronized_completed=True, generation_wall_seconds=wall_seconds,
                       cuda_event_span_milliseconds=before.elapsed_time(after),
                       raw_generated_ids=generated[0, len(processor.prompt_ids):].tolist())
        checkpoint("completion_verification")
        verified, ids = complete(tokenizer, admission, processor, generated)
        row = {"packet_index": index, "experimental_split": packet["experimental_split"],
               "action": "constrained_generation", "seed": seed,
               "damaged_input_sha256": packet["input_sha256"],
               "prompt": prompt_text(packet["damaged_text"]), "raw_text": verified,
               "raw_text_sha256": sha(verified.encode("ascii")),
               "output_token_ids": ids, "output_token_count": len(ids),
               "input_token_count": len(processor.prompt_ids),
               "maximum_new_tokens": processor.machine.maximum_new_tokens,
               "generation_call_wall_seconds": wall_seconds,
               "cuda_event_span_milliseconds": before.elapsed_time(after),
               "preparation_wall_seconds": preparation_seconds,
               "raw_bytes_verified": True, "postprocessing_applied": False,
               "eos_observed": bool(ids and ids[-1] in admission.eos_ids)}
        records.append(row)
        write("OUTPUTS.json", {"schema": "hepta.ndu.constrained96-payloads.v1", "records": records,
                               "complete": False, "target_content_received": False})
        attempt["verified_output_retained"] = True
        checkpoint("constrained_generation")
        print(json.dumps({"event": "constrained_output_retained", "packet_index": index,
                          "tokens": len(ids)}), flush=True)
    require(len(attempts) == len(records) == 96, "one completed call per packet is required")
    write("OUTPUTS.json", {"schema": "hepta.ndu.constrained96-payloads.v1", "records": records,
                           "complete": True, "target_content_received": False})
    write("PREDICTIONS_FIXED_BEFORE_SCORING.json", {
        "outputs_fixed": True, "outputs_sha256": sha((OUT / "OUTPUTS.json").read_bytes()),
        "model_calls": 96, "model_training": False, "target_content_received": False,
        "reused_previously_scored_cohort": True,
        "plan_sha256": sha((OUT / "PLAN.json").read_bytes()),
        "input_sha256": sha((OUT / "INPUTS.json").read_bytes()),
        "tokenizer_admission_sha256": sha((OUT / "TOKENIZER_ADMISSION.json").read_bytes()),
    })
    manifest["peak_cuda_allocated_bytes"] = torch.cuda.max_memory_allocated()
    manifest["passed"] = True
except Exception as error:
    manifest["failure"] = {"stage": stage, "type": type(error).__name__,
                           "message_urls_redacted": re.sub(r"https?://\S+", "<url>", str(error))[:500],
                           "frames": [{"file": Path(f.filename).name, "line": f.lineno,
                                       "function": f.name} for f in traceback.extract_tb(error.__traceback__)]}
finally:
    manifest["max_rss_native_units"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    checkpoint(stage)
    names = ("PLAN.json", "INPUTS.json", "OUTPUTS.json", "TOKENIZER_ADMISSION.json",
             "ADAPTER_TENSOR_CHECKS.json", "MODEL_MANIFEST.json", "RUN_MANIFEST.json",
             "PREDICTIONS_FIXED_BEFORE_SCORING.json", "dependencies.log")
    write("ORIGINAL_ARTIFACT_MANIFEST.json", {"files": [
        {"name": name, "bytes": (OUT / name).stat().st_size,
         "sha256": sha((OUT / name).read_bytes())} for name in names]})
    with tarfile.open(OUT / "ORIGINAL_ARTIFACTS.tar.gz", "w:gz") as archive:
        for name in names+("ORIGINAL_ARTIFACT_MANIFEST.json",):
            archive.add(OUT / name, arcname=name, recursive=False)
    print(json.dumps({"passed": manifest["passed"], "stage": stage,
                      "attempted_calls": len(attempts), "verified_outputs": len(records),
                      "wall_seconds": time.perf_counter()-started}), flush=True)
if not manifest["passed"]:
    raise SystemExit(1)
