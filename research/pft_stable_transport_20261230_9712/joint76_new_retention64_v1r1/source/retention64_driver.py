"""One fixed 64-prefix parent/candidate experiment. No construction or old replay."""
import argparse
import encodings.cp437
import os
from pathlib import Path
import resource
import sys
import time

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import retention64_inputs as I
import retention64_tokens as T


def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(b, hard)
    resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
    return list(resource.getrlimit(kind))


def limits():
    value = {"CPU": lower(resource.RLIMIT_CPU, 450, 460),
             "AS": lower(resource.RLIMIT_AS, 8 << 30, 8 << 30),
             "FSIZE": lower(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20),
             "CORE": lower(resource.RLIMIT_CORE, 0, 0),
             "NOFILE": lower(resource.RLIMIT_NOFILE, 128, 128)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15-os.nice(0))
    I.require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "CPU_AFFINITY_NICE")
    return {"rlimits": value, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "AS_is_not_RSS_limit": True}


def guard(source, paths, out, result):
    cache = out/"empty_hf_cache"
    cache.mkdir(mode=0o700, exist_ok=False)
    os.environ.update(HF_HOME=str(cache), HF_HUB_CACHE=str(cache/"hub"), HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", CUDA_VISIBLE_DEVICES="",
        TOKENIZERS_PARALLELISM="false")
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
        os.environ[name] = "1"
    inputs = set(paths.values())
    weight_paths = {paths["model"], paths["candidate_rows"]}
    counts = {"network_attempts": 0, "process_attempts": 0, "input_write_attempts": 0,
              "unexpected_weight_attempts": 0, "allowed_weight_read_open_events": 0}
    result["offline_guard"] = {"installed": False, "counts": counts,
        "scope": "Python audit events and reviewed same-process code; not OS/native-library isolation"}
    def hook(event, args):
        if event in ("socket.connect", "socket.connect_ex", "socket.getaddrinfo", "socket.bind"):
            counts["network_attempts"] += 1
            raise RuntimeError("OFFLINE_NETWORK_FORBIDDEN")
        if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.posix_spawnp",
                     "os.fork", "os.forkpty") or event.startswith("os.exec"):
            counts["process_attempts"] += 1
            raise RuntimeError("OFFLINE_PROCESS_FORBIDDEN")
        if event == "open" and args and isinstance(args[0], (str, bytes)):
            p = Path(os.fsdecode(args[0])).resolve()
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 and type(args[2]) is int else 0
            writing = (isinstance(mode, str) and any(c in mode for c in ("w", "a", "+", "x"))) or bool(
                flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing and (p in inputs or p == source or source in p.parents):
                counts["input_write_attempts"] += 1
                raise RuntimeError("BOUND_INPUT_OR_SOURCE_WRITE")
            if p.suffix.lower() in (".safetensors", ".bin", ".pt", ".pth"):
                if p not in weight_paths:
                    counts["unexpected_weight_attempts"] += 1
                    raise RuntimeError("UNEXPECTED_WEIGHT_PATH")
                if writing:
                    counts["input_write_attempts"] += 1
                    raise RuntimeError("BOUND_WEIGHT_WRITE")
                counts["allowed_weight_read_open_events"] += 1
    sys.addaudithook(hook)
    result["offline_guard"]["installed"] = True


def refresh_counts(result, captures):
    records = []
    totals = {"attempted": 0, "invoked": 0, "returned": 0, "native_schema_validated": 0,
              "reserved_input_positions": 0, "invoked_input_positions": 0,
              "returned_input_positions": 0, "validated_input_positions": 0}
    for item in captures:
        ev = item["evaluator"]
        totals["attempted"] += ev.attempted
        totals["invoked"] += ev.invocations
        totals["returned"] += ev.completed
        totals["native_schema_validated"] += ev.validated
        totals["reserved_input_positions"] += ev.positions
        for r in ev.records:
            records.append({"capture": item["spec"]["name"], "role": item["spec"]["role"],
                            "global_call_id": len(records)+1, **r})
            for key, condition in (("invoked_input_positions", "invocation_attempted"),
                                   ("returned_input_positions", "returned"),
                                   ("validated_input_positions", "validated")):
                if r[condition]:
                    totals[key] += r["input_length"]
        item["record"]["legacy_counts"] = ev.counts()
        item["record"]["records"] = list(ev.records)
        item["record"]["artifacts"] = dict(ev.artifacts)
        item["record"]["cleanup_errors"] = list(ev.cleanup_errors)
    result["forward_records"] = records
    result["forward_counts"] = totals


def perform(args, result):
    out = Path(args.out).resolve()
    freeze = protocol = paths = context = model = head = parent_head = before_state = None
    modules, new_modules, module_before, captures = [], [], {}, []
    try:
        result["stage"] = "metadata_admission"
        protocol, freeze, paths, retained, fixture, exposure, context = I.load_contract(
            SOURCE, Path(args.inputs).resolve(), args.inputs_sha256, args.freeze_sha256, result)
        I.require(out != SOURCE and SOURCE not in out.parents and
                  all(p != out and out not in p.parents for p in paths.values()), "OUTPUT_OVERLAP")
        result["candidate_identity"] = I.ASSETS["candidate_rows"]
        result["provenance"] = {"fixture": I.DATA["data/NEW_RETENTION64_PROMPTS_V1.json"],
            "prior_exposure": I.DATA["data/PRIOR_EXPOSURE_V1.json"],
            "model_context": I.DATA["data/MODEL_CONTEXT_V1.json"],
            "new_outputs_observed_before_fixture_freeze": False,
            "known_previous_candidate_results": True, "data_blind": False,
            "iid_or_population_generalization": False}
        guard(SOURCE, paths, out, result)
        result["stage"] = "official_import_identity"
        sys.path.insert(0, str(SOURCE/"reuse/science"))
        import greedy_io
        import greedy_loader_compat
        import kl_io
        import kl_native
        import kl_metrics
        import numpy as np
        import torch
        from safetensors.torch import load_file
        from transformers import GPTNeoXForCausalLM, GPTNeoXConfig, GPTNeoXTokenizerFast
        import retention64_metrics as M
        modules = [(greedy_io, "greedy_io.py"), (greedy_loader_compat, "greedy_loader_compat.py"),
                   (kl_io, "kl_io.py"), (kl_native, "kl_native.py"), (kl_metrics, "kl_metrics.py")]
        module_before = greedy_io.source_module_bindings(SOURCE/"reuse/science", modules)
        I.require(all(freeze["files"]["reuse/science/"+k]["sha256"] == v for k,v in module_before.items()),
                  "EXACT_REUSED_MODULES")
        result["module_before"] = module_before
        new_modules = [(I,"retention64_inputs.py"),(T,"retention64_tokens.py"),(M,"retention64_metrics.py")]
        result["new_module_before"] = greedy_io.source_module_bindings(SOURCE,new_modules)
        I.require(all(freeze["files"][k]["sha256"]==v for k,v in result["new_module_before"].items()),
                  "EXACT_NEW_MODULES")
        result["software"] = greedy_io.software_identity(GPTNeoXForCausalLM, GPTNeoXTokenizerFast, GPTNeoXConfig)
        software = I.parse(I.read_bound(SOURCE/"reuse/data/SOFTWARE_LOCK.json",
                          freeze["files"]["reuse/data/SOFTWARE_LOCK.json"], result["io"]))
        I.require(result["software"] == software == context["software"] and sys.byteorder == "little",
                  "EXACT_OFFICIAL_RUNTIME")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        I.require(torch.get_num_threads() == torch.get_num_interop_threads() == 1, "ONE_TORCH_THREAD")
        result["stage"] = "single_tokenize_and_exposure_screen"
        frozen = T.tokenize_and_screen(paths, retained["tokenizer_config"], fixture, exposure,
                                       GPTNeoXTokenizerFast, result, out)
        prefixes, S = frozen["prefixes"], frozen["S"]
        result["stage"] = "preexisting_candidate_view"
        result["candidate_views_attempted"] += 1
        candidate = np.frombuffer(retained["candidate_rows"], dtype="<f4").reshape((3,128))
        result["candidate_views_returned"] += 1
        I.require(candidate.dtype == np.float32 and np.isfinite(candidate).all(), "FINITE_FROZEN_ROWS")
        result["candidate_views_validated"] += 1
        result["stage"] = "single_model_load"
        loads = result["load_counts"]
        loads["config_attempted"] += 1
        cfg = I.parse(I.read_bound(SOURCE/"reuse/config.json", freeze["files"]["reuse/config.json"], result["io"]))
        config = GPTNeoXConfig.from_dict(cfg)
        loads["config_completed"] += 1
        I.require(config.hidden_size == 128 and config.vocab_size == 50304 and
                  config.tie_word_embeddings is False, "FIXED_CONFIG")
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
                  tuple(head.weight.shape) == (50304,128) and
                  head.weight.untyped_storage().data_ptr() != embed.weight.untyped_storage().data_ptr(),
                  "UNTIED_BIAS_FREE_HEAD")
        I.require(all(p.dtype == torch.float32 and p.device.type == "cpu" for p in model.parameters()) and
                  not any(m.training for m in model.modules()), "F32_CPU_EVAL")
        parent_head = head.weight.detach().cpu().contiguous().numpy().copy()
        I.require(kl_io.array_sha(parent_head) ==
                  "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6", "PARENT_HEAD_SHA")

        def state(label):
            rec = {"label": label, "attempted": 1, "completed": 0}
            result["parameter_state_observations"].append(rec)
            value = kl_native.parameter_state(model)
            rec.update(completed=1, fields=len(value),
                       raw_memory_bytes_hashed=sum(v["bytes"] for v in value.values()))
            return value

        before_state = state("parent_before_new_inputs")
        I.require(before_state == context["parent_parameter_state"], "FULL_PARENT_76")
        result["parent_parameter_state"] = before_state
        root = out/"captures"
        root.mkdir(mode=0o700, exist_ok=False)
        parent = []

        def capture(spec, paired=None):
            folder = root/spec["name"]
            folder.mkdir(mode=0o700, exist_ok=False)
            rec = {"spec": dict(spec), "constructor_attempted": 1, "constructor_returned": 0,
                   "close_attempted": 0, "close_returned": 0, "legacy_counts": {}, "records": [],
                   "artifacts": {}, "cleanup_errors": []}
            result["captures"].append(rec)
            evaluator = kl_native.NativeEvaluator(model, torch, np, folder, 1024, result["io"])
            rec["constructor_returned"] = 1
            item = {"spec": spec, "record": rec, "evaluator": evaluator}
            captures.append(item)
            output = []
            try:
                for local in range(32):
                    index = spec["start"] + local
                    row = prefixes[index]
                    refresh_counts(result, captures)
                    fc = result["forward_counts"]
                    I.require(fc["attempted"] < 128 and
                              fc["reserved_input_positions"]+len(row["input_ids"]) <= 4096 and
                              evaluator.attempted < 32, "NEW_FIXED_CALL_CAP")
                    expected = None if paired is None else paired[index]["hidden"]
                    value = evaluator.call(row["input_ids"], spec["legacy_tag"], row["id"],
                                           expected_h=expected)
                    output.append(value)
                    if paired is not None:
                        result["measurement_records"].append({"id": row["id"], "category": row["category"],
                            "input_ids": row["input_ids"], "capture": spec["name"],
                            "candidate_local_call_id": value["call_id"],
                            "parent_capture": "parent_a" if index < 32 else "parent_b",
                            "parent_local_call_id": paired[index]["call_id"],
                            "hidden_bitwise_equal": value["record"]["hidden_bitwise_equal"],
                            "parent_logits_sha256": paired[index]["record"]["logits_sha256"],
                            "candidate_logits_sha256": value["record"]["logits_sha256"],
                            **M.measure_pair(paired[index]["logits"], value["logits"], result["metric_work"])})
                evaluator.flush(spec["legacy_tag"])
                I.require(all(evaluator.stage_counts[spec["legacy_tag"]][key] == 32 for key in
                              ("attempted","returned","invocations","validated")) and
                          all(value["attempted"] == 0 for stage,value in evaluator.stage_counts.items()
                              if stage != spec["legacy_tag"]), "CAPTURE_COMPLETE")
                I.require(set(evaluator.artifacts) == {spec["legacy_tag"]}, "ONE_CAPTURE_ARTIFACT")
            finally:
                rec["close_attempted"] += 1
                try:
                    evaluator.close()
                    rec["close_returned"] += 1
                except BaseException as error:
                    result["cleanup_errors"].append({"stage": "capture_close:"+spec["name"],
                        "type": type(error).__name__, "message": str(error)[:1024]})
                refresh_counts(result, captures)
            I.require(rec["close_returned"] == 1 and not rec["cleanup_errors"], "CAPTURE_CLEANUP")
            return output

        for spec in protocol["captures"][:2]:
            result["stage"] = spec["name"]
            parent.extend(capture(spec))
        I.require(len(parent) == 64 and state("parent_after_new_inputs") == before_state, "PARENT_UNCHANGED")
        result["stage"] = "single_existing_candidate_install"
        result["candidate_install_attempted"] += 1
        with torch.no_grad():
            head.weight.index_copy_(0, torch.tensor(I.ROWS, dtype=torch.long), torch.from_numpy(candidate.copy()))
        result["candidate_install_completed"] += 1
        expected = parent_head.copy()
        expected[list(I.ROWS)] = candidate
        installed = state("candidate_installed")
        I.require(installed == context["installed_candidate_parameter_state"] and
                  installed[head_key] == kl_io.array_record(expected) and
                  all(installed[k] == v for k,v in before_state.items() if k != head_key),
                  "EXACT_EXISTING_CANDIDATE_ONLY_THREE_ROWS")
        result["installed_candidate_parameter_state"] = installed
        del expected
        for spec in protocol["captures"][2:]:
            result["stage"] = spec["name"]
            capture(spec, parent)
        I.require(state("candidate_after_new_inputs") == installed, "CANDIDATE_UNCHANGED")
        refresh_counts(result, captures)
        fc = result["forward_counts"]
        I.require(all(fc[k] == 128 for k in ("attempted","invoked","returned","native_schema_validated")) and
                  all(fc[k] == 2*S for k in ("reserved_input_positions","invoked_input_positions",
                      "returned_input_positions","validated_input_positions")), "COMPLETE_FORWARD_COVERAGE")
        mw = result["metric_work"]
        I.require(mw["pairs_attempted"] == mw["pairs_validated"] == 64 and
                  all(mw[k] == 64 for k in ("exact_native_pairs_attempted","exact_native_pairs_returned",
                      "exact_native_pairs_validated","KL_sum_batches_attempted","KL_sum_batches_returned",
                      "KL_sum_batches_validated")) and
                  all(mw[k] == 128 for k in ("exp_batches_attempted","exp_batches_returned",
                      "exp_batches_validated","normalization_sums_attempted","normalization_sums_returned",
                      "normalization_sums_validated","scalar_logs_attempted","scalar_logs_returned",
                      "scalar_logs_validated")) and mw["exp_arguments_submitted"] == mw["exp_arguments_returned"] ==
                  128*50304, "COMPLETE_METRIC_COUNTS")
        result["aggregate"] = M.aggregate(result["measurement_records"])
        result["retention_gate_passed"] = result["aggregate"]["all_retention"]
        result["all_measurements_completed"] = True
    finally:
        refresh_counts(result, captures)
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
                result["restored_parent_parameter_state"] = restored
                result["parent_restored_bitwise"] = before_state is not None and restored == before_state
                I.require(result["parent_restored_bitwise"], "FULL_PARENT_RESTORE")
            except BaseException as error:
                result["cleanup_errors"].append({"stage":"parent_restore","type":type(error).__name__,
                                                "message":str(error)[:1024]})
        if freeze is not None:
            try:
                result["source_after"] = I.verify_sources(SOURCE, freeze, result["io"])
                I.require(result["source_after"] == result["source_before"], "SOURCE_AFTER")
                I.read_freeze(SOURCE, args.freeze_sha256, result["io"])
                if modules:
                    result["module_after"] = greedy_io.source_module_bindings(SOURCE/"reuse/science", modules)
                    I.require(result["module_after"] == module_before, "IMPORTED_MODULE_AFTER")
                    result["new_module_after"] = greedy_io.source_module_bindings(SOURCE,new_modules)
                    I.require(result["new_module_after"]==result["new_module_before"],"NEW_MODULE_AFTER")
                    I.require(greedy_io.software_identity(GPTNeoXForCausalLM,GPTNeoXTokenizerFast,GPTNeoXConfig)
                              == result["software"], "OFFICIAL_SOFTWARE_AFTER")
            except BaseException as error:
                result["cleanup_errors"].append({"stage":"source_after","type":type(error).__name__,
                                                "message":str(error)[:1024]})
        if paths is not None:
            for name,pin in I.ASSETS.items():
                try:
                    result["input_after"][name] = I.identity(I.read_bound(paths[name],pin,result["io"]))
                except BaseException as error:
                    result["cleanup_errors"].append({"stage":"input_after:"+name,
                        "type":type(error).__name__,"message":str(error)[:1024]})
            try:
                I.require(result["input_after"] == result["input_before"], "ASSET_AFTER")
                I.read_bound(Path(args.inputs).resolve(),result["input_paths_identity"],result["io"],65536)
            except BaseException as error:
                result["cleanup_errors"].append({"stage":"input_paths_after","type":type(error).__name__,
                                                "message":str(error)[:1024]})


def main():
    parser = argparse.ArgumentParser()
    for key in ("inputs","inputs-sha256","freeze-sha256","out"):
        parser.add_argument("--"+key, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    out = Path(args.out).resolve()
    result = {"schema":"pft.joint76.retention64.result.v1","stage":"entry","completed":False,
        "all_measurements_completed":False,"retention_gate_passed":False,"cleanup_errors":[],
        "source_freeze_sha256":args.freeze_sha256,"io":{},"input_after":{},
        "load_counts":{n:0 for n in ("config_attempted","config_completed","model_init_attempted",
            "model_init_completed","model_to_f32_cpu_attempted","model_to_f32_cpu_completed",
            "safetensors_load_attempted","safetensors_load_completed","strict_state_load_attempted",
            "strict_state_load_completed")},
        "tokenizer_counts":{n:0 for n in ("init_attempted","init_returned","init_validated",
            "encode_attempted","encode_returned","encode_validated","decode_attempted",
            "decode_returned","decode_validated")},
        "metric_work":{n:0 for n in ("pairs_attempted","pairs_validated","exact_native_pairs_attempted",
            "exact_native_pairs_returned","exact_native_pairs_validated","exp_batches_attempted",
            "exp_batches_returned","exp_batches_validated","exp_arguments_submitted",
            "exp_arguments_returned","underflowed_exp_arguments","normalization_sums_attempted",
            "normalization_sums_returned","normalization_sums_validated","scalar_logs_attempted",
            "scalar_logs_returned","scalar_logs_validated","KL_sum_batches_attempted",
            "KL_sum_batches_returned","KL_sum_batches_validated")},
        "candidate_views_attempted":0,"candidate_views_returned":0,"candidate_views_validated":0,
        "candidate_install_attempted":0,"candidate_install_completed":0,"parent_restore_attempted":0,
        "parent_restore_completed":0,"parent_restored_bitwise":False,"captures":[],
        "measurement_records":[],"parameter_state_observations":[],"forward_records":[],
        "forward_counts":{"attempted":0,"invoked":0,"returned":0,"native_schema_validated":0,
            "reserved_input_positions":0,"invoked_input_positions":0,"returned_input_positions":0,
            "validated_input_positions":0},"automatic_retry":False,
        "candidate_constructions":0,"new_RNE":0,"weight_solve":0,"optimizer_or_backprop":0,
        "old_forward_replay":0,"old_NPZ_decode":0,"free_generation":0,
        "scope":"64 fixed new prefixes, paired full native outputs, finite measured retention; no population claim"}
    os.umask(0o077)
    owned = False
    try:
        I.require(sys.platform.startswith("linux") and sys.flags.isolated == 1 and
                  sys.dont_write_bytecode, "ISOLATED_LINUX_RUNTIME")
        I.require(out != SOURCE and SOURCE not in out.parents, "OUTPUT_OUTSIDE_SOURCE")
        result["limits"] = limits()
        out.mkdir(mode=0o700, parents=False, exist_ok=False)
        owned = True
        I.write_bound(out/"PROCESS_LIMITS.json",result["limits"],result["io"],16384)
        perform(args,result)
        I.require(result["all_measurements_completed"] and result["parent_restored_bitwise"] and
                  not result["cleanup_errors"], "COMPLETE_AFTER_CLEANUP")
        I.require(len(result["parameter_state_observations"]) == 5 and
                  all(r["completed"] == 1 and r["fields"] == 76 for r in result["parameter_state_observations"]),
                  "FIVE_COMPLETE_STATE_SNAPSHOTS")
        guard_counts = result["offline_guard"]["counts"]
        I.require(all(guard_counts[k] == 0 for k in ("network_attempts","process_attempts",
                  "input_write_attempts","unexpected_weight_attempts")), "OFFLINE_GUARD_REJECTIONS")
        result["completed"] = True
    except BaseException as error:
        import traceback
        message = str(error).encode("utf-8","backslashreplace")
        stack = "".join(traceback.format_exception(error)).encode("utf-8","backslashreplace")
        result["failure"] = {"type":type(error).__name__,"stage":result["stage"],
                            "message_identity":I.identity(message),"traceback_identity":I.identity(stack)}
        detail = {**result["failure"],"message":message[:32768].decode("utf-8","replace"),
            "traceback":stack[:65536].decode("utf-8","replace"),
            "truncated":len(message)>32768 or len(stack)>65536}
        try:
            I.require(owned,"OUTPUT_NOT_OWNED")
            result["failure_record"] = I.write_bound(out/"EXCEPTION.private.json",detail,result["io"],262144)
        except BaseException as write_error:
            result["failure_record_error"] = type(write_error).__name__
            raw = I.encoded(detail)
            if len(raw) <= 262144:
                sys.stderr.write(raw.decode())
                sys.stderr.flush()
    result["status"] = ("completed_passed" if result["completed"] and result["retention_gate_passed"] else
                        "completed_negative" if result["completed"] else "failed")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["cost_before_result"] = {"wall_seconds":time.monotonic()-started,
        "body_cpu_seconds":time.process_time()-cpu,"cpu_user_seconds":usage.ru_utime,
        "cpu_system_seconds":usage.ru_stime,"peak_rss_kib":usage.ru_maxrss,
        "scope":"inside outer wait4 child; excludes final serialization/write/stdout/exit"}
    try:
        I.require(owned,"OUTPUT_NOT_OWNED")
        pin = I.write_bound(out/"RETENTION64_RESULTS.json",result,result["io"],1048576)
        output = I.encoded({"schema":result["schema"],"status":result["status"],
            "completed":result["completed"],"retention_gate_passed":result["retention_gate_passed"],
            "forward_counts":result["forward_counts"],"tokenizer_counts":result["tokenizer_counts"],
            "result_identity":pin})
        I.require(len(output)<=65536,"CHILD_STDOUT_CAP")
        sys.stdout.write(output.decode())
        sys.stdout.flush()
    except BaseException as error:
        fallback = I.encoded({"schema":result["schema"],"status":"failed_result_publication",
            "completed":False,"publication_error":type(error).__name__,
            "partial_result_identity":I.identity(I.encoded(result)),
            "forward_counts":result["forward_counts"],"cleanup_errors":result["cleanup_errors"][:16],
            "complete_result_available_on_stderr":False})
        I.require(len(fallback)<=65536,"FAILURE_STDERR_CAP")
        sys.stderr.write(fallback.decode())
        sys.stderr.flush()
        return 1
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
