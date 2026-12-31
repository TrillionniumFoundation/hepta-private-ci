"""One offline environment/tokenizer preflight; no model construction or forward."""
import argparse
import hashlib
import importlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
from types import SimpleNamespace

FILE_CAP = 3 * 1024 * 1024
PACKAGES = ("numpy", "torch", "transformers", "tokenizers", "safetensors")
ENVIRONMENT = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
               "HF_HUB_DISABLE_TELEMETRY": "1", "TOKENIZERS_PARALLELISM": "false",
               "CUDA_VISIBLE_DEVICES": "", "OMP_NUM_THREADS": "1",
               "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
               "NUMEXPR_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_file(path, report, stage, cap=FILE_CAP):
    row = report["reads"].setdefault(stage, {"attempted": 0, "completed": 0, "bytes": 0})
    row["attempted"] += 1
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular_file_required")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    row["bytes"] += len(raw)
    if len(raw) > cap:
        raise ValueError("file_cap_exceeded")
    row["completed"] += 1
    return raw


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False,
                      ensure_ascii=False) + "\n").encode()
    if len(raw) > FILE_CAP:
        raise ValueError("output_json_cap")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def safe_error(error):
    message = str(error)
    safe = isinstance(error, (ValueError, AssertionError)) and len(message) < 160 and "/" not in message
    return {"type": type(error).__name__, "reason": message if safe else "private_stderr_has_detail"}


def versions():
    result = {}
    for name in PACKAGES:
        try:
            result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = None
    return result


def snapshot(root, manifest, report, stage):
    result = {}
    for name, expected in sorted(manifest["files"].items()):
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts or "\\" in name:
            raise ValueError("invalid_frozen_member")
        got = identity(read_file(root / name, report, stage))
        if got != expected:
            raise ValueError("source_or_input_identity_mismatch")
        result[name] = got
    return result


class ScopeGuard:
    """Audited Python events/main-thread calls, not an OS security proof."""
    def __init__(self):
        self.active = True
        self.profile_locked = False
        self.codes = {}
        self.counts = {key: 0 for key in (
            "network_attempts", "subprocess_attempts", "weight_open_attempts",
            "pretrained_load_attempts", "model_init_attempts", "model_forward_attempts",
            "profile_change_attempts", "config_init_entries", "tokenizer_init_entries",
            "direct_encode_entries", "direct_decode_entries")}

    def reject(self, key):
        self.counts[key] += 1
        raise RuntimeError("preflight_forbidden_operation:" + key)

    def audit(self, event, args):
        if not self.active:
            return
        if event in ("socket.connect", "socket.getaddrinfo"):
            self.reject("network_attempts")
        if event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.fork"):
            self.reject("subprocess_attempts")
        if event == "sys.setprofile" and self.profile_locked:
            self.reject("profile_change_attempts")
        if event == "open" and args and isinstance(args[0], (str, bytes)):
            name = os.fsdecode(args[0]).replace("\\", "/").rsplit("/", 1)[-1]
            if (name.endswith(".safetensors") or name.startswith("pytorch_model") or
                    name in ("tf_model.h5", "flax_model.msgpack")):
                self.reject("weight_open_attempts")

    def profile(self, frame, event, argument):
        if event != "call" or not self.active:
            return
        module = frame.f_globals.get("__name__", "")
        name = frame.f_code.co_name
        if module.startswith("transformers.models.gpt_neox.modeling_gpt_neox"):
            if name == "__init__":
                self.reject("model_init_attempts")
            if name in ("forward", "__call__"):
                self.reject("model_forward_attempts")
        if module.startswith("transformers.models.gpt_neox.configuration_gpt_neox") and name == "__init__":
            self.counts["config_init_entries"] += 1
        if ((module.startswith("transformers") and name in ("from_pretrained", "_load_pretrained_model")) or
                (module.startswith("huggingface_hub") and name in ("hf_hub_download", "snapshot_download"))):
            self.reject("pretrained_load_attempts")
        caller = frame.f_back
        if caller is not None and caller.f_globals.get("__name__") == "prepare_public_inputs":
            key = self.codes.get(frame.f_code)
            if key is not None:
                self.counts[key] += 1

    def install(self):
        sys.addaudithook(self.audit)
        sys.setprofile(self.profile)
        self.profile_locked = True

    def stop(self):
        self.profile_locked = False
        sys.setprofile(None)
        self.active = False


def class_identity(classes, package_root, report, stage):
    result = {}
    for requested, cls in classes.items():
        path = Path(inspect.getfile(cls)).resolve()
        if not path.is_relative_to(package_root) or not cls.__module__.startswith("transformers.models.gpt_neox."):
            raise ValueError("official_class_module_location_gate")
        result[requested] = {"resolved_class": cls.__module__ + "." + cls.__name__,
            "source_relative_to_transformers": str(path.relative_to(package_root)),
            **identity(read_file(path, report, stage))}
    return result


def inspect_api(classes):
    model = classes["GPTNeoXForCausalLM"]
    if model.__name__ != "GPTNeoXForCausalLM" or classes["GPTNeoXConfig"].__name__ != "GPTNeoXConfig":
        raise ValueError("official_requested_class_name_gate")
    signatures = {}
    for name in ("forward", "get_input_embeddings", "get_output_embeddings", "load_state_dict"):
        method = getattr(model, name, None)
        if not callable(method):
            raise ValueError("future_model_interface_missing")
        signatures[name] = str(inspect.signature(method))
    params = inspect.signature(model.forward).parameters
    variadic = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    accepts = {name: name in params or variadic for name in
               ("input_ids", "attention_mask", "position_ids", "use_cache")}
    if not all(accepts.values()):
        raise ValueError("future_forward_signature_gate")
    return {"signatures": signatures, "signature_may_accept": accepts,
            "method_calls_performed": 0,
            "scope": "signature presence only; no checkpoint loading or forward interoperability demonstrated"}


def run(args):
    root, out = args.source.resolve(), args.output.resolve()
    started, cpu = time.monotonic(), time.process_time()
    report = {"schema": "hepta.greedy-colab-preflight.result.v1", "status": "started",
        "reads": {}, "errors": [], "source_unchanged": False,
        "freeze_sha256": args.freeze_sha256, "protocol_sha256": args.protocol_sha256,
        "official_import_attempted": 0, "official_import_completed": 0,
        "prepare_attempted": 0, "prepare_completed": 0, "old_control_runs": 0,
        "guard_scope": "Python audit events and main-thread GPTNeoX call entries; not an OS or native-library security proof"}
    manifest = None
    guard = ScopeGuard()
    prepared_status = {"prepared": False, "checkpoint_weights_opened": False, "model_forwards": 0}
    stage = "initial_binding"
    out.mkdir(parents=False, exist_ok=False)
    def event(name):
        with (out / "PREFLIGHT_EVENTS.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"stage": name, "elapsed_seconds": time.monotonic()-started,
                                     "prepare_attempted": report["prepare_attempted"],
                                     "prepare_completed": report["prepare_completed"]}, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    try:
        event(stage)
        freeze = read_file(root / "SOURCE_FREEZE.json", report, stage)
        if identity(freeze)["sha256"] != args.freeze_sha256:
            raise ValueError("freeze_hash_mismatch")
        manifest = parse(freeze)
        if manifest["schema"] != "hepta.greedy-colab-preflight.source-freeze.v1":
            raise ValueError("freeze_schema")
        report["source_before"] = snapshot(root, manifest, report, "source_before")
        protocol_raw = read_file(root / "PROTOCOL_V1.json", report, stage)
        if identity(protocol_raw)["sha256"] != args.protocol_sha256:
            raise ValueError("protocol_hash_mismatch")
        protocol = parse(protocol_raw)
        if protocol["schema"] != "hepta.greedy-colab-preflight.protocol.v1":
            raise ValueError("protocol_schema")
        report["request_id"] = protocol["request_id"]
        report["environment_flags"] = {name: os.environ.get(name) for name in ENVIRONMENT}
        if report["environment_flags"] != ENVIRONMENT:
            raise ValueError("offline_or_single_thread_flags_mismatch")
        report["runtime"] = {"python": platform.python_version(), "machine": platform.machine(),
                             "packages": versions(), "cpu_affinity_count": len(os.sched_getaffinity(0))}
        if report["runtime"]["cpu_affinity_count"] != 1:
            raise ValueError("single_cpu_affinity_gate")
        guard.install()
        stage = "official_import"
        event(stage)
        report["official_import_attempted"] += 1
        transformers = importlib.import_module("transformers")
        classes = {name: getattr(transformers, name) for name in
                   ("GPTNeoXForCausalLM", "GPTNeoXConfig", "GPTNeoXTokenizerFast")}
        package_root = Path(transformers.__file__).resolve().parent
        report["official_before"] = class_identity(classes, package_root, report, "official_before")
        report["api"] = inspect_api(classes)
        torch = importlib.import_module("torch")
        report["torch_thread_setting_attempted"] = True
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        report["torch_threads"] = {"intraop": torch.get_num_threads(),
                                   "interop": torch.get_num_interop_threads()}
        if report["torch_threads"] != {"intraop": 1, "interop": 1}:
            raise ValueError("torch_single_thread_gate")
        for name, key in (("__init__", "tokenizer_init_entries"), ("encode", "direct_encode_entries"),
                          ("decode", "direct_decode_entries")):
            code = getattr(getattr(classes["GPTNeoXTokenizerFast"], name), "__code__", None)
            if code is None:
                raise ValueError("tokenizer_python_entry_trace_unavailable")
            guard.codes[code] = key
        report["official_import_completed"] += 1
        stage = "original_prepare"
        event(stage)
        sys.path.insert(0, str(root / "source"))
        prepare_module = importlib.import_module("prepare_public_inputs")
        if Path(prepare_module.__file__).resolve() != root / "source/prepare_public_inputs.py":
            raise ValueError("prepare_module_location")
        prepared = out / "prepared"
        prepared.mkdir(exist_ok=False)
        prepare_args = SimpleNamespace(raw=root / "RAW_INPUTS_REUSED_TOKENS_DRAFT.json",
            cache=root / "metadata", assets_manifest=root / "PUBLIC_ASSETS.json",
            assets_sha256=protocol["assets_manifest_sha256"],
            source_manifest=root / "source/SOURCE_MANIFEST.json",
            source_sha256=protocol["source_manifest_sha256"], out=prepared)
        prepare_start = time.monotonic()
        report["prepare_attempted"] += 1
        try:
            prepared_status.update(prepare_module.prepare(prepare_args))
            report["prepare_completed"] += 1
        finally:
            prepared_status["elapsed_seconds"] = time.monotonic()-prepare_start
        stage = "new_output_binding"
        event(stage)
        new_inputs = read_file(prepared / "INPUTS.json", report, stage)
        historical = read_file(root / "historical/INPUTS.json", report, stage)
        if new_inputs != historical or identity(historical) != protocol["historical_inputs"]:
            raise ValueError("new_colab_tokens_differ_from_frozen_historical_inputs")
        report["new_inputs_match_historical_bytes"] = True
        report["prepared_artifacts"] = {name: identity(read_file(prepared / name, report, stage))
                                       for name in ("INPUTS.json", "SOFTWARE_LOCK.json", "PROTOCOL.json")}
        report["official_after"] = class_identity(classes, package_root, report, "official_after")
        if report["official_before"] != report["official_after"] or versions() != report["runtime"]["packages"]:
            raise ValueError("official_software_identity_changed")
        if any(guard.counts[key] for key in guard.counts if key.endswith("attempts")):
            raise ValueError("forbidden_attempt_was_observed")
        if (guard.counts["tokenizer_init_entries"], guard.counts["direct_encode_entries"],
                guard.counts["direct_decode_entries"]) != (1, 40, 8):
            raise ValueError("original_prepare_direct_call_counts")
        report["status"] = "passed_public_metadata_and_environment_preflight"
    except BaseException as error:
        report["status"] = "failed"
        report["errors"].append({"stage": stage, **safe_error(error)})
        if report["prepare_attempted"] and not report["prepare_completed"]:
            prepared_status["failure"] = safe_error(error)
        traceback.print_exc()
    finally:
        guard.stop()
        report["observed_guard_counts"] = guard.counts
        if manifest is not None:
            try:
                report["source_after"] = snapshot(root, manifest, report, "source_after")
                report["source_unchanged"] = report.get("source_before") == report["source_after"]
                frozen_after = read_file(root / "SOURCE_FREEZE.json", report, "source_after")
                if not report["source_unchanged"] or identity(frozen_after)["sha256"] != args.freeze_sha256:
                    raise ValueError("source_or_freeze_changed")
            except BaseException as error:
                report["errors"].append({"stage": "source_after", **safe_error(error)})
                report["status"] = "failed"
        report["scope"] = {"model_weights_requested_by_this_entry": 0, "model_instances_constructed_by_this_entry": 0,
            "complete_model_forwards_by_this_entry": 0, "optimizer_updates": 0,
            "scientific_runner_invocations": 0, "old_fetch_status": "unknown_not_modified",
            "interpretation": "source/API scope plus observed guards; preparation alone does not qualify a model experiment"}
        report["child_wall_seconds_before_output_write"] = time.monotonic()-started
        report["child_cpu_seconds_before_output_write"] = time.process_time()-cpu
        report["child_peak_rss_kib_before_output_write"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        for name, value in (("PREPARATION_STATUS.json", prepared_status), ("PREFLIGHT_REPORT.json", report)):
            try:
                save(out / name, value)
            except BaseException as error:
                report["status"] = "failed"
                report["errors"].append({"stage": "write_" + name, **safe_error(error)})
                traceback.print_exc()
        print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    return 0 if report["status"] == "passed_public_metadata_and_environment_preflight" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("freeze_sha256")
    parser.add_argument("protocol_sha256")
    raise SystemExit(run(parser.parse_args()))
