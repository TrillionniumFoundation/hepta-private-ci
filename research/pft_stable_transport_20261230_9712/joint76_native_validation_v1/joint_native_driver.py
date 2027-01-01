"""Native validation of one already stored joint candidate; no construction."""
import argparse
import encodings.cp437
import io
import os
from pathlib import Path
import resource
import sys
import time
import zipfile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import joint_native_inputs as I


def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(b, hard)
    resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
    return list(resource.getrlimit(kind))


def limits():
    out = {"CPU": lower(resource.RLIMIT_CPU, 450, 460),
           "AS": lower(resource.RLIMIT_AS, 8 << 30, 8 << 30),
           "FSIZE": lower(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20),
           "CORE": lower(resource.RLIMIT_CORE, 0, 0),
           "NOFILE": lower(resource.RLIMIT_NOFILE, 128, 128)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    I.require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "ACTUAL_AFFINITY_NICE")
    return {"rlimits": out, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "AS_is_not_RSS_limit": True}


def install_guard(source, paths, out, result):
    cache = out / "empty_hf_cache"
    cache.mkdir(mode=0o700, exist_ok=False)
    os.environ.update(HF_HOME=str(cache), HF_HUB_CACHE=str(cache / "hub"), HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", CUDA_VISIBLE_DEVICES="")
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    inputs = set(paths.values())
    weights = {paths[k] for k in ("model", "capsule_data", "candidate_rows")}
    counts = {"network_attempts": 0, "process_attempts": 0,
              "unexpected_weight_attempts": 0, "input_write_attempts": 0,
              "allowed_weight_read_open_events": 0}

    def audit(event, args):
        if event in ("socket.connect", "socket.connect_ex", "socket.getaddrinfo", "socket.bind"):
            counts["network_attempts"] += 1
            raise RuntimeError("OFFLINE_NETWORK_FORBIDDEN")
        if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.posix_spawnp",
                     "os.fork", "os.forkpty") or event.startswith("os.exec"):
            counts["process_attempts"] += 1
            raise RuntimeError("OFFLINE_CHILD_PROCESS_FORBIDDEN")
        if event == "open" and args and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 and type(args[2]) is int else 0
            writing = (isinstance(mode, str) and any(x in mode for x in ("w", "a", "+", "x"))) or \
                      bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing and (path in inputs or path == source or source in path.parents):
                counts["input_write_attempts"] += 1
                raise RuntimeError("BOUND_INPUT_WRITE_FORBIDDEN")
            if path.suffix.lower() in (".safetensors", ".bin", ".pt", ".pth"):
                if path not in weights:
                    counts["unexpected_weight_attempts"] += 1
                    raise RuntimeError("UNEXPECTED_WEIGHT_PATH")
                if writing:
                    counts["input_write_attempts"] += 1
                    raise RuntimeError("BOUND_WEIGHT_WRITE_FORBIDDEN")
                counts["allowed_weight_read_open_events"] += 1
    sys.addaudithook(audit)
    result["offline_guard"] = {"installed": True, "counts": counts,
        "scope": "Python audit events and fixed reviewed code; not native-library or OS isolation"}
    return counts


def prepare_arrays(np, raw, cap, old, records, views, result):
    a = {}
    for name in ("target_hidden", "protect_hidden", "parent_rows", "protect_native_edited"):
        I.bump(result["setup_counts"], "raw_f32_views_attempted")
        shape = tuple(cap["arrays"][name]["shape"])
        value = np.frombuffer(views[name], dtype="<f4").reshape(shape)
        I.bump(result["setup_counts"], "raw_f32_views_returned")
        I.require(value.dtype == np.float32 and np.isfinite(value).all(), "FINITE_OLD_F32_VIEW")
        a[name] = value
    I.bump(result["setup_counts"], "raw_f32_views_attempted")
    a["candidate"] = np.frombuffer(raw["candidate_rows"], dtype="<f4").reshape((3, 128))
    I.bump(result["setup_counts"], "raw_f32_views_returned")
    I.require(a["candidate"].dtype == np.float32 and np.isfinite(a["candidate"]).all(), "FINITE_STORED_ROWS")
    body = raw["parent_new32_npz"]
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        infos = z.infolist()
        I.require(len(infos) == 3 and {x.filename for x in infos} ==
                  {"call_ids.npy", "hidden.npy", "logits.npy"}, "PARENT_NPZ_ROSTER")
        I.require(all(x.compress_type == zipfile.ZIP_STORED and not x.flag_bits & 1 and
                      x.file_size <= 6456106 and not x.extra for x in infos), "PARENT_NPZ_LAYOUT")
    I.bump(result["setup_counts"], "prior_npz_opens_attempted")
    with np.load(io.BytesIO(body), allow_pickle=False, max_header_size=256) as z:
        I.bump(result["setup_counts"], "prior_npz_opens_returned")
        I.require(set(z.files) == {"call_ids", "hidden", "logits"}, "PARENT_ARRAY_ROSTER")
        parent = {}
        for name in ("call_ids", "hidden", "logits"):
            I.bump(result["setup_counts"], "prior_npz_arrays_attempted")
            value = z[name]
            I.bump(result["setup_counts"], "prior_npz_arrays_returned")
            I.require({"shape": list(value.shape), "dtype": str(value.dtype),
                       **I.identity(value.tobytes(order="C"))} ==
                      old["native_stage_artifacts"]["parent_new32"]["arrays"][name], "PARENT_ARRAY_IDENTITY")
            I.require(value.flags.c_contiguous and np.isfinite(value).all(), "FINITE_PARENT_ARRAY")
            parent[name] = value
    I.bump(result["setup_counts"], "prior_npz_decodes_completed")
    I.require(parent["call_ids"].tolist() == [x["call_id"] for x in records], "PARENT_CALL_IDS")
    for i, rec in enumerate(records):
        I.require(I.identity(parent["hidden"][i].tobytes())["sha256"] == rec["hidden_sha256"] and
                  I.identity(parent["logits"][i].tobytes())["sha256"] == rec["logits_sha256"],
                  "PARENT_ROW_RECORD_HASH")
    for name, metas in (("target_hidden", cap["target_prefixes"]),
                        ("protect_hidden", cap["protected_prefixes"])):
        for row, meta in zip(a[name], metas):
            I.require(I.identity(row.tobytes())["sha256"] == meta["hidden_sha256"], "OLD_HIDDEN_ROW_PIN")
    a["new_parent"] = parent
    return a


def validate_candidate(args, result):
    source, out = SOURCE, Path(args.out).resolve()
    I.require(out != source and source not in out.parents, "OUTPUT_MUST_BE_OUTSIDE_SOURCE")
    freeze = protocol = paths = manifest_pin = before_state = model = head = parent_head = evaluator = None
    modules, module_before = [], {}
    try:
        result["stage"] = "source_and_input_metadata"
        freeze = I.read_freeze(source, args.freeze_sha256, result["io"])
        result["source_before"] = I.verify_sources(source, freeze, result["io"])
        protocol, paths, raw, manifest_pin = I.load_inputs(
            source, Path(args.inputs).resolve(), args.inputs_sha256, freeze, result)
        I.require(all(p != out and out not in p.parents for p in paths.values()), "INPUT_OUTPUT_OVERLAP")
        cap, old, new, parent_records, views = I.admit_metadata(protocol, raw, freeze["files"])
        result["input_manifest_identity"] = manifest_pin
        result["candidate_input_identity"] = protocol["inputs"]["candidate_rows"]
        result["input_role"] = {"old32": "development_protection", "new32": "exposed_development_protection",
                              "fresh_holdout": False, "teacher_positions": 120,
                              "old_protection_positions": 210, "exposed_protection_positions": 230}
        install_guard(source, paths, out, result)
        result["stage"] = "official_import_and_identity"
        sys.path.insert(0, str(source / "reuse/science"))
        import greedy_io
        import greedy_loader_compat
        import kl_io
        import numpy as np
        import torch
        from safetensors.torch import load_file
        from transformers import GPTNeoXForCausalLM, GPTNeoXConfig, GPTNeoXTokenizerFast
        import kl_metrics
        import kl_native
        modules = [(greedy_io, "greedy_io.py"), (greedy_loader_compat, "greedy_loader_compat.py"),
                   (kl_io, "kl_io.py"), (kl_metrics, "kl_metrics.py"), (kl_native, "kl_native.py")]
        module_before = greedy_io.source_module_bindings(source / "reuse/science", modules)
        for name, digest in module_before.items():
            I.require(freeze["files"]["reuse/science/" + name]["sha256"] == digest, "IMPORTED_SOURCE_PIN")
        result["module_before"] = module_before
        result["software"] = greedy_io.software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
        software = I.parse(I.read_bound(source / "reuse/data/SOFTWARE_LOCK.json",
                          freeze["files"]["reuse/data/SOFTWARE_LOCK.json"], result["io"]))
        I.require(I.encoded(result["software"]) == I.encoded(software) and sys.byteorder == "little",
                  "EXACT_OFFICIAL_RUNTIME")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        I.require(torch.get_num_threads() == torch.get_num_interop_threads() == 1, "TORCH_THREADS")
        result["stage"] = "existing_arrays_before_model"
        arrays = prepare_arrays(np, raw, cap, old, parent_records, views, result)
        result["stage"] = "single_model_load"
        loads = result["load_counts"]
        loads["config_attempted"] += 1
        cfg = I.parse(I.read_bound(source / "reuse/config.json",
                                  freeze["files"]["reuse/config.json"], result["io"]))
        config = GPTNeoXConfig.from_dict(cfg)
        loads["config_completed"] += 1
        I.require(config.hidden_size == 128 and config.vocab_size == 50304 and
                  config.tie_word_embeddings is False, "OFFICIAL_CONFIG")
        config._attn_implementation = "eager"
        torch.manual_seed(0)
        loads["model_init_attempted"] += 1
        model = GPTNeoXForCausalLM(config)
        loads["model_init_completed"] += 1
        loads["model_to_f32_cpu_attempted"] += 1
        model = model.to(device="cpu", dtype=torch.float32)
        loads["model_to_f32_cpu_completed"] += 1
        loads["safetensors_load_attempted"] += 1
        checkpoint = load_file(str(paths["model"]), device="cpu")
        loads["safetensors_load_completed"] += 1
        head_key, schema_head = greedy_loader_compat.load_checkpoint_strict(
            model, checkpoint, torch.Tensor, greedy_loader_compat.POLICY, out, result, loads)
        del checkpoint
        model.eval()
        model.requires_grad_(False)
        head, embed = model.get_output_embeddings(), model.get_input_embeddings()
        I.require(head is schema_head and head is model.lm_head and head.bias is None and
                  tuple(head.weight.shape) == (50304, 128) and
                  head.weight.untyped_storage().data_ptr() != embed.weight.untyped_storage().data_ptr(),
                  "ACTUAL_UNTIED_HEAD")
        I.require(all(p.dtype == torch.float32 and p.device.type == "cpu" for p in model.parameters()) and
                  not any(m.training for m in model.modules()), "F32_CPU_EVAL")
        parent_head = head.weight.detach().cpu().contiguous().numpy().copy()
        I.require(kl_io.array_sha(parent_head) == protocol["provenance"]["parent_head_sha256"] and
                  np.array_equal(parent_head[list(I.ROWS)].view(np.uint32),
                                 arrays["parent_rows"].view(np.uint32)), "PARENT_HEAD_AND_ROWS")

        def state(label):
            rec = {"label": label, "attempted": 1, "completed": 0}
            result["parameter_state_observations"].append(rec)
            value = kl_native.parameter_state(model)
            rec.update(completed=1, fields=len(value),
                       raw_memory_bytes_hashed=sum(v["bytes"] for v in value.values()))
            return value

        before_state = state("parent_before_candidate")
        I.require(before_state == cap["parent_parameter_state"], "FULL_PARENT_76")
        result["parent_parameter_state"] = before_state
        result["stage"] = "install_preexisting_joint_rows"
        result["candidate_install_attempted"] += 1
        with torch.no_grad():
            head.weight.index_copy_(0, torch.tensor(I.ROWS, dtype=torch.long),
                                    torch.from_numpy(arrays["candidate"].copy()))
        result["candidate_install_completed"] += 1
        expected = parent_head.copy()
        expected[list(I.ROWS)] = arrays["candidate"]
        installed = state("joint_after_install")
        I.require(installed[head_key] == kl_io.array_record(expected) and
                  all(installed[k] == v for k, v in before_state.items() if k != head_key),
                  "ONLY_BOUND_THREE_ROWS_CHANGED")
        result["installed_parameter_state"] = installed
        evaluator = kl_native.NativeEvaluator(model, torch, np, out, 680, result["io"])

        def call(ids, stage, label, target=None, expected_h=None):
            I.require(stage in I.STAGES and evaluator.attempted < 88 and
                      evaluator.positions + len(ids) <= 680 and
                      evaluator.stage_counts[stage]["attempted"] < I.STAGES[stage], "JOINT_CALL_CAP")
            return evaluator.call(ids, stage, label, target, expected_h)

        result["stage"] = "joint_teacher"
        for i, row in enumerate(cap["target_prefixes"]):
            x = call(row["input_ids"], "kl_teacher", row["id"], row["target_id"], arrays["target_hidden"][i])
            I.require(I.identity(kl_io.outside_bytes(x["logits"]))["sha256"] == row["outside_sha256"],
                      "TEACHER_NONEDITED_LOGITS_CHANGED")
            result["teacher"].append({"id": row["id"], "call_id": x["call_id"],
                                      "outside_equal": True, **x["record"]["metrics"]})
        evaluator.flush("kl_teacher")
        result["stage"] = "joint_old_development_protection"
        for i, row in enumerate(cap["protected_prefixes"]):
            x = call(row["input_ids"], "kl_protect", row["id"], expected_h=arrays["protect_hidden"][i])
            result["old32_protection"].append({"id": row["id"], "call_id": x["call_id"],
                **kl_metrics.cached_retention(row, arrays["protect_native_edited"][i], x["logits"])})
        evaluator.flush("kl_protect")
        result["stage"] = "joint_exposed_development_protection"
        parent = arrays["new_parent"]
        for i, row in enumerate(new):
            x = call(row["input_ids"], "kl_new32", row["id"], expected_h=parent["hidden"][i])
            result["exposed32_protection"].append({"id": row["id"], "call_id": x["call_id"],
                "parent_call_id": parent_records[i]["call_id"],
                **kl_metrics.measured_retention(parent["logits"][i], x["logits"])})
        evaluator.flush("kl_new32")
        result["stage"] = "joint_recursive_greedy"
        cached = {tuple(r["input_ids"]): arrays["target_hidden"][i]
                  for i, r in enumerate(cap["target_prefixes"])}
        for row in cap["targets"]:
            def predict(ids, step, wanted):
                return call(ids, "kl_free", row["id"] + "_step_" + str(step), wanted, cached.get(tuple(ids)))
            decoded = kl_native.greedy_decode(predict, row["prompt_ids"], row["target_ids"], 0)
            result["free"].append({"id": row["id"], **decoded})
        evaluator.flush("kl_free")
        expected_calls = dict(I.STAGES)
        expected_calls["kl_free"] = sum(x["forward_calls"] for x in result["free"])
        for stage, number in expected_calls.items():
            I.require(all(evaluator.stage_counts[stage][k] == number for k in
                          ("attempted", "returned", "invocations", "validated")), "JOINT_STAGE_COVERAGE")
        I.require(all(evaluator.stage_counts[s]["attempted"] == 0 for s in ("parent_new32", "v3_new32")),
                  "OLD_STAGE_REPLAY")
        I.require(state("joint_after_all_forwards") == installed, "FORWARD_CHANGED_PARAMETERS")
        result["scientific_gates"] = {
            "teacher12_margin_at_least_one": all(r["margin_at_least_one"] for r in result["teacher"]),
            "old32_protection": all(r["passed"] for r in result["old32_protection"]),
            "exposed32_development_protection": all(r["passed"] for r in result["exposed32_protection"]),
            "four_recursive_sequences_including_eos": all(r["exact_sequence_including_eos"] and
                r["stopped_on_eos"] and all(s["margin_at_least_one"] for s in r["steps"]) for r in result["free"])}
        result["scientific_gates_passed"] = all(result["scientific_gates"].values())
        result["all_stages_completed"] = True
    finally:
        if evaluator is not None:
            try:
                evaluator.close()
            except Exception as e:
                result["cleanup_errors"].append({"stage": "capture", "type": type(e).__name__, "message": str(e)})
            result["legacy_evaluator_counts"] = evaluator.counts()
            result["legacy_processed_token_positions_semantics"] = "reserved before the model call; use forward_counts for invocation/return/validation scopes"
            result["native_capture_cleanup_details"] = list(evaluator.cleanup_errors)
            records = evaluator.records
            result["forward_records"], result["stage_artifacts"] = records, evaluator.artifacts
            result["forward_counts"] = {"attempted": evaluator.attempted, "invoked": evaluator.invocations,
                "returned": evaluator.completed, "native_schema_validated": evaluator.validated,
                "reserved_input_positions": evaluator.positions,
                "invoked_input_positions": sum(r["input_length"] for r in records if r["invocation_attempted"]),
                "returned_input_positions": sum(r["input_length"] for r in records if r["returned"]),
                "validated_input_positions": sum(r["input_length"] for r in records if r["validated"]),
                "scope": "invoked positions are submitted input lengths, not a hardware operation counter"}
        if head is not None and parent_head is not None:
            result["parent_restore_attempted"] += 1
            try:
                with torch.no_grad():
                    head.weight.copy_(torch.from_numpy(parent_head))
                result["parent_restore_completed"] += 1
                observation = {"label": "parent_after_restore", "attempted": 1, "completed": 0}
                result["parameter_state_observations"].append(observation)
                restored = kl_native.parameter_state(model)
                observation.update(completed=1, fields=len(restored),
                    raw_memory_bytes_hashed=sum(v["bytes"] for v in restored.values()))
                result["restored_parent_state"] = restored
                result["parent_restored_bitwise"] = before_state is not None and restored == before_state
                I.require(result["parent_restored_bitwise"], "PARENT_RESTORE")
            except Exception as e:
                result["cleanup_errors"].append({"stage": "restore", "type": type(e).__name__, "message": str(e)})
        if freeze is not None:
            try:
                result["source_after"] = I.verify_sources(source, freeze, result["io"])
                I.require(result["source_after"] == result["source_before"], "SOURCE_AFTER")
                I.read_freeze(source, args.freeze_sha256, result["io"])
                if modules:
                    result["module_after"] = greedy_io.source_module_bindings(source / "reuse/science", modules)
                    I.require(result["module_after"] == module_before, "MODULE_AFTER")
                    I.require(greedy_io.software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
                              == result["software"], "SOFTWARE_AFTER")
            except Exception as e:
                result["cleanup_errors"].append({"stage": "source_after", "type": type(e).__name__, "message": str(e)})
        if paths is not None:
            try:
                result["input_after"] = {name: I.identity(I.read_bound(paths[name], pin, result["io"]))
                                         for name, pin in protocol["inputs"].items()}
                I.require(result["input_after"] == result["input_before"], "INPUT_AFTER")
                I.read_bound(Path(args.inputs).resolve(), manifest_pin, result["io"], 65536)
            except Exception as e:
                result["cleanup_errors"].append({"stage": "input_after", "type": type(e).__name__, "message": str(e)})


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "out", "freeze-sha256", "inputs-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    out = Path(args.out).resolve()
    result = {"schema": "pft.joint76.native-result.v1", "stage": "entry", "completed": False,
        "all_stages_completed": False, "scientific_gates_passed": False, "io": {}, "setup_counts": {},
        "cleanup_errors": [], "source_freeze_sha256": args.freeze_sha256,
        "load_counts": {n: 0 for n in ("config_attempted", "config_completed",
            "model_init_attempted", "model_init_completed", "model_to_f32_cpu_attempted",
            "model_to_f32_cpu_completed", "safetensors_load_attempted", "safetensors_load_completed",
            "strict_state_load_attempted", "strict_state_load_completed")},
        "candidate_install_attempted": 0, "candidate_install_completed": 0,
        "parent_restore_attempted": 0, "parent_restore_completed": 0, "parent_restored_bitwise": False,
        "teacher": [], "old32_protection": [], "exposed32_protection": [], "free": [],
        "parameter_state_observations": [], "forward_records": [], "forward_counts": {
            "attempted": 0, "invoked": 0, "returned": 0, "native_schema_validated": 0,
            "reserved_input_positions": 0, "invoked_input_positions": 0,
            "returned_input_positions": 0, "validated_input_positions": 0},
        "tokenizer_operations": 0, "candidate_constructions": 0, "new_rounding_calls": 0,
        "solver_calls": 0, "optimizer_or_backprop_calls": 0, "old_model_forward_replays": 0,
        "automatic_retry": False, "general_knowledge_or_fresh_holdout_claim": False,
        "scope": "one preexisting joint F32 candidate; 12 targets, 64 exposed development protections, four greedy chains"}
    os.umask(0o077)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        result["limits"] = limits()
        I.require(sys.platform.startswith("linux") and sys.flags.isolated == 1 and
                  sys.dont_write_bytecode, "RUNTIME_FLAGS")
        I.write_bound(out / "PROCESS_LIMITS.json", result["limits"], result["io"], 16384)
        validate_candidate(args, result)
        I.require(result["all_stages_completed"] and not result["cleanup_errors"] and
                  result["parent_restored_bitwise"], "COMPLETE_AFTER_CLEANUP")
        guard = result["offline_guard"]["counts"]
        I.require(all(guard[k] == 0 for k in ("network_attempts", "process_attempts",
                  "unexpected_weight_attempts", "input_write_attempts")), "GUARD_REJECTIONS")
        result["completed"] = True
    except BaseException as error:
        import traceback
        message = str(error).encode("utf-8", "backslashreplace")
        stack = "".join(traceback.format_exception(error)).encode("utf-8", "backslashreplace")
        result["failure"] = {"type": type(error).__name__, "stage": result["stage"],
            "message_identity": I.identity(message), "traceback_identity": I.identity(stack)}
        detail = {**result["failure"], "message": message[:32768].decode("utf-8", "replace"),
                  "traceback": stack[:65536].decode("utf-8", "replace"),
                  "truncated": len(message) > 32768 or len(stack) > 65536}
        try:
            result["failure_record"] = I.write_bound(out / "EXCEPTION.private.json", detail, result["io"], 262144)
        except BaseException as e:
            result["failure_record_error_type"] = type(e).__name__
            sys.stderr.write(I.encoded(detail).decode())
    result["status"] = ("completed_passed" if result["completed"] and result["scientific_gates_passed"]
        else "completed_with_failed_scientific_gates" if result["completed"] else "execution_failed")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["cost_before_receipt"] = {"wall_seconds": time.monotonic() - started,
        "self_cpu_seconds": time.process_time() - cpu, "cpu_user_seconds": usage.ru_utime,
        "cpu_system_seconds": usage.ru_stime, "peak_rss_kib": usage.ru_maxrss,
        "scope": "inside complete outer wait4 child; excludes final result serialization/stdout/exit"}
    try:
        pin = I.write_bound(out / "JOINT_NATIVE_RESULTS.json", result, result["io"], 1048576)
        print(I.encoded({"status": result["status"], "completed": result["completed"],
            "scientific_gates_passed": result["scientific_gates_passed"],
            "forward_counts": result["forward_counts"], "result": pin}).decode(), flush=True)
    except BaseException as e:
        sys.stderr.write(I.encoded({"result_write_failed": type(e).__name__,
                                  "partial_result": result}).decode())
        return 1
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
