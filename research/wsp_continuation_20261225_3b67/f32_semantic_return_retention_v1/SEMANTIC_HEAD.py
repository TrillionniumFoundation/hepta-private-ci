#!/usr/bin/env python3
"""Evaluate one pinned adapter on the existing 72 ACT2 inputs; no training."""
import argparse
import ast
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import types

sys.dont_write_bytecode = True


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, expected, cap=512 * 1024):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded regular input")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable input")
    need(pin(raw) == expected, "input identity: " + str(path))
    return raw


def write(path, value):
    raw = value if isinstance(value, bytes) else (
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    need(len(raw) <= 512 * 1024, "bounded semantic artifact")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def verify_environment(p, here):
    """Reuse the successful original environment; check its inventory again."""
    start = time.perf_counter()
    binding = json.loads(read(here / "reference/NOOP_LAUNCH_BINDING.json",
                             p["local_inputs"]["reference/NOOP_LAUNCH_BINDING.json"]))
    original_launcher = Path(p["paths"]["noop_root"]) / "LAUNCH_FROZEN_NOOP.py"
    read(original_launcher, binding["launcher"])
    helper = module("original_environment_reader", original_launcher)
    root = Path(binding["environment_root"])
    terminal = json.loads(read(Path(p["paths"]["noop_root"]) / "ENV_TERMINAL.raw.json",
                               binding["terminal"]))
    need(terminal["job_id"] == binding["environment_job"] and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["terminal_publication_confirmed"]
         and terminal["output_durable"] and terminal["output_complete"]
         and not terminal["cancelled"] and not terminal["timed_out"], "qualified environment terminal")
    env_p = json.loads(read(root / "RESTORE_PROTOCOL.json", binding["environment_protocol"]))
    read(root / "RESTORE_SOURCE.py", binding["environment_source"])
    env_r = json.loads(read(root / "RESULT.json", binding["environment_result"]))
    need(env_r["status"] == "passed" and env_r["source"] == binding["environment_source"]
         and env_r["protocol"] == binding["environment_protocol"], "environment result identity")
    need(env_r["model_calls"] == env_r["tensor_operations"] == 0, "original environment-only scope")
    need((root / "torch").is_symlink() and os.readlink(root / "torch") ==
         env_p["reuse_torch"]["installation_root"], "bound original Torch alias")
    need(str(root / "overlay") == p["paths"]["overlay"] and
         str(root / "torch") == p["paths"]["torch_package"], "frozen environment paths")
    need(len(env_r["packages"]) == len(env_p["packages"]) == 10, "complete ten-package environment")
    count = total = 0
    for actual, wanted in zip(env_r["packages"], env_p["packages"]):
        need(actual["name"] == wanted["name"] and actual["version"] == wanted["version"],
             "original package identity")
        need(all(actual["download"][k] == wanted[k] for k in ("bytes", "sha256")), "wheel identity")
        inventory = json.loads(read(root / "inventories" / (wanted["name"] + ".json"),
                                    actual["inventory"], 4 * 1024 * 1024))
        need(len(inventory) == actual["extraction"]["files"], "inventory extent")
        prefix = root / ("torch" if wanted["name"] == "torch" else "overlay")
        seen = set()
        for entry in inventory:
            rel = PurePosixPath(entry["name"])
            need(not rel.is_absolute() and rel.parts and all(x not in ("..", ".") for x in rel.parts)
                 and "\\" not in entry["name"] and entry["name"] not in seen, "inventory path")
            seen.add(entry["name"])
            total += helper.installed_file(prefix.joinpath(*rel.parts), entry)
            count += 1
            need(total <= 2 * (1 << 30), "inventory total bound")
    return {"installed_files": count, "installed_bytes": total,
            "environment_result": binding["environment_result"],
            "wall_seconds": time.perf_counter() - start, "downloads": 0}


def diagnostic(rows):
    act = rows[32:]
    covered = [r for r in act if r["v2_ACT_probability"] is not None]
    def cost(row, action):
        return 0.5 if action == 1 else (0.0 if row["parent_correct"] else 3.0)
    return {"count": 40, "already_exposed": True, "PRICE32_used_as_ACT_labels": False,
            "raw_correct": sum(r["raw_correct"] for r in act),
            "raw_diagnostic_cost_mean": sum(cost(r, r["raw_action"]) for r in act) / 40,
            "recommendation_diagnostic_cost_mean": sum(cost(r, 0 if r["recommendation"] ==
                "RESEARCH_ONLY_ACT_CANDIDATE" else 1) for r in act) / 40,
            "v2_covered": len(covered), "v2_abstentions": 40 - len(covered),
            "v2_Brier_on_covered": sum((r["v2_ACT_probability"] - int(r["parent_correct"])) ** 2
                for r in covered) / len(covered) if covered else None,
            "v2_NLL_on_covered": sum(-math.log(r["v2_ACT_probability"] if r["parent_correct"] else
                1 - r["v2_ACT_probability"]) for r in covered) / len(covered) if covered else None,
            "cost_meaning": "ACT/ESCALATE diagnostic; not trading or NDU return"}


def evaluate(p, here, adapter_path, phase, output, result):
    retention_path = here / "RETURN_RETENTION.py"
    read(retention_path, p["new_sources"]["RETURN_RETENTION.py"])
    retention = module("frozen_semantic_return_retention", retention_path)
    inputs = p["semantic_inputs"]
    raw = {name: read(Path(item["path"]), {k: item[k] for k in ("bytes", "sha256")})
           for name, item in inputs.items()}
    baseline = json.loads(raw["baseline_result"])
    need(baseline["status"] == "passed" and baseline["all_72_noop_word_equal"], "successful original NOOP")
    terminal = json.loads(read(here / "reference/NOOP_TERMINAL.json",
                               p["local_inputs"]["reference/NOOP_TERMINAL.json"]))
    need(terminal["job_id"] == p["baseline_job"] and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["terminal_publication_confirmed"], "baseline terminal")
    candidate_meta = json.loads(raw["candidate_manifest"])
    need(candidate_meta["candidate_id"] == p["candidate_id"], "original candidate metadata")
    profile = candidate_meta["action_training_profile"]
    need(profile["profile_id"] == p["action_profile_id"], "original action profile")
    need(profile["action_optimizer_admitted"] is p["action_optimizer_admitted"], "frozen training-support state")
    adapter = read(adapter_path, p["expected_adapters"][phase], 16384)
    size = struct.unpack_from("<Q", adapter)[0]
    need(size == 464 and len(adapter) == 9988, "fixed adapter extent")
    header = json.loads(adapter[8:8 + size])
    parameters = {}
    for name, shape in (("A", [1, 64]), ("B", [2, 1])):
        item = header["model.act_head.2." + name]
        need(item["dtype"] == "F32" and item["shape"] == shape, "fixed ACT adapter geometry")
        lo, hi = item["data_offsets"]
        parameters[name] = adapter[8 + size + lo:8 + size + hi]
    need(parameters["A"] == raw["A"] and parameters["B"] ==
         (bytes(8) if phase == "stage" else raw["B"]), "fixed two-word control")
    result["environment"] = verify_environment(p, here)
    sys.path[:0] = [p["paths"]["overlay"], p["paths"]["torch_package"], "/usr/lib/python3/dist-packages"]
    os.environ.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2",
        NUMEXPR_NUM_THREADS="2", MALLOC_ARENA_MAX="2", HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1", CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1")
    before_import = time.perf_counter()
    import torch
    import numpy
    reference = json.loads(raw["numeric_profile"])
    need(str(torch.__version__) == reference["torch"] == p["numeric"]["torch"], "original Torch")
    need(numpy.__version__ == p["numeric"]["numpy"] and sys.version == reference["python"], "numeric producer")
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
    need(all(reference[k] == v for k, v in observed.items()), "original numeric configuration")
    result["numeric_profile"] = {**observed, "numpy": numpy.__version__}
    original_helpers = module("original_noop_observation_helpers", Path(p["paths"]["noop_root"]) / "NOOP_SOURCE.py")
    result["libm_identity"] = original_helpers.loaded_libm()
    need(result["libm_identity"] == baseline["libm_identity"], "original libm identity")
    result["import_and_numeric_setup_wall_seconds"] = time.perf_counter() - before_import
    source_root = Path(p["paths"]["noop_root"]) / "reference"
    package = types.ModuleType("frozen_semantic_reference")
    package.__path__ = [str(source_root)]
    sys.modules[package.__name__] = package
    integrity = module(package.__name__ + ".integrity", source_root / "integrity.py")
    inference = module(package.__name__ + ".resident_action_v2_research", source_root / "resident_action_v2_research.py")
    nodes = [n for n in ast.parse(raw["model_source"]).body if isinstance(n, ast.ClassDef)
             and n.name == "MaskedActionLinear"]
    need(len(nodes) == 1, "original class closure")
    scope = {"torch": torch, "nn": torch.nn, "F": torch.nn.functional, "ContractError": integrity.ContractError}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "original_MaskedActionLinear", "exec"), scope)
    base = torch.nn.Linear(256, 2, dtype=torch.float32)
    def tensor(data, shape):
        return torch.frombuffer(bytearray(data), dtype=torch.float32).reshape(shape)
    with torch.no_grad():
        base.weight.copy_(tensor(raw["base_weight"], (2, 256)))
        base.bias.copy_(tensor(raw["base_bias"], (2,)))
    head = scope["MaskedActionLinear"](base)
    with torch.no_grad():
        head.A.copy_(tensor(parameters["A"], (1, 64)))
        head.B.copy_(tensor(parameters["B"], (2, 1)))
    head.eval().requires_grad_(False)
    def words(value):
        need(value.dtype == torch.float32 and value.device.type == "cpu", "original F32 CPU")
        return value.detach().contiguous().view(torch.uint8).numpy().tobytes()
    before = {name: pin(words(value)) for name, value in head.named_parameters()}
    expected_words = dict(baseline["actual_parameter_words"])
    expected_words["B"] = pin(parameters["B"])
    need(before == expected_words, "actual head parameter words")
    labels = json.loads(raw["labels"])
    need(labels["schema"] == "original72-frozen-labels-v1" and
         labels["capture_manifest_sha256"] == p["label_binding"]["capture_manifest_sha256"] and
         labels["original_index_sha256"] == p["label_binding"]["original_index_sha256"], "original label binding")
    need([r["index"] for r in labels["rows"]] == list(range(72)) and
         all(r["role"] == ("PRICE" if i < 32 else "ACT") for i, r in enumerate(labels["rows"])), "fixed label axis")
    need(sum(r["parent_correct"] is True for r in labels["rows"][32:]) == 20 and
         sum(r["parent_correct"] is False for r in labels["rows"][32:]) == 20, "original label balance")
    base_captures = []
    def hook(_module, _args, value):
        result["counts"]["base_hook_returns"] += 1
        base_captures.append(words(value))
    def capture_return(value):
        metadata = {"shape": list(value.shape), "dtype": str(value.dtype),
                    "device": str(value.device), "layout": str(value.layout),
                    "strides": list(value.stride()), "byteorder": sys.byteorder,
                    "element_order": "logical_contiguous",
                    "base_hook_count": len(base_captures)}
        raw_words = value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
        return {"raw": raw_words, "metadata": metadata}
    prefix = retention.ReturnPrefix(output / "head_return_prefix",
        {"phase": phase, "semantic_source": pin(Path(__file__).read_bytes()),
         "retention_source": pin(retention_path.read_bytes()), "adapter": pin(adapter),
         "feature_corpus": pin(raw["features"]), "numeric_profile": pin(raw["numeric_profile"]),
         "parameter_words": before})
    result["head_return_prefix"] = prefix.summary()
    handle = base.register_forward_hook(hook)
    returned, observations, rows = [], [], []
    forward_start = time.perf_counter()
    try:
        for index in range(72):
            x = tensor(raw["features"][index * 1024:(index + 1) * 1024], (1, 256))
            need(bool(torch.isfinite(x).all()), "finite original feature")
            base_captures.clear()
            input_identity = {"index": index, "byte_offset": index * 1024, "byte_length": 1024,
                              "feature_slice": pin(raw["features"][index * 1024:(index + 1) * 1024])}
            def call_head():
                result["counts"]["head_intents"] += 1
                value = head(x)
                result["counts"]["head_returned"] += 1
                return value
            with torch.no_grad():
                logits = prefix.call(index, input_identity, call_head, capture_return)
            need(len(base_captures) == 1 and list(logits.shape) == [1, 2] and
                 bool(torch.isfinite(logits).all()), "single finite actual head result")
            actual = words(logits)
            expected = raw["baseline_logits"][index * 8:(index + 1) * 8]
            original_base = raw["base_logits"][index * 8:(index + 1) * 8]
            need(base_captures[0] == original_base, "base hook changed")
            if phase == "stage":
                need(actual == original_base, "actual zero-B control must equal original base branch")
            returned.append(actual)
            rows.append({"index": index, "role": "PRICE_KEEP" if index < 32 else "ACT_EXPOSED",
                         "actual_logits": pin(actual), "reference_logits": pin(expected),
                         "byte_equal": actual == expected,
                         "word_mismatches": sum(actual[j:j + 4] != expected[j:j + 4] for j in (0, 4))})
            report = inference.v2_action_inference(logits, profile)
            result["counts"]["versioned_inference_calls"] += 1
            item = {"index": index, "role": rows[-1]["role"], "raw_action": int(logits.argmax(-1).item()),
                    "v2_ACT_probability": report["action_correct_probs"][0] if report["action_correct_probs"] is not None else None,
                    "recommendation": report["recommendations"][0], "inference_report": report}
            if index >= 32:
                correct = labels["rows"][index]["parent_correct"]
                item.update(parent_correct=correct, target=int(not correct), raw_correct=item["raw_action"] == int(not correct))
            observations.append(item)
    finally:
        result["head_return_prefix"] = prefix.summary()
        handle.remove()
    result["forward_and_inference_wall_seconds"] = time.perf_counter() - forward_start
    need({n: pin(words(v)) for n, v in head.named_parameters()} == before, "head parameters changed during evaluation")
    metrics = diagnostic(observations)
    old_metrics = baseline["diagnostic_ACT40"]
    gates = {"PRICE32_ACT2_logits_byte_preserved": all(r["byte_equal"] for r in rows[:32]),
             "ACT40_raw_correct_not_lower": metrics["raw_correct"] >= old_metrics["raw_correct"],
             "ACT40_recommendation_cost_not_higher": metrics["recommendation_diagnostic_cost_mean"] <= old_metrics["recommendation_diagnostic_cost_mean"],
             "ACT40_coverage_not_lower": metrics["v2_covered"] >= old_metrics["v2_covered"]}
    result.update(rows=rows, v2_observations=observations, diagnostic_ACT40=metrics,
                  baseline_diagnostic_ACT40=old_metrics, gates=gates,
                  decision="ACCEPT" if all(gates.values()) else "REJECT", parameter_words=before,
                  parameter_words_unchanged_during_evaluation=True, evaluated_adapter=pin(adapter),
                  restored_logits_equal=all(r["byte_equal"] for r in rows),
                  restored_v2_equal=observations == baseline["v2_observations"])
    result["logits_artifact"] = write(output / "ACT2_LOGITS.private.f32le", b"".join(returned))
    if phase == "stage":
        need(result["decision"] == "REJECT" and not gates["PRICE32_ACT2_logits_byte_preserved"], "predeclared failure control was not rejected")
    else:
        need(result["restored_logits_equal"] and result["restored_v2_equal"] and result["decision"] == "ACCEPT", "restored semantic identity")
    need(result["counts"]["head_returned"] == result["counts"]["base_hook_returns"] ==
         result["counts"]["versioned_inference_calls"] == 72, "fixed semantic call counts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--phase", choices=("stage", "restored"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    need(sys.flags.isolated and sys.flags.no_site, "isolated semantic interpreter")
    need(not any(k in sys.modules for k in ("torch", "numpy")), "no earlier numeric imports")
    os.umask(0o077)
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    raw = args.protocol.read_bytes()
    p = json.loads(raw)
    need(p["status"] == "frozen_not_run" and p["schema"] == "hepta.f32-semantic-rollback-protocol.v1", "frozen semantic protocol")
    temporary_root = Path(p["paths"]["temporary_root"])
    need(os.environ.get("TMPDIR") == str(temporary_root) and
         temporary_root == Path(p["operation_root"]) / "tmp" and
         temporary_root.resolve(strict=True) == temporary_root and
         temporary_root.stat().st_uid == os.getuid() and
         temporary_root.stat().st_mode & 0o777 == 0o700,
         "bound private semantic temporary directory")
    read(Path(__file__), p["new_sources"]["SEMANTIC_HEAD.py"])
    need(args.adapter.resolve(strict=True) == Path(p["operation_root"]) / (args.phase + ".private.safetensors"), "bound semantic input path")
    need(args.output.resolve() == Path(p["operation_root"]) / (args.phase + "_evaluation"), "bound semantic output path")
    for name, expected in p["local_inputs"].items():
        read(here / name, expected)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 91))
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cpus = sorted(os.sched_getaffinity(0))
    need(len(cpus) >= 2, "original two-thread CPU availability")
    os.sched_setaffinity(0, set(cpus[:2]))
    def expire(*_):
        raise TimeoutError("fixed semantic wall budget")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(120)
    def audit(event, _args):
        if event in ("socket.connect", "socket.connect_ex", "socket.bind", "socket.getaddrinfo",
                     "subprocess.Popen", "os.posix_spawn", "os.fork", "os.forkpty"):
            raise RuntimeError("SEMANTIC_NETWORK_OR_CHILD_PROCESS_FORBIDDEN:" + event)
    sys.addaudithook(audit)
    start, cpu = time.perf_counter(), time.process_time()
    result = {"schema": "hepta.cached-act2-semantic-evaluation.v1", "status": "running",
              "phase": args.phase, "protocol": pin(raw), "source": pin(Path(__file__).read_bytes()),
              "temporary_root": str(temporary_root),
              "counts": {"head_intents": 0, "head_returned": 0, "base_hook_returns": 0,
                         "versioned_inference_calls": 0, "full_encoder": 0, "backward": 0, "optimizer": 0, "broker": 0},
              "all_rows_previously_exposed": True, "holdout_claim": False, "live_model_mutated": False}
    try:
        evaluate(p, here, args.adapter, args.phase, args.output, result)
        result["status"] = "passed"
    except BaseException as error:
        result.update(status="failed", error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    signal.alarm(0)
    result.update(wall_seconds=time.perf_counter() - start, cpu_seconds=time.process_time() - cpu,
                  max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    receipt = write(args.output / "RESULT.json", result)
    print(json.dumps({"status": result["status"], "phase": args.phase, "result": receipt,
                      "decision": result.get("decision"), "counts": result["counts"]}, sort_keys=True), flush=True)
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
