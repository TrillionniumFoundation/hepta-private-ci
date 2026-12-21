"""SOURCE ONLY: one real-import/frontend/meta qualification, never a weight loader."""
import argparse
import importlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from zero_common import environment, identity, manifest, read_json, require, verify, write_json

def load_file(name, path, package=False):
    spec = importlib.util.spec_from_file_location(name, path,
        submodule_search_locations=[str(Path(path).parent)] if package else None)
    require(spec is not None and spec.loader is not None, "module_spec")
    module = importlib.util.module_from_spec(spec)
    require(name not in sys.modules, "fresh_module_name")
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--freeze-sha256", required=True)
    p.add_argument("--publication", required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = {"schema": "hepta.omni.zero-weight-qualification.v1", "passed": False,
              "checkpoint_tensor_bytes_read": 0, "model_inference_calls": 0,
              "calls_to_stream_reader_or_installer": 0, "optimizer_updates": 0}
    events = (args.output / "events.jsonl").open("x", encoding="utf-8")
    neural_hook, dependency_report, counts = None, None, None
    io_failures, runtime_violations, ffmpeg_attempts = [], [], []
    found_ffmpeg = shutil.which("ffmpeg")
    ffmpeg_path = str(Path(found_ffmpeg).resolve()) if found_ffmpeg else None
    result["ffmpeg_binary_before"] = identity(ffmpeg_path) if ffmpeg_path else None
    def record(value):
        try:
            events.write(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")
            events.flush()
            os.fsync(events.fileno())
        except Exception:
            io_failures.append(traceback.format_exc())
            raise
    def forbidden(event, arguments):
        if event == "subprocess.Popen":
            executable, argv, cwd, env = arguments
            allowed = (len(ffmpeg_attempts) == 0 and list(argv) == ["ffmpeg", "-version"] and
                       executable == "ffmpeg" and cwd is None and env is None and
                       (str(Path(shutil.which("ffmpeg")).resolve()) if shutil.which("ffmpeg") else None) == ffmpeg_path)
            if allowed:
                ffmpeg_attempts.append({"metadata_only_argv": list(argv), "owned_by_outer_group": True})
                record({"event": "normal_funasr_ffmpeg_version_attempt", **ffmpeg_attempts[-1]})
                return  # The owned parent bounds this unmodified upstream check_output call.
        if event in ("socket.connect", "socket.connect_ex", "subprocess.Popen", "os.system",
                     "os.posix_spawn", "os.posix_spawnp", "os.exec"):
            runtime_violations.append(event)
            raise RuntimeError("zero_weight_scope_forbids_" + event)
    try:
        result["identity_before"] = verify(HERE, args.inputs, args.freeze_sha256)
        result["source_publication"] = args.publication
        index = read_json(args.inputs / "metadata" / "model.safetensors.index.json")["weight_map"]
        headers = read_json(args.inputs / "metadata" / "tensor_headers.json")
        require(set(index) == set(headers) and all(headers[k]["shard"] == index[k] for k in index),
                "fixed_index_header_key_shard_bijection")
        result["environment_before"] = environment()
        require(args.target.resolve().is_dir(), "private_target_exists")
        sys.path.insert(0, str(args.target.resolve()))
        sys.addaudithook(forbidden)
        from dependency_gate import required_imports, verify_imported_files
        modules, dependency_report = required_imports(args.target, read_json(HERE / "WHEELS.json"),
                                                       read_json(HERE / "BASE_RUNTIME.json")["base_versions"], record)
        result["dependencies"] = dependency_report
        torch = modules["torch"]
        expected_runtime = read_json(HERE / "BASE_RUNTIME.json")
        require(str(torch.__version__) == expected_runtime["base_versions"]["torch"] and
                str(modules["numpy"].__version__) == expected_runtime["base_versions"]["numpy"] and
                torch.version.cuda == expected_runtime["cuda"], "actual_imported_runtime_versions")
        result["actual_imported_runtime"] = {"torch": str(torch.__version__),
                    "numpy": str(modules["numpy"].__version__), "cuda": torch.version.cuda}
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        require(torch.cuda.is_available() and torch.cuda.device_count() == 1, "one_visible_cuda_device")
        require(torch.cuda.get_device_capability(0) == (7, 5), "t4_sm75")
        free, total = torch.cuda.mem_get_info(0)
        require(free >= 256 * 1024 * 1024, "zero_weight_gpu_capacity")
        result["cuda_before"] = {"name": torch.cuda.get_device_name(0), "free": free, "total": total,
                                "capability": list(torch.cuda.get_device_capability(0))}
        model_dir = args.inputs / "model_code"
        load_file("ndu_omni_zero_model", model_dir / "__init__.py", package=True)
        audio_module = importlib.import_module("ndu_omni_zero_model.modeling_sensevoice")
        dream = importlib.import_module("ndu_omni_zero_model.modeling_dream")
        config_module = importlib.import_module("ndu_omni_zero_model.configuration_dream")
        tokens = importlib.import_module("ndu_omni_zero_model.tokenization_dream")
        generation = importlib.import_module("ndu_omni_zero_model.generation_utils")
        frontend_class = modules["funasr.frontends.wav_frontend"].WavFrontend
        audio_classes = {"model": audio_module.SenseVoiceSmall,
            "encoder": audio_module.SenseVoiceEncoderSmall, "frontend": frontend_class,
            "tokenizer": modules["funasr.tokenizer.sentencepiece_tokenizer"].SentencepiecesTokenizer}
        counts = {"frontend_calls": 0, "neural_module_calls": 0}
        def module_guard(module, arguments):
            if type(module) is frontend_class:
                counts["frontend_calls"] += 1
            else:
                counts["neural_module_calls"] += 1
                raise RuntimeError("neural_forward_forbidden_in_zero_weight_qualification")
        neural_hook = torch.nn.modules.module.register_module_forward_pre_hook(module_guard)
        cfg = config_module.DreamConfig.from_dict(read_json(model_dir / "config.json"))
        cfg.ndu_audio_assets_dir = str((args.inputs / "assets" / "audio").resolve())
        helper = load_file("ndu_omni_zero_meta", args.inputs / "loader" / "meta_candidate.py")
        tokenizer, generation_config = helper.build_text_candidate(tokens.DreamTokenizer,
            generation.DreamGenerationConfig, args.inputs / "assets" / "text", cfg, record)
        tensors = read_json(args.inputs / "metadata" / "tensor_headers.json")
        model, quantizer, report = helper.build_meta_candidate(dream.DreamModel, cfg, audio_classes, tensors, record)
        schema = {name: {"shape": list(param.shape), "dtype": str(param.dtype),
                         "device": str(param.device), "parameter_class": type(param).__name__}
                  for name, param in model.named_parameters()}
        require(set(schema) == set(tensors) and len(schema) == 1260, "all_parameter_keys")
        require(all(x["device"] == "meta" for x in schema.values()), "all_parameters_still_meta")
        require(counts == {"frontend_calls": 1, "neural_module_calls": 0}, "exact_qualification_call_scope")
        require(report["nf4_matrix_count"] == 196 and report["audio_encoder_keys"] == 917 and
                report["audio_projector_keys"] == 4, "exact_meta_inventory")
        require(not runtime_violations, "no_network_or_undeclared_process_attempts")
        result["actual_fbank_backend"] = dependency_report["fbank_backend"]
        result["funasr_ffmpeg_available"] = modules["funasr.utils.load_utils"].use_ffmpeg
        write_json(args.output / "PARAMETER_SCHEMA.json", schema)
        result.update(meta_report=report, actual_module_calls=counts, passed=True)
        verify_imported_files(dependency_report)
    except BaseException as error:
        result.update(passed=False, error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc())
    finally:
        if neural_hook is not None:
            try:
                neural_hook.remove()
            except BaseException:
                result["passed"] = False
                result["hook_removal_error"] = traceback.format_exc()
        result["runtime_violations"] = runtime_violations
        result["ffmpeg_metadata_attempts"] = ffmpeg_attempts
        result["actual_module_calls"] = counts
        imported_funasr = sys.modules.get("funasr")
        try:
            result["funasr_import_errors_after"] = (imported_funasr.get_import_errors()
                                                       if imported_funasr is not None else None)
        except BaseException:
            result["passed"] = False
            result["funasr_error_inventory_failure"] = traceback.format_exc()
        try:
            result["identity_after"] = verify(HERE, args.inputs, args.freeze_sha256)
            require(result.get("identity_before") == result["identity_after"], "input_source_identity_changed")
            if dependency_report is not None:
                from dependency_gate import verify_imported_files
                verify_imported_files(dependency_report)
            result["environment_after"] = environment(require_capacity=False)
            if "environment_before" in result:
                require(result["environment_before"]["executable"] == result["environment_after"]["executable"],
                        "interpreter_identity_changed")
            result["ffmpeg_binary_after"] = identity(ffmpeg_path) if ffmpeg_path else None
            after_ffmpeg = shutil.which("ffmpeg")
            after_ffmpeg = str(Path(after_ffmpeg).resolve()) if after_ffmpeg else None
            require(after_ffmpeg == ffmpeg_path and
                    result["ffmpeg_binary_before"] == result["ffmpeg_binary_after"], "ffmpeg_identity_changed")
        except BaseException:
            result["passed"] = False
            result["after_error"] = traceback.format_exc()
        result["elapsed_main_seconds"] = time.monotonic() - started
        result["maximum_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        if io_failures:
            result["passed"] = False
        try:
            record({"event": "qualification_finished", "passed": result["passed"]})
        except BaseException:
            result["passed"] = False
            io_failures.append(traceback.format_exc())
        try:
            events.close()
        except BaseException:
            result["passed"] = False
            io_failures.append(traceback.format_exc())
        result["event_io_errors"] = io_failures
        if io_failures:
            result["passed"] = False
        result["actual_exit_code_is_external"] = True
        write_json(args.output / "RESULT.json", result)
        manifest(args.output)
    print(json.dumps({"passed": result["passed"], "neural_inference": False, "weight_bytes_read": 0}))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
