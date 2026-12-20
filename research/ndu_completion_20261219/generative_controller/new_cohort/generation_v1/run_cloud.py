"""Frozen independent text cohort; PLAN, INPUTS and SOURCE_SHA256 supplied by bundler."""
import hashlib
import gc
import io
import resource
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
import traceback
import tarfile

OUT = Path("ndu_text_cohort")
OUT.mkdir(exist_ok=False)
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["USE_TF"] = "0"
started = time.perf_counter()
stage = "admission"
records = []
attempts = []
manifest = {"schema": "hepta.ndu.generative-text-runtime.v1", "source_sha256": SOURCE_SHA256,
            "plan": PLAN, "input_count": len(INPUTS["packets"]), "python": platform.python_version(),
            "target_bytes_received": 0, "model_training_calls": 0, "passed": False}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(name, value):
    temporary = OUT/(name+".partial")
    with temporary.open("w") as handle:
        handle.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, OUT/name)


def checkpoint(next_stage):
    global stage
    stage = next_stage
    manifest.update(stage=stage, wall_seconds=time.perf_counter()-started,
                    generation_attempts=attempts, dispatch_intents=len(attempts),
                    synchronized_completed_calls=sum(a["synchronized_completed"] for a in attempts),
                    output_retained_calls=sum(a["output_retained"] for a in attempts),
                    uncertain_physical_call_count=sum(not a["synchronized_completed"] for a in attempts))
    write("RUN_MANIFEST.json", manifest)


def clean(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        text = text[1:-1]
    return text


def observable_and_project(text, damaged):
    candidate = clean(text)
    fitted = (candidate+"_"*len(damaged))[:len(damaged)]
    known = [j for j,c in enumerate(damaged) if j % 2 == 0 or c.isspace()]
    violations = sum(fitted[j] != damaged[j] for j in known)
    projected = "".join(damaged[j] if j in known else (c if ord(c) < 128 else "_")
                        for j,c in enumerate(fitted))
    return {"cleaned": candidate, "known_projected": projected,
            "observable": {"input_length": len(damaged), "candidate_length": len(candidate),
                           "known_count": len(known), "known_violations": violations,
                           "ascii_valid": candidate.isascii()}}


def download_verified_bytes(url, weight, client, deadline_seconds):
    """Bound a public response in RAM and verify its complete pinned identity."""
    expected_bytes = weight["bytes"]
    buffer = io.BytesIO()
    digest = hashlib.sha256()
    received = 0
    deadline = time.monotonic()+deadline_seconds
    with client.get(url, stream=True, timeout=(10, 60)) as response:
        response.raise_for_status()
        declared = response.headers.get("Content-Length")
        if declared is not None:
            assert int(declared) == expected_bytes, "Pinned model size differs"
        for block in response.iter_content(chunk_size=4*1024*1024):
            assert time.monotonic() <= deadline, "Bounded model download expired"
            if not block:
                continue
            received += len(block)
            assert received <= expected_bytes, "Pinned model byte bound exceeded"
            digest.update(block)
            buffer.write(block)
    assert received == expected_bytes and digest.hexdigest() == weight["sha256"], "Pinned model identity differs"
    return buffer.getvalue()


write("OUTPUTS.json", {"schema":"hepta.ndu.generative-text-payloads.v1", "records":[], "complete":False})
write("MODEL_MANIFEST.json", {"model":PLAN["model"], "files":[], "complete":False})
write("PREDICTIONS_FIXED_BEFORE_SCORING.json", {"outputs_fixed":False, "model_calls":0})
write("INPUTS.json", INPUTS)
write("PLAN.json", PLAN)
(OUT/"dependencies.log").write_text("")
checkpoint("admission")

try:
    assert len(INPUTS["packets"]) == 96 and INPUTS["target_content_included"] is False
    assert set(INPUTS) == {"schema", "source_license", "target_content_included", "packets"}
    assert [p["packet_index"] for p in INPUTS["packets"]] == list(range(96))
    for split, offset in (("train", 0), ("calibration", 32), ("sealed_test", 64)):
        assert all(p["experimental_split"] == split for p in INPUTS["packets"][offset:offset+32])
    for packet in INPUTS["packets"]:
        assert set(packet) == {"packet_index", "damaged_text", "input_bytes", "input_sha256", "experimental_split"}
        raw = packet["damaged_text"].encode("ascii")
        assert 4 <= len(raw) <= 63
        assert len(raw) == packet["input_bytes"] and sha(raw) == packet["input_sha256"]
    write("INPUTS.json", INPUTS)
    write("PLAN.json", PLAN)
    checkpoint("dependencies")
    pins = [f"{key}=={value}" for key,value in PLAN["libraries"].items() if key != "torch"]
    with (OUT/"dependencies.log").open("wb") as log:
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                        "--no-input"]+pins, stdout=log, stderr=subprocess.STDOUT, timeout=180, check=True)
    import torch
    import transformers
    import huggingface_hub
    import safetensors
    from huggingface_hub import snapshot_download, hf_hub_url
    from safetensors.torch import load as load_safetensors_bytes
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer, GenerationConfig
    import requests
    manifest["libraries"] = {key: metadata.version(key) for key in PLAN["libraries"]}
    actual_versions = {"transformers":transformers.__version__, "huggingface-hub":huggingface_hub.__version__, "safetensors":safetensors.__version__}
    assert all(actual_versions[key] == PLAN["libraries"][key] for key in actual_versions)
    manifest["imported_versions"] = actual_versions
    manifest["decoder_dependency_versions"] = {key:metadata.version(key) for key in ("tokenizers", "jinja2", "numpy")}
    assert torch.cuda.is_available()
    torch.set_num_threads(2)
    manifest["device"] = {"name": torch.cuda.get_device_name(0),
                          "capability": list(torch.cuda.get_device_capability(0)),
                          "total_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
                          "torch_cuda": torch.version.cuda}
    # Record inherited controls without changing them. RAM and output files are
    # distinct resources; the public bytes API does not create a model weight file.
    manifest["inherited_resource_limits"] = {
        name: list(resource.getrlimit(getattr(resource, name)))
        for name in ("RLIMIT_AS", "RLIMIT_DATA", "RLIMIT_FSIZE", "RLIMIT_CPU")
    }
    address_limit = resource.getrlimit(resource.RLIMIT_AS)[0]
    assert address_limit == resource.RLIM_INFINITY or address_limit >= PLAN["transport"]["minimum_address_space_bytes"]
    checkpoint("download_pinned_public_model")
    downloaded = time.perf_counter()
    model_path = Path(snapshot_download(PLAN["model"]["id"], revision=PLAN["model"]["revision"],
                     token=False, cache_dir=str(OUT/"model_cache"),
                     allow_patterns=["*.json", "merges.txt", "vocab.json", "LICENSE", "README.md"]))
    model_files = []
    for path in sorted(model_path.rglob("*")):
        if path.is_file():
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(4*1024*1024), b""): digest.update(block)
            model_files.append({"path": str(path.relative_to(model_path)), "bytes": path.stat().st_size,
                                "sha256": digest.hexdigest()})
    weight = PLAN["transport"]["weight"]
    weight_url = hf_hub_url(PLAN["model"]["id"], weight["path"], revision=PLAN["model"]["revision"])
    weight_bytes = download_verified_bytes(weight_url, weight, requests,
                                          PLAN["transport"]["download_deadline_seconds"])
    received = len(weight_bytes)
    model_files.append(dict(weight, storage="bounded RAM; no weight file created"))
    manifest["download_seconds"] = time.perf_counter()-downloaded
    manifest["downloaded_weight_bytes"] = received
    write("MODEL_MANIFEST.json", {"model": PLAN["model"], "files": model_files, "complete":True,
                                  "weight_storage":"bounded RAM"})
    checkpoint("load_model")
    loading = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=False, local_files_only=True)
    config = AutoConfig.from_pretrained(model_path, trust_remote_code=False, local_files_only=True)
    state_dict = load_safetensors_bytes(weight_bytes)
    del weight_bytes
    model, loading_info = AutoModelForCausalLM.from_pretrained(None, config=config,
             state_dict=state_dict, torch_dtype=torch.float16, output_loading_info=True,
             low_cpu_mem_usage=False, attn_implementation="sdpa", trust_remote_code=False,
             local_files_only=True)
    manifest["model_loading_info"] = loading_info
    assert all(not loading_info.get(key) for key in
               ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")), "Incomplete model weights"
    del state_dict
    gc.collect()
    model.generation_config = GenerationConfig.from_pretrained(model_path, local_files_only=True)
    model = model.to("cuda").eval()
    torch.cuda.synchronize()
    manifest["load_seconds"] = time.perf_counter()-loading
    manifest["actual_parameter_count"] = sum(p.numel() for p in model.parameters())
    manifest["actual_parameter_dtypes"] = sorted({str(p.dtype) for p in model.parameters()})
    generation = PLAN["generation"]
    settings = {key:generation[key] for key in ("do_sample", "temperature", "top_p", "top_k", "max_new_tokens")}
    settings["pad_token_id"] = tokenizer.eos_token_id
    manifest["effective_generation_config"] = dict(model.generation_config.to_dict(), **settings)
    eos = model.generation_config.eos_token_id
    eos_ids = set(eos if isinstance(eos, list) else [eos])
    assert eos_ids and all(isinstance(token, int) for token in eos_ids)
    checkpoint("generate")
    for packet in INPUTS["packets"]:
        damaged, index = packet["damaged_text"], packet["packet_index"]
        previous = None
        for action, seed_base in (("initial",generation["initial_seed_base"]), ("refine",generation["refinement_seed_base"])):
            prompt = ("Restore a short English kitchen-action caption. Each underscore is exactly one missing character. "
                      "Preserve every visible character, every space, and the exact character count. "
                      "Return only the completed caption, with no explanation or quotation marks.\nDamaged caption: "+damaged)
            if previous is not None:
                prompt += "\nPrevious attempt: "+previous+"\nRepair that attempt using the visible characters and ordinary kitchen language."
            torch.manual_seed(seed_base+index)
            torch.cuda.manual_seed_all(seed_base+index)
            torch.cuda.synchronize()
            call_started = time.perf_counter()
            text = tokenizer.apply_chat_template([{"role":"user","content":prompt}], tokenize=False,
                       add_generation_prompt=True, enable_thinking=False)
            tokens = tokenizer(text, return_tensors="pt").to("cuda")
            assert tokens["input_ids"].shape[1] <= 1024
            before = torch.cuda.Event(enable_timing=True)
            after = torch.cuda.Event(enable_timing=True)
            attempt = {"packet_index":index, "experimental_split":packet["experimental_split"], "action":action, "seed":seed_base+index,
                       "dispatch_intent_recorded":True, "synchronized_completed":False,
                       "output_retained":False, "physical_cost_if_interrupted":"unknown, never assumed zero"}
            attempts.append(attempt)
            checkpoint("generate")
            before.record()
            with torch.inference_mode():
                generated = model.generate(**tokens, **settings)
            after.record(); torch.cuda.synchronize()
            attempt["synchronized_completed"] = True
            attempt["wall_to_synchronization_seconds"] = time.perf_counter()-call_started
            attempt["cuda_event_span_milliseconds"] = before.elapsed_time(after)
            checkpoint("generate")
            ids = generated[0,tokens["input_ids"].shape[1]:].tolist()
            raw = tokenizer.decode(ids, skip_special_tokens=True)
            row = {"packet_index": index, "experimental_split":packet["experimental_split"], "action": action, "seed": seed_base+index, "prompt": prompt,
                   "raw_text": raw, "raw_text_sha256": sha(raw.encode("utf-8")), "output_token_ids": ids,
                   "input_token_count": tokens["input_ids"].shape[1], "output_token_count": len(ids),
                   "generation_call_wall_seconds": time.perf_counter()-call_started,
                   "cuda_event_span_milliseconds": before.elapsed_time(after),
                   "eos_observed": bool(ids and ids[-1] in eos_ids),
                   "effective_eos_token_ids":sorted(eos_ids),
                   **observable_and_project(raw, damaged)}
            next_records = records+[row]
            previous = row["cleaned"]
            write("OUTPUTS.json", {"schema":"hepta.ndu.generative-text-payloads.v1", "records":next_records,
                  "complete":len(next_records)==192, "target_content_received":False})
            records = next_records
            attempt["output_retained"] = True
            checkpoint("generate")
            print(json.dumps({"event":"generation_recorded", "packet_index":index, "action":action,
                              "output_token_count":len(ids), "wall_seconds":row["generation_call_wall_seconds"]}), flush=True)
    assert len(records) == 192
    manifest["peak_cuda_allocated_bytes"] = torch.cuda.max_memory_allocated()
    write("PREDICTIONS_FIXED_BEFORE_SCORING.json", {"outputs_fixed":True, "outputs_sha256":sha((OUT/"OUTPUTS.json").read_bytes()),
          "model_calls":192, "target_content_received":False, "source_sha256":SOURCE_SHA256})
    manifest["passed"] = True
except Exception as error:
    manifest["passed"] = False
    manifest["failure"] = {"stage":stage, "type":type(error).__name__,
        "bounded_message_urls_redacted":re.sub(r"https?://\S+", "<url>", str(error))[:500],
        "frames":[{"file":Path(f.filename).name,"line":f.lineno,"function":f.name}
                  for f in traceback.extract_tb(error.__traceback__)]}
finally:
    manifest["wall_seconds"] = time.perf_counter()-started
    manifest["max_rss_native_units"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    checkpoint(stage)
    print(json.dumps({"passed":manifest["passed"], "stage":stage, "output_retained_calls":len(records),
                      "wall_seconds":manifest["wall_seconds"]}), flush=True)
# Preserve the exact seven original task files in a small transfer archive.
original_names = ("INPUTS.json", "PLAN.json", "dependencies.log", "MODEL_MANIFEST.json",
                  "OUTPUTS.json", "RUN_MANIFEST.json", "PREDICTIONS_FIXED_BEFORE_SCORING.json")
write("ORIGINAL_ARTIFACT_MANIFEST.json", {"files": [
    {"name": name, "bytes": (OUT/name).stat().st_size, "sha256": sha((OUT/name).read_bytes())}
    for name in original_names]})
with tarfile.open(OUT/"ORIGINAL_ARTIFACTS.tar.gz", "w:gz") as archive:
    for name in original_names + ("ORIGINAL_ARTIFACT_MANIFEST.json",):
        archive.add(OUT/name, arcname=name, recursive=False)
if not manifest["passed"]:
    raise SystemExit(1)
