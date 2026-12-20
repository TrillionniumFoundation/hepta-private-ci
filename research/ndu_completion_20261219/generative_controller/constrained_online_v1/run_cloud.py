"""Independent three-policy constrained online actor; fitted gate binds at bundle time."""
import gc
import hashlib
import importlib.metadata as metadata
import io
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import time
import traceback

OUT = Path("ndu_constrained_online")
OUT.mkdir(exist_ok=False)
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["USE_TF"] = "0"
started, stage, records, attempts, store = time.perf_counter(), "admission", [], [], None
active_prepared, active_attempt, active_policy = None, None, None
decisions, policy_runs = [], []
call_started, persistence_started = None, None
manifest = {"schema": "hepta.ndu.constrained-online-runtime.v1", "source_sha256": SOURCE_SHA256,
            "plan": PLAN, "input_count": len(INPUTS["packets"]), "python": platform.python_version(),
            "platform": {"system": platform.system(), "release": platform.release(), "machine": platform.machine()},
            "libc": list(platform.libc_ver()),
            "target_bytes_received": 0, "model_training_calls": 0, "passed": False}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(name, value):
    temporary = OUT/(name+".partial")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, separators=(",", ":"), allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, OUT/name)


def checkpoint(next_stage):
    global stage
    stage = next_stage
    manifest.update(stage=stage, wall_seconds=time.perf_counter()-started,
                    generation_attempts=attempts, active_policy=active_policy, dispatch_intents=len(attempts),
                    synchronized_completed_calls=sum(a["synchronized_completed"] for a in attempts),
                    output_retained_calls=sum(a["output_retained"] for a in attempts),
                    uncertain_physical_call_count=sum(not a["synchronized_completed"]
                        and not a.get("known_not_dispatched", False) for a in attempts))
    write("RUN_MANIFEST.json", manifest)
    if store is not None:
        store.refresh_archives()


def bounded_failure(error):
    return {"stage": stage, "type": type(error).__name__,
            "bounded_message_urls_redacted": re.sub(r"https?://\S+", "<url>", str(error))[:500],
            "frames": [{"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
                       for frame in traceback.extract_tb(error.__traceback__)]}


def download_verified_bytes(url, weight, client, deadline_seconds):
    """Same bounded, pinned public-weight RAM transport as the successful V2 pilot."""
    expected_bytes, buffer, digest, received = weight["bytes"], io.BytesIO(), hashlib.sha256(), 0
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


def prepare_bundled_modules():
    directory = OUT/"decoder_modules"
    directory.mkdir()
    expected_names = {item["name"] for item in DECODER_SOURCE_IDENTITIES}
    assert len(expected_names) == len(DECODER_SOURCE_IDENTITIES) and set(DECODER_SOURCES) == expected_names
    for item in DECODER_SOURCE_IDENTITIES:
        name, source = item["name"], DECODER_SOURCES[item["name"]]
        path = Path(name)
        assert not path.is_absolute() and ".." not in path.parts and 1 <= len(path.parts) <= 2
        assert len(path.parts) == 1 or path.parts[0] == "constrained_controller"
        assert name.endswith(".py") and path.parts[0].removesuffix(".py") not in sys.modules
        raw = source.encode("utf-8")
        assert len(raw) == item["bytes"] and sha(raw) == item["sha256"]
        (directory/name).parent.mkdir(parents=True, exist_ok=True)
        (directory/name).write_bytes(raw)
    sys.path.insert(0, str(directory.resolve()))


for name, document in (("INPUTS.json", INPUTS), ("PLAN.json", PLAN),
                       ("ONLINE_GATE.json", GATE), ("CRITICS_FIXED_BEFORE_TEST_SCORING.json", CRITIC_FIXED)):
    original = SOURCE_ORIGINALS[name].encode("utf-8")
    assert json.loads(original) == document
    with (OUT/name).open("wb") as handle:
        handle.write(original)
        handle.flush()
        os.fsync(handle.fileno())
write("DECODER_SOURCE_MANIFEST.json", {"files": DECODER_SOURCE_IDENTITIES})
write("OUTPUTS.json", {"schema": "hepta.ndu.constrained-online-payloads.v1", "records": [], "complete": False})
write("DECISIONS.json", {"schema": "hepta.ndu.constrained-online-decisions.v1", "decisions": [], "complete": False})
write("POLICY_RUNS.json", {"schema": "hepta.ndu.constrained-online-policy-runs.v1", "policy_runs": [], "complete": False})
write("MODEL_MANIFEST.json", {"model": PLAN["model"], "files": [], "complete": False})
write("PREDICTIONS_FIXED_BEFORE_SCORING.json", {"outputs_fixed": False, "model_calls": 0})
for name in ("TOKEN_BYTES.json", "TOKENIZER_ADMISSION.json", "PROCESSOR_PREFLIGHT.json",
             "TOKENIZER_ORIGINAL.json", "TOKENIZER_CONFIG_ORIGINAL.json"):
    write(name, {"complete": False, "stage": "not_yet_admitted"})
(OUT/"dependencies.log").write_text("")
checkpoint("admission")

try:
    prepare_bundled_modules()
    from online_artifact_store import ArtifactStore
    from online_contract import admit, canonical_bytes, order, prompt
    from online_flow import run_policy
    from mask_fsa import current_caption_mask
    from processor_preflight import preflight_processor
    from token_evidence import token_table_document, termination_record
    from tokenizer_admission import FILE_IDENTITIES, admit_fixed_tokenizer
    from transformers_adapter import PreparedDecode
    store = ArtifactStore(OUT)
    checkpoint("admission")
    identities = {name: {"bytes": len(SOURCE_ORIGINALS[name].encode()),
                          "sha256": sha(SOURCE_ORIGINALS[name].encode())}
                  for name in ("INPUTS.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json")}
    admit(PLAN, INPUTS, GATE, CRITIC_FIXED, identities)
    checkpoint("dependencies")
    pins = [f"{key}=={value}" for key, value in PLAN["libraries"].items() if key != "torch"]
    with (OUT/"dependencies.log").open("wb") as log:
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]+pins,
                       stdout=log, stderr=subprocess.STDOUT, timeout=180, check=True)
    import torch
    import requests
    from huggingface_hub import snapshot_download, hf_hub_url
    from safetensors.torch import load as load_safetensors_bytes
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer, GenerationConfig
    manifest["libraries"] = {name: metadata.version(name) for name in PLAN["libraries"]}
    assert all(manifest["libraries"][name] == version for name, version in PLAN["libraries"].items() if name != "torch")
    manifest["decoder_dependency_versions"] = {name: metadata.version(name) for name in ("tokenizers", "jinja2", "numpy")}
    assert torch.cuda.is_available()
    torch.set_num_threads(2)
    manifest["device"] = {"name": torch.cuda.get_device_name(0),
                          "capability": list(torch.cuda.get_device_capability(0)),
                          "total_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
                          "torch_cuda": torch.version.cuda}
    manifest["inherited_resource_limits"] = {name: list(resource.getrlimit(getattr(resource, name)))
        for name in ("RLIMIT_AS", "RLIMIT_DATA", "RLIMIT_FSIZE", "RLIMIT_CPU")}
    address_limit = resource.getrlimit(resource.RLIMIT_AS)[0]
    assert address_limit == resource.RLIM_INFINITY or address_limit >= PLAN["transport"]["minimum_address_space_bytes"]
    checkpoint("download_pinned_tokenizer_and_config")
    downloaded = time.perf_counter()
    model_path = Path(snapshot_download(PLAN["model"]["id"], revision=PLAN["model"]["revision"], token=False,
                     cache_dir=str(OUT/"model_cache"),
                     allow_patterns=["*.json", "merges.txt", "vocab.json", "LICENSE", "README.md"]))
    model_files = []
    for path in sorted(model_path.rglob("*")):
        if path.is_file():
            model_files.append({"path": str(path.relative_to(model_path)), "bytes": path.stat().st_size,
                                "sha256": sha(path.read_bytes())})
    write("MODEL_MANIFEST.json", {"model": PLAN["model"], "files": model_files, "complete": False})
    for source, destination in (("tokenizer.json", "TOKENIZER_ORIGINAL.json"),
                                ("tokenizer_config.json", "TOKENIZER_CONFIG_ORIGINAL.json")):
        raw = (model_path/source).read_bytes()
        assert (len(raw), sha(raw)) == FILE_IDENTITIES[source]
        with (OUT/destination).open("wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    del raw
    checkpoint("tokenizer_admission")
    preflight_started = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=False, local_files_only=True)
    config = AutoConfig.from_pretrained(model_path, trust_remote_code=False, local_files_only=True)
    admission = admit_fixed_tokenizer(tokenizer, model_path)
    write("TOKENIZER_ADMISSION.json", admission.receipt)
    write("TOKEN_BYTES.json", token_table_document(admission, PLAN["model"]["revision"]))
    token_table_sha = sha((OUT/"TOKEN_BYTES.json").read_bytes())
    checkpoint("processor_preflight")
    preflight = preflight_processor(tokenizer, admission,
                                   [packet["damaged_text"] for packet in INPUTS["packets"]], config.vocab_size)
    write("PROCESSOR_PREFLIGHT.json", preflight)
    manifest["preflight_seconds"] = time.perf_counter()-preflight_started
    manifest["preflight_model_generate_calls"] = 0
    checkpoint("download_pinned_public_weights")
    weight = PLAN["transport"]["weight"]
    weight_url = hf_hub_url(PLAN["model"]["id"], weight["path"], revision=PLAN["model"]["revision"])
    weight_bytes = download_verified_bytes(weight_url, weight, requests, PLAN["transport"]["download_deadline_seconds"])
    model_files.append(dict(weight, storage="bounded RAM; no weight file created"))
    manifest["download_and_preflight_seconds"] = time.perf_counter()-downloaded
    write("MODEL_MANIFEST.json", {"model": PLAN["model"], "files": model_files, "complete": True,
                                  "weight_storage": "bounded RAM"})
    checkpoint("load_model")
    loading = time.perf_counter()
    state_dict = load_safetensors_bytes(weight_bytes)
    del weight_bytes
    model, loading_info = AutoModelForCausalLM.from_pretrained(None, config=config, state_dict=state_dict,
        torch_dtype=torch.float16, output_loading_info=True, low_cpu_mem_usage=False, attn_implementation="sdpa",
        trust_remote_code=False, local_files_only=True)
    manifest["model_loading_info"] = loading_info
    assert all(not loading_info.get(key) for key in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs"))
    del state_dict
    gc.collect()
    model.generation_config = GenerationConfig.from_pretrained(model_path, local_files_only=True)
    model = model.to("cuda").eval()
    torch.cuda.synchronize()
    manifest["load_seconds"] = time.perf_counter()-loading
    manifest["actual_parameter_count"] = sum(parameter.numel() for parameter in model.parameters())
    manifest["actual_parameter_dtypes"] = sorted({str(parameter.dtype) for parameter in model.parameters()})
    generation = PLAN["generation"]
    manifest["effective_generation_configurations"] = preflight["generation_configurations_by_maximum_tokens"]
    checkpoint("generate")
    def generate_action(packet, policy, position, slot, action, previous, decision_ticket):
        global active_prepared, active_attempt, call_started, persistence_started
        active_prepared, active_attempt, call_started, persistence_started = None, None, None, None
        assert action in ("initial", "refine") and slot == 3*(packet["packet_index"]-64)+position
        assert order(packet["packet_index"])[position] == policy
        ordinal = 2*slot+int(action == "refine")
        assert all(attempt["record_ordinal"] != ordinal for attempt in attempts)
        if action == "initial":
            assert previous is None and decision_ticket is None
        else:
            assert decision_ticket["slot"] == slot and decision_ticket["policy"] == policy
            decision = decisions[decision_ticket["decision_index"]]
            assert decision["slot"] == slot and decision["policy"] == policy and decision["action"] == "refine"
            assert decision["packet_index"] == packet["packet_index"] and decision["initial_record_ordinal"] == 2*slot
            assert decision["initial_raw_text_sha256"] == sha(previous.encode("ascii"))
            assert decision_ticket["decision_sha256"] == sha(canonical_bytes(decision))
            assert decision_ticket["decisions_prefix_sha256"] == sha((OUT/"DECISIONS.json").read_bytes())
        store.ensure_next_record_capacity()
        active_policy["phase"] = action+"_preparation"
        damaged, index = packet["damaged_text"], packet["packet_index"]
        seed = generation["initial_seed_base" if action == "initial" else "refinement_seed_base"]+index
        prompt_text = prompt(damaged, previous)
        torch.cuda.synchronize()
        call_started = time.perf_counter()
        text = tokenizer.apply_chat_template([{"role": "user", "content": prompt_text}], tokenize=False,
                                            add_generation_prompt=True, enable_thinking=False)
        tokens = tokenizer(text, return_tensors="pt").to("cuda")
        active_prepared = PreparedDecode(model, tokenizer, admission, tokens, damaged, seed)
        assert active_prepared.generation_configuration == manifest["effective_generation_configurations"][str(len(damaged)+1)]
        before, after = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        active_attempt = {"packet_index": index, "experimental_split": "sealed_test", "slot": slot,
            "policy": policy, "order_position": position, "record_ordinal": ordinal, "action": action,
            "seed": seed, "input_sha256": packet["input_sha256"], "maximum_new_tokens": len(damaged)+1,
            "decision_ticket": decision_ticket, "dispatch_intent_recorded": True,
            "dispatch_elapsed_task_seconds": time.perf_counter()-started,
            "synchronized_completed": False, "output_retained": False,
            "physical_cost_if_interrupted": "unknown, never assumed zero", **active_prepared.execution_state}
        attempts.append(active_attempt)
        checkpoint("generate")

        def synchronized(state):
            active_attempt.update(state)
            after.record()
            torch.cuda.synchronize()
            active_attempt["wall_to_synchronization_seconds"] = time.perf_counter()-call_started
            active_attempt["cuda_event_span_milliseconds"] = before.elapsed_time(after)
            checkpoint("generate")

        before.record()
        decoded = active_prepared.generate(synchronized)
        active_attempt.update(active_prepared.execution_state, output_token_count=decoded["output_token_count"],
            output_token_ids=decoded["output_token_ids"], raw_text_sha256=sha(decoded["raw_text"].encode("ascii")),
            score_reduction_wall_seconds=decoded["score_reduction_wall_seconds"],
            whole_output_validation_wall_seconds=decoded["whole_output_validation_wall_seconds"])
        raw = decoded["raw_text"]
        row = {**decoded, "packet_index": index, "experimental_split": "sealed_test", "policy": policy,
            "slot": slot, "order_position": position, "record_ordinal": ordinal, "action": action,
            "prompt": prompt_text, "raw_text_sha256": sha(raw.encode("ascii")),
            "input_sha256": packet["input_sha256"], "token_table_sha256": token_table_sha,
            "input_token_count": tokens["input_ids"].shape[1], "decision_ticket": decision_ticket,
            "generation_call_wall_seconds": time.perf_counter()-call_started,
            "cuda_event_span_milliseconds": active_attempt["cuda_event_span_milliseconds"],
            "effective_eos_token_ids": list(admission.eos_ids),
            "termination_record": termination_record(active_prepared.machine, decoded["output_token_ids"], raw, token_table_sha)}
        persistence_started = time.perf_counter()
        checkpoint("persist_output")
        record_index = store.write_record(ordinal, row)
        store.refresh_archives()
        next_records = records+[record_index]
        write("OUTPUTS.json", {"schema": "hepta.ndu.constrained-online-payloads.v1", "records": next_records,
                                "complete": False, "target_content_received": False})
        records.append(record_index)
        active_attempt.update(output_retained=True, record_artifact=record_index["record_artifact"],
                              output_persistence_wall_seconds=time.perf_counter()-persistence_started)
        active_policy["phase"] = "awaiting_decision" if action == "initial" else "awaiting_policy_receipt"
        checkpoint("generate")
        active_prepared, active_attempt, call_started, persistence_started = None, None, None, None
        print(json.dumps({"event": "constrained_online_output_retained", "slot": slot, "policy": policy,
                          "action": action, "record_ordinal": ordinal, "output_token_count": decoded["output_token_count"]}), flush=True)
        return row, record_index

    def commit_decision(decision):
        active_policy["phase"] = "persist_decision"
        assert decision["slot"] == len(decisions)
        decision_index = len(decisions)
        decisions.append(decision)
        write("DECISIONS.json", {"schema": "hepta.ndu.constrained-online-decisions.v1", "decisions": decisions, "complete": False})
        checkpoint("decision_durable")
        active_policy["phase"] = "decision_durable"
        return {"slot": decision["slot"], "policy": decision["policy"], "packet_index": decision["packet_index"],
                "decision_index": decision_index, "decision_sha256": sha(canonical_bytes(decision)),
                "decisions_prefix_sha256": sha((OUT/"DECISIONS.json").read_bytes()),
                "durable_checkpoint_elapsed_task_seconds": time.perf_counter()-started}

    def commit_policy(policy_run):
        active_policy["phase"] = "persist_policy_receipt"
        assert policy_run["slot"] == len(policy_runs)
        policy_runs.append(policy_run)
        write("POLICY_RUNS.json", {"schema": "hepta.ndu.constrained-online-policy-runs.v1", "policy_runs": policy_runs, "complete": False})
        checkpoint("policy_receipt_durable")

    for packet in INPUTS["packets"]:
        for position, policy in enumerate(order(packet["packet_index"])):
            active_policy = {"packet_index": packet["packet_index"], "policy": policy, "order_position": position,
                             "slot": 3*(packet["packet_index"]-64)+position, "phase": "initial",
                             "started_elapsed_task_seconds": time.perf_counter()-started}
            run_policy(packet, policy, position, GATE, identities["ONLINE_GATE.json"]["sha256"],
                       generate_action, commit_decision, commit_policy, time.perf_counter)
            active_policy = None
            checkpoint("between_policies")
    assert len(decisions) == len(policy_runs) == 96 and 128 <= len(records) <= 160
    assert len(attempts) == len(records) == sum(row["actual_model_calls"] for row in policy_runs)
    assert all(row["synchronized_completed"] and row["output_retained"] for row in attempts)
    checkpoint("finalize")
    write("OUTPUTS.json", {"schema": "hepta.ndu.constrained-online-payloads.v1", "records": records,
                            "complete": True, "target_content_received": False})
    write("DECISIONS.json", {"schema": "hepta.ndu.constrained-online-decisions.v1", "decisions": decisions, "complete": True})
    write("POLICY_RUNS.json", {"schema": "hepta.ndu.constrained-online-policy-runs.v1", "policy_runs": policy_runs, "complete": True})
    manifest["peak_cuda_allocated_bytes"] = torch.cuda.max_memory_allocated()
    bindings = {name: sha((OUT/name).read_bytes()) for name in ("OUTPUTS.json", "DECISIONS.json", "POLICY_RUNS.json",
        "TOKEN_BYTES.json", "TOKENIZER_ADMISSION.json", "PROCESSOR_PREFLIGHT.json", "DECODER_SOURCE_MANIFEST.json",
        "INPUTS.json", "PLAN.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json")}
    write("PREDICTIONS_FIXED_BEFORE_SCORING.json", {"outputs_fixed": True, "model_calls": len(records),
        "decision_count": len(decisions), "target_content_received": False, "source_sha256": SOURCE_SHA256,
        "artifact_sha256": bindings})
    manifest["passed"] = True
except Exception as error:
    manifest["passed"] = False
    manifest["failure"] = bounded_failure(error)
    failed_at = time.perf_counter()
    if active_attempt is not None and active_prepared is not None:
        active_attempt.update(active_prepared.execution_state)
        active_attempt.update(known_not_dispatched=not active_prepared.execution_state["model_dispatch_started"],
            failed=True, failure_phase=stage, elapsed_since_call_start_to_failure_seconds=failed_at-call_started)
        if persistence_started is not None:
            active_attempt["observed_output_persistence_until_failure_seconds"] = failed_at-persistence_started
    if active_policy is not None:
        active_policy.update(failed=True, elapsed_since_policy_start_to_failure_seconds=
                             failed_at-started-active_policy["started_elapsed_task_seconds"])
finally:
    manifest["max_rss_native_units"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    try:
        checkpoint(stage)
    except Exception as error:
        manifest.update(passed=False, artifact_checkpoint_failure=bounded_failure(error))
        write("RUN_MANIFEST.json", manifest)
    print(json.dumps({"passed": manifest["passed"], "stage": stage, "output_retained_calls": len(records),
                      "wall_seconds": time.perf_counter()-started}), flush=True)
if not manifest["passed"]:
    raise SystemExit(1)
