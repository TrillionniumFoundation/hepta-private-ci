"""Public Pythia-14m strict schema diagnostic. No training, forwards or private inputs."""
PROTOCOL = {
  "schema": "pft.pythia14m.strict-load-schema-diagnostic.v1",
  "purpose": "Observe actual checkpoint/model schema, preserve raw strict-load exception, and conditionally verify the single official head-key rename.",
  "request_id": "pft-pythia14m-load-v1-debb7f791085-20261231",
  "scope": "Public model/config only; no prompt, private input, forward, generation, training, optimizer, or candidate construction.",
  "model_repository": "EleutherAI/pythia-14m",
  "model_revision": "f1545025bb394553a7f4e547db0874886f05ef9c",
  "assets": [
    {
      "name": "config.json",
      "bytes": 698,
      "sha256": "f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17"
    },
    {
      "name": "model.safetensors",
      "bytes": 28143920,
      "sha256": "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"
    }
  ],
  "expected_packages": {
    "numpy": "2.4.6",
    "torch": "2.14.1+cpu",
    "transformers": "5.24.1",
    "tokenizers": "0.23.3",
    "safetensors": "0.8.0"
  },
  "official_source_sha256": {
    "models/gpt_neox/modeling_gpt_neox.py": "9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae",
    "models/gpt_neox/configuration_gpt_neox.py": "96d4f38cdbf4ecfcde2efe4b9268fac045cf47172e5f9166db55e99cef064ba2",
    "conversion_mapping.py": "6e4085f1c941c55b4d12cdddcbb6134a683fe3639af853988bcb1c026ac2d88c"
  },
  "permitted_mapping": {
    "source": "embed_out.weight",
    "target": "lm_head.weight",
    "when": "This is the sole missing/unexpected pair, all shapes/dtypes/finiteness match, no collision, full mapping bijective, current class/config/conversion source pins exact."
  },
  "model_tensor_count": 76,
  "parameter_elements": 14067712,
  "parent_f32_head_sha256": "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6",
  "maximum_model_initializations": 1,
  "maximum_raw_strict_load_attempts": 1,
  "maximum_conditional_mapped_strict_load_attempts": 1,
  "strict_false_allowed": False,
  "existing_tensor_objects_preserved": True,
  "all_loaded_tensor_bytes_verified": True,
  "prior_v1_missing_exception_not_reconstructed": True,
  "model_forward_budget": 0,
  "training_steps": 0,
  "dependency_installs": 0,
  "public_profile": "public-ml-600s-work1g-art32m-v1",
  "cloud_wall_seconds": 600,
  "internal_deadline_seconds": 560,
  "maximum_download_attempts_per_asset": 1,
  "automatic_retries": False,
  "no_checkpoint_in_output_artifacts": True
}

import contextlib
import hashlib
import importlib.metadata
import inspect
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
START_WALL, START_CPU = time.monotonic(), time.process_time()
RESULT = {
    "schema": "pft.pythia14m.strict-load-schema-diagnostic-result.v1",
    "status": "RUNNING", "phase": "entry", "stages": [], "downloads": [],
    "model_initializations": {"attempted": 0, "completed": 0},
    "raw_strict_load": {"attempted": 0, "completed": 0},
    "mapped_strict_load": {"attempted": 0, "completed": 0},
    "forward_attempts": 0, "forward_completed": 0, "training_steps": 0,
    "optimizer_updates": 0, "candidate_constructions": 0,
    "dependency_installs": 0, "production_writes": 0,
    "private_inputs_read": 0, "prior_missing_exception_reconstructed": False,
    "strict_false_used": False, "automatic_retry": False,
    "checkpoint_in_collected_outputs": False,
}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON constant")))

@contextlib.contextmanager
def stage(name):
    RESULT["phase"] = name
    record = {"name": name, "status": "RUNNING"}
    RESULT["stages"].append(record)
    wall, cpu = time.monotonic(), time.process_time()
    try:
        yield record
        record["status"] = "COMPLETED"
    except BaseException:
        record["status"] = "FAILED"
        raise
    finally:
        record["wall_seconds"] = time.monotonic()-wall
        record["cpu_seconds"] = time.process_time()-cpu

def exception_detail(error):
    message = str(error)
    trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
    return {"type": type(error).__name__, "message": message, "traceback": trace,
        "message_bytes": len(message.encode()), "message_sha256": digest(message.encode()),
        "traceback_bytes": len(trace.encode()), "traceback_sha256": digest(trace.encode()),
        "truncated": False}

def hash_file(path):
    h, total = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while True:
            block = stream.read(1 << 20)
            if not block:
                break
            total += len(block)
            h.update(block)
    return {"bytes": total, "sha256": h.hexdigest()}

def acquire_public(asset, directory):
    entry = {"name": asset["name"], "attempts": 1, "completed": False,
        "application_body_bytes_read": 0, "file_bytes_written": 0,
        "http_request_open_attempts": 1, "redirects": 0,
        "read_calls": 0, "automatic_retries": 0, "range_requests": 0}
    RESULT["downloads"].append(entry)
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            parsed = urllib.parse.urlsplit(newurl)
            require(parsed.scheme == "https" and not parsed.username and not parsed.password,
                    "Public fetch redirect must remain normal HTTPS without credentials")
            entry["redirects"] += 1
            entry["http_request_open_attempts"] += 1
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    url = ("https://huggingface.co/" + PROTOCOL["model_repository"] + "/resolve/" +
           PROTOCOL["model_revision"] + "/" + asset["name"])
    opener = urllib.request.build_opener(Redirect())
    h = hashlib.sha256()
    destination = directory / asset["name"]
    with opener.open(urllib.request.Request(url, headers={"User-Agent":"PFT-schema-diagnostic/1"}), timeout=30) as response:
        entry["http_status"] = response.status
        entry["final_https_hostname"] = urllib.parse.urlsplit(response.geturl()).hostname
        require(response.status == 200, "Public asset response is not complete HTTP 200")
        with destination.open("xb") as output:
            while True:
                entry["read_calls"] += 1
                block = response.read(1 << 20)
                if not block:
                    break
                entry["application_body_bytes_read"] += len(block)
                require(entry["application_body_bytes_read"] <= asset["bytes"], "Public asset exceeds pinned size")
                written = output.write(block)
                require(written == len(block), "Incomplete public asset write")
                entry["file_bytes_written"] += written
                h.update(block)
    require(entry["file_bytes_written"] == asset["bytes"] and h.hexdigest() == asset["sha256"],
            "Public asset bytes or SHA256 mismatch")
    verified = hash_file(destination)
    require(verified == {"bytes":asset["bytes"], "sha256":asset["sha256"]},
            "Public asset independent file rehash mismatch")
    entry.update(completed=True, sha256=h.hexdigest(), independent_rehash=verified)
    return destination

def source_identity(transformers, model_class, config_class):
    root = Path(transformers.__file__).parent
    records = {}
    for relative, expected in PROTOCOL["official_source_sha256"].items():
        path = root / relative
        raw = path.read_bytes()
        records[relative] = {"bytes":len(raw), "sha256":digest(raw), "expected_sha256":expected}
        require(digest(raw) == expected, "Installed official source differs: " + relative)
    require(Path(inspect.getfile(model_class)).resolve() ==
            (root/"models/gpt_neox/modeling_gpt_neox.py").resolve(), "Model alias resolves outside pinned official module")
    require(Path(inspect.getfile(config_class)).resolve() ==
            (root/"models/gpt_neox/configuration_gpt_neox.py").resolve(), "Config alias resolves outside pinned official module")
    return records

def tensor_schema(state):
    return {name:{"shape":list(t.shape), "dtype":str(t.dtype), "device":str(t.device),
                   "elements":t.numel()} for name,t in sorted(state.items())}

def schema_difference(checkpoint, target):
    common = set(checkpoint) & set(target)
    return {
        "missing_keys": sorted(set(target)-set(checkpoint)),
        "unexpected_keys": sorted(set(checkpoint)-set(target)),
        "shape_mismatches": [
            {"key":key,"checkpoint":list(checkpoint[key].shape),"model":list(target[key].shape)}
            for key in sorted(common) if checkpoint[key].shape != target[key].shape],
        "dtype_pairs": [
            {"key":key,"checkpoint":str(checkpoint[key].dtype),"model":str(target[key].dtype)}
            for key in sorted(common)],
    }

def tensor_bytes_hash(tensor):
    array = tensor.detach().cpu().contiguous().numpy()
    return hashlib.sha256(memoryview(array).cast("B")).hexdigest()

def forbid_forward(module, args):
    RESULT["forward_attempts"] += 1
    raise RuntimeError("Diagnostic protocol forbids all model forwards")

def main():
    require(not os.environ.get("HEPTA_PRIVATE_INPUT_ROOT"), "This public diagnostic cannot receive private input roots")
    RESULT["protocol"] = PROTOCOL
    RESULT["protocol_sha256"] = digest(canonical(PROTOCOL))
    RESULT["executed_source"] = hash_file(Path(__file__))
    RESULT["python"] = platform.python_version()
    RESULT["machine"] = platform.machine()
    RESULT["inherited_resource_limits"] = {
        name:list(resource.getrlimit(getattr(resource,name)))
        for name in ("RLIMIT_AS","RLIMIT_CPU","RLIMIT_FSIZE","RLIMIT_NOFILE","RLIMIT_CORE")}
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    with stage("existing_dependency_identity_and_import"):
        RESULT["packages"] = {name:importlib.metadata.version(name) for name in PROTOCOL["expected_packages"]}
        require(RESULT["packages"] == PROTOCOL["expected_packages"],
                "Existing dependency versions differ from the frozen diagnostic; no installation is allowed")
        import torch
        import transformers
        from transformers import GPTNeoXConfig, GPTNeoXForCausalLM
        from safetensors.torch import load_file
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        RESULT["official_source_identity"] = source_identity(transformers, GPTNeoXForCausalLM, GPTNeoXConfig)
        RESULT["torch_environment"] = {
            "threads":torch.get_num_threads(),"interop_threads":torch.get_num_interop_threads(),
            "grad_enabled":torch.is_grad_enabled(),"cuda_initialized":torch.cuda.is_initialized(),
            "cuda_build":torch.version.cuda,"hip_build":torch.version.hip,
            "torch_config":torch.__config__.show()}
        require(not torch.cuda.is_initialized() and torch.version.cuda is None and torch.version.hip is None,
                "Frozen diagnostic requires existing CPU Torch")
    directory = Path(".pythia14m-public-schema-inputs")
    directory.mkdir(mode=0o700, exist_ok=False)
    with stage("one_public_config_acquisition"):
        config_path = acquire_public(PROTOCOL["assets"][0], directory)
    with stage("one_public_checkpoint_acquisition"):
        model_path = acquire_public(PROTOCOL["assets"][1], directory)
    with stage("pinned_config_and_safetensors_header"):
        config_value = unique_json(config_path.read_bytes())
        RESULT["official_config"] = config_value
        expected = {"hidden_size":128, "intermediate_size":512, "num_hidden_layers":6,
            "num_attention_heads":4, "vocab_size":50304, "tie_word_embeddings":False,
            "attention_bias":True, "model_type":"gpt_neox"}
        require(all(type(config_value[k]) is type(v) and config_value[k] == v for k,v in expected.items()),
                "Pinned model architecture fields differ")
        with model_path.open("rb") as stream:
            header_length = struct.unpack("<Q", stream.read(8))[0]
            require(0 < header_length <= 262144, "Unexpected safetensors header length")
            header_raw = stream.read(header_length)
        require(len(header_raw) == header_length, "Incomplete safetensors header")
        header = unique_json(header_raw)
        RESULT["raw_safetensors_header"] = header
        RESULT["raw_safetensors_header_sha256"] = digest(header_raw)
    with stage("single_official_model_initialization"):
        config = GPTNeoXConfig.from_dict(config_value)
        config._attn_implementation = "eager"
        config.use_cache = False
        require(config.tie_word_embeddings is False and config.hidden_size == 128 and config.vocab_size == 50304,
                "Constructed config changed the fixed model contract")
        torch.manual_seed(0)
        RESULT["model_initializations"]["attempted"] += 1
        model = GPTNeoXForCausalLM(config).to(device="cpu", dtype=torch.float32)
        RESULT["model_initializations"]["completed"] += 1
        model.eval()
        model.requires_grad_(False)
        model.register_forward_pre_hook(forbid_forward)
        require(all(p.device.type == "cpu" and p.dtype == torch.float32 for p in model.parameters()),
                "Model is not entirely CPU/F32")
    with stage("checkpoint_decode_and_complete_actual_schema"):
        checkpoint = load_file(str(model_path), device="cpu")
        before = model.state_dict()
        RESULT["checkpoint_schema"] = tensor_schema(checkpoint)
        RESULT["current_model_schema"] = tensor_schema(before)
        RESULT["actual_parameter_elements"] = sum(t.numel() for t in before.values())
        require(len(checkpoint) == len(before) == PROTOCOL["model_tensor_count"] and
                RESULT["actual_parameter_elements"] == PROTOCOL["parameter_elements"],
                "Actual complete parameter schema differs from fixed model size")
        require(set(checkpoint) == set(header)-{"__metadata__"}, "Header and decoded checkpoint keys differ")
        source_hashes = {}
        for key, value in checkpoint.items():
            require(value.dtype in (torch.float16,torch.float32) and value.device.type == "cpu",
                    "Checkpoint has unsupported actual dtype or device")
            require(bool(torch.isfinite(value).all()), "Checkpoint has nonfinite tensor: "+key)
            require(list(value.shape) == header[key]["shape"], "Header and decoded tensor shape differ: "+key)
            source_hashes[key] = tensor_bytes_hash(value)
        RESULT["checkpoint_tensor_sha256"] = source_hashes
        difference = schema_difference(checkpoint, before)
        RESULT["raw_schema_difference"] = difference
        head, embedding = model.get_output_embeddings(), model.get_input_embeddings()
        names = [name for name, param in model.named_parameters(remove_duplicate=False) if param is head.weight]
        head_name = names[0] if len(names) == 1 else None
        RESULT["head_registration_and_tie"] = {
            "registered_parameter_names":names, "getter_matches_lm_head":head is getattr(model,"lm_head",None),
            "config_tie_word_embeddings":config.tie_word_embeddings,
            "head_shape":list(head.weight.shape),"bias_is_none":head.bias is None,
            "same_parameter_object_as_embedding":head.weight is embedding.weight,
            "same_storage_as_embedding":head.weight.untyped_storage().data_ptr() == embedding.weight.untyped_storage().data_ptr()}
        require(head_name == "lm_head.weight" and head is model.lm_head and head.bias is None and
                tuple(head.weight.shape) == (50304,128) and
                head.weight.untyped_storage().data_ptr() != embedding.weight.untyped_storage().data_ptr(),
                "Current official head role or untied-storage contract differs")
    with stage("one_raw_strict_load_observation"):
        RESULT["raw_strict_load"]["attempted"] += 1
        try:
            returned = model.load_state_dict(checkpoint, strict=True)
        except Exception as error:
            RESULT["raw_strict_load"].update(exception=exception_detail(error),
                matching_tensors_may_have_been_copied_before_failure=True)
        else:
            RESULT["raw_strict_load"].update(completed=1,
                returned_missing_keys=list(returned.missing_keys), returned_unexpected_keys=list(returned.unexpected_keys))
    mapped = checkpoint
    mode = "identity"
    if RESULT["raw_strict_load"]["completed"] == 0:
        with stage("conditional_exact_official_head_mapping_admission"):
            error = RESULT["raw_strict_load"]["exception"]
            source, target = PROTOCOL["permitted_mapping"]["source"], PROTOCOL["permitted_mapping"]["target"]
            require(error["type"] == "RuntimeError" and
                    source in error["message"] and target in error["message"] and
                    difference["missing_keys"] == [target] and difference["unexpected_keys"] == [source] and
                    difference["shape_mismatches"] == [] and target not in checkpoint and
                    checkpoint[source].shape == before[target].shape,
                    "Raw failure does not meet the sole official rename condition")
            mapped = dict(checkpoint)
            mapped[target] = mapped.pop(source)
            require(set(mapped) == set(before), "Mapped schema is not an exact bijection")
            require(all(mapped[target if key == source else key] is value for key,value in checkpoint.items()),
                    "Mapping changed or copied a checkpoint tensor object")
            require(all(mapped[key].shape == before[key].shape for key in mapped),
                    "Mapped full tensor shapes differ")
            RESULT["applied_mapping"] = [{"source":source,"target":target}]
            RESULT["mapped_schema_difference"] = schema_difference(mapped, before)
            mode = "unique_official_legacy_head_rename"
        with stage("one_mapped_strict_load"):
            RESULT["mapped_strict_load"]["attempted"] += 1
            try:
                returned = model.load_state_dict(mapped, strict=True)
            except Exception as error:
                RESULT["mapped_strict_load"]["exception"] = exception_detail(error)
                raise
            RESULT["mapped_strict_load"].update(completed=1,
                returned_missing_keys=list(returned.missing_keys), returned_unexpected_keys=list(returned.unexpected_keys))
            require(not returned.missing_keys and not returned.unexpected_keys, "Strict mapping returned residual keys")
    else:
        require(not difference["missing_keys"] and not difference["unexpected_keys"] and not difference["shape_mismatches"],
                "Raw strict load contradicted complete schema")
    with stage("every_loaded_tensor_exact_f32_verification"):
        after = model.state_dict()
        require(set(after) == set(mapped), "Postload full schema changed")
        checked = {}
        for key in sorted(mapped):
            actual = after[key]
            expected = mapped[key].to(device="cpu", dtype=torch.float32)
            expected_sha, actual_sha = tensor_bytes_hash(expected), tensor_bytes_hash(actual)
            require(actual.dtype == torch.float32 and actual.device.type == "cpu" and
                    actual.shape == expected.shape and expected_sha == actual_sha and
                    bool(torch.isfinite(actual).all()), "Loaded tensor bytes differ: "+key)
            checked[key] = {"source_dtype":str(mapped[key].dtype),"target_dtype":str(actual.dtype),
                "shape":list(actual.shape),"f32_sha256":actual_sha,"exact_f32_bytes_equal":True}
        RESULT["loaded_tensor_verification"] = checked
        RESULT["loaded_head_f32_sha256"] = checked["lm_head.weight"]["f32_sha256"]
        require(RESULT["loaded_head_f32_sha256"] == PROTOCOL["parent_f32_head_sha256"],
                "Loaded original parent head identity differs")
        require(model.get_output_embeddings() is head and
                head.weight.untyped_storage().data_ptr() != embedding.weight.untyped_storage().data_ptr(),
                "Head getter or untied storage changed after loading")
        require(RESULT["forward_attempts"] == 0 and not torch.cuda.is_initialized() and
                all(p.grad is None for p in model.parameters()), "Diagnostic performed forbidden model work")
    RESULT["verified_load_mode"] = mode
    RESULT["correct_schema_load_verified"] = True
    RESULT["historical_v1_root_cause_proven"] = False
    RESULT["interpretation"] = ("This is a new observed strict-load diagnostic in the pinned environment. "
        "The absent original V1 exception remains absent; no forward or quality qualification is inferred.")
    return "COMPLETED_SCHEMA_DIAGNOSTIC"

def interrupted(signum, frame):
    raise TimeoutError("Diagnostic interrupted by signal "+str(signum))

for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGALRM,signal.SIGXCPU):
    signal.signal(sig,interrupted)
signal.alarm(PROTOCOL["internal_deadline_seconds"])
try:
    RESULT["status"] = main()
except BaseException as error:
    RESULT["status"] = "FAILED"
    RESULT["failure"] = exception_detail(error)
    RESULT["correct_schema_load_verified"] = False
finally:
    signal.alarm(0)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    RESULT["cost"] = {"after_stdlib_imports_to_result_wall_seconds":time.monotonic()-START_WALL,
        "after_stdlib_imports_to_result_cpu_seconds":time.process_time()-START_CPU,
        "process_cpu_user_seconds":usage.ru_utime,"process_cpu_system_seconds":usage.ru_stime,
        "process_peak_rss_bytes":usage.ru_maxrss*1024,
        "clock_scope":"After stdlib imports through result construction; excludes final write and interpreter startup.",
        "process_usage_scope":"Current process CPU and peak RSS through usage sampling, including interpreter/library work; not controller/provider usage."}
    RESULT["unknown_costs"] = ["TLS/header/DNS/transport overhead","provider billing and monetary cost","full controller CPU/RSS"]
    raw = json.dumps(RESULT,ensure_ascii=True,indent=2,allow_nan=False).encode()+b"\n"
    require(len(raw) <= 8*1024**2,"Diagnostic JSON exceeds the declared output budget")
    with Path("RESULT.json").open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"status":RESULT["status"],"result_bytes":len(raw),"result_sha256":digest(raw),
        "raw_strict_load_completed":RESULT["raw_strict_load"]["completed"],
        "mapped_strict_load_completed":RESULT["mapped_strict_load"]["completed"],
        "forward_attempts":RESULT["forward_attempts"],"training_steps":0}))
if RESULT["status"] == "FAILED":
    raise SystemExit(1)

