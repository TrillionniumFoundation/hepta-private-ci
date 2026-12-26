#!/usr/bin/env python3
"""Capture actual base/A/B boundaries once from the frozen 72-row eager head."""
import argparse
import ast
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import types

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


C = module("act2_cache_common", HERE / "COMMON.py")
need, pin = C.need, C.pin
R = module("act2_return_prefix", HERE / "RETURN_PREFIX.py")


def capture(p, output, result, prefix):
    raw = C.input_bytes(p)
    old = json.loads(raw["semantic_protocol"])
    baseline = json.loads(raw["baseline_result"])
    semantic = json.loads(raw["semantic_result"])
    need(baseline["status"] == "passed" and baseline["all_72_noop_word_equal"],
         "successful pinned original NOOP")
    need(semantic["passed"] and semantic["bytes_restored"] and semantic["semantics_restored"]
         and semantic["cleanup_confirmed"] and semantic["worker_termination_confirmed"],
         "successful original native patch/Torch rollback evidence")
    old_here = Path(p["inputs"]["semantic_head_source"]["path"]).parent
    old_helper = module("original_semantic_environment_only", p["inputs"]["semantic_head_source"]["path"])
    terminal = json.loads(C.read(old_here / "reference/NOOP_TERMINAL.json",
                                old["local_inputs"]["reference/NOOP_TERMINAL.json"]))
    need(terminal["job_id"] == old["baseline_job"] and terminal["state"] == "succeeded" and
         terminal["exit_code"] == 0 and terminal["terminal_publication_confirmed"], "original NOOP terminal")
    result["phase"] = "pinned_environment_inventory"
    result["environment"] = old_helper.verify_environment(old, old_here)
    sys.path[:0] = [old["paths"]["overlay"], old["paths"]["torch_package"], "/usr/lib/python3/dist-packages"]
    os.environ.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2",
        NUMEXPR_NUM_THREADS="2", MALLOC_ARENA_MAX="2", HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1", CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1")
    import_start = time.perf_counter()
    import torch
    import numpy
    reference = json.loads(raw["numeric_profile"])
    need(str(torch.__version__) == reference["torch"] == old["numeric"]["torch"], "original Torch")
    need(numpy.__version__ == old["numeric"]["numpy"] and sys.version == reference["python"], "numeric producer")
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float32)
    need(torch.set_flush_denormal(False), "gradual underflow")
    torch.backends.fp32_precision = "ieee"
    for name in ("matmul", "conv", "rnn"):
        getattr(torch.backends.mkldnn, name).fp32_precision = "ieee"
    observed = {"torch": str(torch.__version__), "python": sys.version,
        "intraop_threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
        "cpu_capability": torch.backends.cpu.get_cpu_capability(), "mkldnn_enabled": torch.backends.mkldnn.enabled,
        "mkldnn_deterministic": torch.backends.mkldnn.deterministic,
        "deterministic_algorithms_enabled": torch.are_deterministic_algorithms_enabled(),
        "autocast_cpu_enabled": torch.is_autocast_enabled("cpu"), "default_dtype": str(torch.get_default_dtype()),
        "generic_fp32_precision": torch.backends.fp32_precision}
    need(all(reference[key] == value for key, value in observed.items()), "original numeric configuration")
    result["numeric_profile"] = {**observed, "numpy": numpy.__version__}
    helpers = module("original_noop_capture_helpers", p["inputs"]["noop_source"]["path"])
    result["libm_identity"] = helpers.loaded_libm()
    need(result["libm_identity"] == baseline["libm_identity"], "original libm identity")
    result["import_and_numeric_setup_wall_seconds"] = time.perf_counter() - import_start
    result["phase"] = "actual_head_construction"
    source_root = Path(old["paths"]["noop_root"]) / "reference"
    package = types.ModuleType("frozen_cache_reference")
    package.__path__ = [str(source_root)]
    sys.modules[package.__name__] = package
    integrity = module(package.__name__ + ".integrity", source_root / "integrity.py")
    nodes = [node for node in ast.parse(raw["model_source"]).body
             if isinstance(node, ast.ClassDef) and node.name == "MaskedActionLinear"]
    need(len(nodes) == 1, "original class closure")
    original_linear = torch.nn.functional.linear
    active = {}
    counts = result["counts"]

    def raw_words(value):
        counts["tensor_serializations"] += 1
        return value.detach().contiguous().view(torch.uint8).numpy().tobytes()

    def words(value):
        need(value.dtype == torch.float32 and value.device.type == "cpu", "F32 CPU materialized value")
        return raw_words(value)

    def keep_return(label, answer):
        saved = prefix.retain(label,
            {"index": active.get("index"), "feature": pin(active.get("feature_raw", b"")),
             "parameter_words": before},
            answer, describe=lambda value: {"dtype": str(value.dtype),
                "device": str(value.device), "shape": list(value.shape),
                "strides": list(value.stride()), "byteorder": sys.byteorder,
                "layout": "logical contiguous CPU bytes, original strides recorded"},
            capture=raw_words)
        need(answer.dtype == torch.float32 and answer.device.type == "cpu",
             "F32 CPU materialized return after retention")
        return saved

    def delegated_linear(value, weight, bias=None):
        need(bias is None and "index" in active, "only captured adapter linear calls")
        if weight is head.A:
            label = "A"
            need(active["order"] == ["base"] and list(value.shape) == [1, 64], "actual base then A order")
            input_raw = words(value)
            need(input_raw == active["feature_raw"][:256], "actual A indexed input bytes")
            shape = [1, 1]
        elif weight is head.B:
            label = "B"
            need(active["order"] == ["base", "A"] and list(value.shape) == [1, 1], "actual A then B order")
            input_raw = words(value)
            need(input_raw == active["A"], "actual B consumes captured A bytes")
            shape = [1, 2]
        else:
            raise ValueError("unrecognized adapter weight identity")
        counts[label + "_linear_intents"] += 1
        answer = original_linear(value, weight, bias)
        counts[label + "_linear_returns"] += 1
        saved = keep_return(label, answer)
        need(list(answer.shape) == shape and bool(torch.isfinite(answer).all()), "finite materialized adapter output")
        active[label] = saved.raw
        active["order"].append(label)
        prefix.accept(saved)
        return answer

    scope = {"torch": torch, "nn": torch.nn, "F": types.SimpleNamespace(linear=delegated_linear),
             "ContractError": integrity.ContractError}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "original_MaskedActionLinear", "exec"), scope)
    adapter = raw["source_adapter"]
    size = struct.unpack_from("<Q", adapter)[0]
    need(size == 464 and len(adapter) == 9988, "fixed original adapter extent")
    header = json.loads(adapter[8:8 + size])
    params = {}
    for name, shape in (("A", [1, 64]), ("B", [2, 1])):
        item = header["model.act_head.2." + name]
        need(item["dtype"] == "F32" and item["shape"] == shape, "fixed adapter geometry")
        lo, hi = item["data_offsets"]
        params[name] = adapter[8 + size + lo:8 + size + hi]
        need(params[name] == raw[name], "original adapter bytes")
    need(adapter == raw["restored_adapter"] and adapter[8 + size:] == raw["inverse_actual_native_payload"],
         "actual inverse payload binds original complete adapter")
    need(raw["stage_adapter"][8 + size:] == raw["stage_actual_native_payload"], "actual stage payload binding")

    def tensor(data, shape):
        counts["tensor_frombuffer_calls"] += 1
        return torch.frombuffer(bytearray(data), dtype=torch.float32).reshape(shape)

    base = torch.nn.Linear(256, 2, dtype=torch.float32)
    with torch.no_grad():
        base.weight.copy_(tensor(raw["base_weight"], (2, 256)))
        base.bias.copy_(tensor(raw["base_bias"], (2,)))
    head = scope["MaskedActionLinear"](base)
    with torch.no_grad():
        head.A.copy_(tensor(params["A"], (1, 64)))
        head.B.copy_(tensor(params["B"], (2, 1)))
    head.eval().requires_grad_(False)
    need(head.col_index.tolist() == list(range(64)) and head.row_index.tolist() == [0, 1],
         "fixed original index support")
    before = {name: pin(words(value)) for name, value in head.named_parameters()}
    need(before == baseline["actual_parameter_words"], "actual head parameter words")

    def base_hook(_module, args, answer):
        counts["base_hook_returns"] += 1
        saved = keep_return("base", answer)
        need(active["order"] == [] and len(args) == 1 and list(answer.shape) == [1, 2], "single actual base return")
        active["base"] = saved.raw
        active["order"].append("base")
        prefix.accept(saved)

    handle = base.register_forward_hook(base_hook)
    buffers = {"BASE": [], "T": [], "B_PRODUCT": [], "LOGITS": []}
    traces = []
    forward_start = time.perf_counter()
    result["phase"] = "actual_72_head_capture"
    try:
        for index in range(72):
            feature = raw["features"][index * 1024:(index + 1) * 1024]
            active.clear()
            active.update(index=index, order=[], feature_raw=feature)
            x = tensor(feature, (1, 256))
            need(bool(torch.isfinite(x).all()), "finite fixed feature row")
            counts["head_intents"] += 1
            with torch.no_grad():
                logits = head(x)
            counts["head_returns"] += 1
            saved = keep_return("head", logits)
            need(active["order"] == ["base", "A", "B"] and list(logits.shape) == [1, 2] and
                 bool(torch.isfinite(logits).all()), "one actual eager base/A/B/head chain")
            actual = saved.raw
            need(active["base"] == raw["base_logits"][index * 8:(index + 1) * 8], "actual base bytes unchanged")
            need(actual == raw["baseline_logits"][index * 8:(index + 1) * 8] ==
                 raw["restored_actual_logits"][index * 8:(index + 1) * 8], "actual original/restored logits identity")
            prefix.accept(saved)
            for name, value in (("BASE", active["base"]), ("T", active["A"]),
                                ("B_PRODUCT", active["B"]), ("LOGITS", actual)):
                buffers[name].append(value)
            traces.append({"index": index, "order": [*active["order"], "head"],
                           "feature": pin(feature), "base": pin(active["base"]), "A_output": pin(active["A"]),
                           "B_input": pin(active["A"]), "B_output": pin(active["B"]), "logits": pin(actual)})
    finally:
        try:
            handle.remove()
        except BaseException as error:
            result["failures"].append({"phase": "capture_hook_cleanup", "type": type(error).__name__, "message": str(error)})
        scope["F"] = torch.nn.functional
        result["capture_hook_removed_and_local_F_restored"] = not result["failures"]
        result["global_torch_linear_unchanged"] = torch.nn.functional.linear is original_linear
    result["forward_capture_wall_seconds"] = time.perf_counter() - forward_start
    need(not result["failures"] and result["global_torch_linear_unchanged"], "capture binding cleanup")
    need({name: pin(words(value)) for name, value in head.named_parameters()} == before and
         head.col_index.tolist() == list(range(64)) and head.row_index.tolist() == [0, 1],
         "original parameters and support unchanged")
    for key in ("head_intents", "head_returns", "base_hook_returns",
                "A_linear_intents", "A_linear_returns", "B_linear_intents", "B_linear_returns"):
        need(counts[key] == 72, "exact actual capture count: " + key)
    identities = {}
    for name, parts in buffers.items():
        identities[name] = C.write(output / (name + ".private.f32le"), b"".join(parts))
    need(identities["BASE"] == pin(raw["base_logits"]) and
         identities["LOGITS"] == pin(raw["baseline_logits"]), "whole captured original byte identity")
    trace_identity = C.write(output / "CAPTURE_TRACE.private.json", {"rows": traces})
    dependencies = {name: pin(raw[name]) for name in
                    ("features", "base_weight", "base_bias", "A", "model_source", "numeric_profile")}
    function_key = {"schema": "hepta.actual-act2-fixed-base-A-cache-key.v1",
        "dependencies": dependencies, "capture_source": p["new_sources"]["CAPTURE.py"],
        "support": {"rows": 72, "feature_width": 256, "A_columns": list(range(64)), "B_rows": [0, 1]},
        "numeric_configuration": result["numeric_profile"], "libm_identity": result["libm_identity"],
        "actual_BASE": identities["BASE"], "actual_T": identities["T"],
        "materialization": ["actual_base_linear", "actual_A_linear", "actual_B_linear", "eager_tensor_add"],
        "B_is_function_dependency": False}
    result.update(outputs=identities, capture_trace=trace_identity, parameter_words=before,
        original_B_provenance=pin(raw["B"]), function_cache_key=function_key,
        function_cache_key_identity=pin(C.canonical(function_key)), complete_rows=72,
        total_actual_linear_returns_including_base=216, parameter_words_unchanged=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site and not any(key in sys.modules for key in ("torch", "numpy")),
         "fresh isolated capture interpreter")
    p, raw_protocol = C.protocol(HERE, args.protocol, args.protocol_sha256)
    os.umask(0o077)
    output = HERE / "capture_retention_q1"
    output.mkdir(mode=0o700, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    result = {"schema": "hepta.actual-act2-B-cache-capture.retention.v1", "status": "running",
        "protocol": pin(raw_protocol), "source": pin(C.read(Path(__file__))),
        "phase": "preflight", "failures": [], "already_exposed_rows": 72,
        "new_holdout": False, "production_adoption": False,
        "counts": {name: 0 for name in ("head_intents", "head_returns", "base_hook_returns",
            "A_linear_intents", "A_linear_returns", "B_linear_intents", "B_linear_returns",
            "tensor_serializations", "tensor_frombuffer_calls", "v2_inference", "full_encoder",
            "backward", "optimizer", "Core", "native", "owned_slot_invocations")}}
    prefix = None
    try:
        prefix = R.ReturnPrefix(output / "returned_prefix",
            {"protocol": pin(raw_protocol), "capture_source": result["source"]})
        result["sources_before"] = C.check_sources(HERE, p)
        result["inputs_before"] = C.check_inputs(p)
        result["resource_readback"] = C.resource_readback(p["capture_resources"], output)
        resource.setrlimit(resource.RLIMIT_CPU, (90, 91))
        resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        cpus = sorted(os.sched_getaffinity(0))
        need(len(cpus) >= 2, "original two-CPU availability")
        os.sched_setaffinity(0, set(cpus[:2]))
        result["actual_affinity"] = sorted(os.sched_getaffinity(0))
        temporary = output / "tmp"
        temporary.mkdir(mode=0o700)
        os.environ["TMPDIR"] = str(temporary)
        import tempfile
        need(Path(tempfile.gettempdir()) == temporary, "task-private capture temporary root")
        result["temporary_root"] = str(temporary)

        def expire(*_):
            raise TimeoutError("fixed 120s capture-body wall limit")

        def audit(event, _args):
            if event in ("socket.connect", "socket.connect_ex", "socket.bind", "socket.getaddrinfo",
                         "subprocess.Popen", "os.posix_spawn", "os.fork", "os.forkpty"):
                raise RuntimeError("CAPTURE_NETWORK_OR_CHILD_PROCESS_FORBIDDEN:" + event)

        signal.signal(signal.SIGALRM, expire)
        signal.alarm(p["capture_resources"]["main_alarm_seconds"])
        sys.addaudithook(audit)
        capture(p, output, result, prefix)
        result["sources_after"] = C.check_sources(HERE, p)
        result["inputs_after"] = C.check_inputs(p)
        need(result["sources_before"] == result["sources_after"] and
             result["inputs_before"] == result["inputs_after"] and
             C.read(args.protocol) == raw_protocol, "all original inputs and prepared sources unchanged")
        result["phase"] = "complete"
        result["status"] = "passed"
    except BaseException as error:
        result["status"] = "failed"
        result["failures"].append({"phase": result["phase"], "type": type(error).__name__,
                                   "message": str(error), "traceback": traceback.format_exc()})
    finally:
        signal.alarm(0)
        if prefix is not None:
            try:
                result["returned_prefix"] = prefix.finish(result["counts"],
                    {"status": result["status"], "phase": result["phase"], "failures": result["failures"]})
            except BaseException as error:
                result["status"] = "failed"
                result["failures"].append({"phase": "returned_prefix_finalize",
                    "type": type(error).__name__, "message": str(error)})
        result["wall_seconds_through_pre_result"] = time.perf_counter() - start
        result["coordinator_CPU_seconds"] = time.process_time() - cpu
        result["maxrss_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["artifact_bytes_before_result"] = C.artifact_bytes(output)
        if result["artifact_bytes_before_result"] > p["artifact_limit_bytes"]:
            result["status"] = "failed"
            result["failures"].append({"phase": "artifact_limit", "message": "bound exceeded; no evidence removed"})
        identity = R.write_exact(output / "RESULT.json", R.json_bytes(result), cap=1 << 20)
        print(json.dumps({"status": result["status"], "result": identity, "counts": result["counts"]}, sort_keys=True), flush=True)
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
