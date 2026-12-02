"""One fixed train-only resource qualification for the disclosed Qwen reconstruction.

This is a new 8 GiB hardware profile. It does not alter or execute the original
15 GB scientific main, select weights, decode predictions, or read test items.
"""
import argparse
import ast
import gc
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import sys
import textwrap
import time
import types

START, CPU_START = time.monotonic(), time.process_time()
OUT = None
OWNED = False
TORCH = None
MODULE = None
PHASE = "preflight"
COUNTS = {"forward_requested": 0, "forward_completed": 0,
          "backward_requested": 0, "backward_completed": 0,
          "optimizer_requested": 0, "optimizer_completed": 0}
ORIGINAL_SHA = "daf62c26b7289d7bfed8c27ba04284b72bc2b8abc38a6fb7fcaf082a97362792"
PROFILE = "desktop-rtx4060-f32-512prefix-5632m-v1"
CUDA_CAP = 5632 << 20


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pin(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "regular pinned file")
    h, n = hashlib.sha256(), 0
    with path.open("rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
            n += len(b)
    return {"bytes": n, "sha256": h.hexdigest()}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def append(value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()
    with (OUT / "PROGRESS.jsonl").open("ab") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def budget():
    require(time.monotonic() - START < 300, "qualification cooperative budget")


def costs():
    value = {"wall_seconds": time.monotonic() - START,
             "CPU_seconds": time.process_time() - CPU_START,
             "RSS_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             "counts": dict(COUNTS), "model_selected": False,
             "decoded_predictions": 0, "test_items_read": 0,
             "external_editor_calls": 0}
    if TORCH is not None and TORCH.cuda.is_initialized():
        value.update(cuda_peak_allocated=TORCH.cuda.max_memory_allocated(0),
                     cuda_peak_reserved=TORCH.cuda.max_memory_reserved(0),
                     cuda_allocated=TORCH.cuda.memory_allocated(0),
                     cuda_reserved=TORCH.cuda.memory_reserved(0))
    if MODULE is not None:
        value["original_hook_counts"] = dict(MODULE.COUNTS)
    return value


def stage(name):
    global PHASE
    PHASE = name
    budget()
    append({"phase": name, "cost": costs()})


def main(args):
    global OUT, OWNED, TORCH, MODULE
    raw = Path(args.contract).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.contract_sha256, "contract bytes")
    contract = json.loads(raw)
    require(contract["schema"] == "hepta.icl.desktop-memory-qualification.v1"
            and contract["execution_authorized"] is True
            and contract["profile"] == PROFILE, "qualification authorization")
    require(pin(__file__) == contract["source"], "qualification source")
    OUT = Path(contract["output_root"])
    OUT.mkdir()
    OWNED = True
    save("EXECUTION_CONTRACT.json", contract)
    for target, source in (("EXECUTION_CONTRACT.original.json", raw),
                           ("EXECUTED_SOURCE.py", Path(__file__).read_bytes())):
        with (OUT / target).open("xb") as f:
            f.write(source)
            f.flush()
            os.fsync(f.fileno())
    inputs = {name: Path(item["path"]) for name, item in contract["inputs"].items()}
    require(set(inputs) == {"original_study", "train_only", "transformers_source_pins"}, "closed metadata inputs")
    for name, item in contract["inputs"].items():
        require(pin(item["path"]) == item["pin"], "input " + name)
    require(pin(inputs["original_study"])["sha256"] == ORIGINAL_SHA, "original scientific source")
    train_data = json.loads(inputs["train_only"].read_text())
    require(set(train_data) == {"task", "original_split_sha256", "train"}
            and len(train_data["train"]) == 16, "only sixteen training items")
    require(train_data["original_split_sha256"] ==
            "82a3fdd7041db20805992c4307b7556e7f13603ae7d4ce1507438286b9d2c397", "training lineage")
    model_root = Path(contract["model_root"])
    require(set(contract["model_assets"]) == {"config.json", "generation_config.json", "merges.txt",
            "model.safetensors", "tokenizer.json", "tokenizer_config.json", "vocab.json"}, "closed model assets")
    for name, wanted in contract["model_assets"].items():
        require(pin(model_root / name) == wanted, "model asset " + name)
    require(contract["model_assets"]["model.safetensors"] == {
        "bytes": 988097824, "sha256": "88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342"}, "original model bytes")
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        require(os.environ.get(key) == "1", "thread identity")
    require(os.environ.get("CUBLAS_WORKSPACE_CONFIG") == ":4096:8", "CUDA workspace")
    import torch
    import transformers
    import transformers.models.qwen2.modeling_qwen2 as qwen_source
    import transformers.generation.utils as generation_source
    TORCH = torch
    require(torch.__version__ == "2.10.0+cu130" and torch.version.cuda == "13.0", "fixed existing CUDA runtime")
    for name, expected in {"transformers": "4.57.1", "tokenizers": "0.22.1",
                           "huggingface-hub": "0.36.0", "safetensors": "0.6.2", "numpy": "2.2.6"}.items():
        require(importlib.metadata.version(name) == expected, "dependency " + name)
    source_pins = json.loads(inputs["transformers_source_pins"].read_text())
    require(pin(qwen_source.__file__) == source_pins["qwen2"], "Qwen implementation")
    require(pin(generation_source.__file__) == source_pins["generation"], "generation implementation")
    for name, path in (("torch_c", torch._C.__file__), ("torch_init", torch.__file__),
                       ("python", Path(sys.executable).resolve())):
        require(pin(path) == contract["runtime_core"][name]["pin"], "existing runtime " + name)
    require(torch.cuda.is_available() and torch.cuda.device_count() == 1, "one actual CUDA device")
    torch.cuda.set_device(0)
    prop = torch.cuda.get_device_properties(0)
    free, total = torch.cuda.mem_get_info(0)
    require(prop.name == "NVIDIA GeForce RTX 4060" and prop.total_memory == 8184135680
            and total == prop.total_memory and free >= 6 << 30, "new desktop resource admission")
    torch.cuda.set_per_process_memory_fraction(CUDA_CAP / total, 0)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(20261202)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    torch.cuda.reset_peak_memory_stats(0)
    save("PRE_MODEL_SEAL.json", {"profile": PROFILE, "GPU": prop.name, "GPU_total_bytes": total,
        "initial_free_bytes": free, "PyTorch_allocator_budget_bytes": CUDA_CAP,
        "allocator_limit_is_not_a_device_or_OS_wide_hard_limit": True,
        "dtype": "float32", "attention": "eager", "torch": torch.__version__,
        "python": sys.version, "runtime_core": contract["runtime_core"], "source_pins": source_pins,
        "train_only": contract["inputs"]["train_only"], "test_data_present": False})
    original = inputs["original_study"].read_bytes()
    namespace = types.ModuleType("qualified_original_icl_source")
    namespace.__file__ = str(inputs["original_study"])
    exec(compile(original, namespace.__file__, "exec"), namespace.__dict__)
    namespace.TORCH = torch
    namespace.OUT = OUT
    MODULE = namespace
    tree = ast.parse(original)
    fit_node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "fit_grid")
    rank_node = next(n for n in fit_node.body if isinstance(n, ast.ClassDef) and n.name == "RankOne")
    rank_source = textwrap.dedent(ast.get_source_segment(original.decode(), rank_node))
    exec(compile(rank_source, namespace.__file__ + ":RankOne", "exec"), namespace.__dict__)
    save("EXACT_REUSED_OPERATIONS.json", {"original_source_sha256": ORIGINAL_SHA,
        "rank_one_class_sha256": hashlib.sha256(rank_source.encode()).hexdigest(),
        "functions_reused_without_changes": ["training_batch", "hooks", "tensor_hash", "parameter_inventory", "finite"],
        "original_scientific_main_called": False})
    stage("model_load")
    tok = transformers.AutoTokenizer.from_pretrained(model_root, local_files_only=True, trust_remote_code=False)
    tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    model = transformers.AutoModelForCausalLM.from_pretrained(model_root, local_files_only=True,
        trust_remote_code=False, torch_dtype=torch.float32, attn_implementation="eager").to("cuda:0").eval()
    require(sum(p.numel() for p in model.parameters()) == 494032768, "architecture parameter count")
    require(model.lm_head.weight is model.model.embed_tokens.weight, "tied head")
    for p in model.parameters():
        p.requires_grad_(False)
        namespace.finite(p, "qualification original parameter")
    original_inventory = namespace.parameter_inventory(model)
    save("BASE_INVENTORY.json", original_inventory)
    hooks = namespace.hooks(model)
    def count_request(module, args, kwargs):
        COUNTS["forward_requested"] += 1
        require(COUNTS["forward_requested"] <= 17, "qualification forward request cap")
        budget()

    def count_completion(module, args, kwargs, output):
        COUNTS["forward_completed"] += 1

    hooks = (*hooks,
             model.register_forward_pre_hook(count_request, with_kwargs=True, prepend=True),
             model.register_forward_hook(count_completion, with_kwargs=True))
    from torch.nn.utils import parametrize
    batch = namespace.training_batch(tok, train_data["train"])
    require(batch["input_ids"].shape[0] == 16 and batch["input_ids"].shape[1] <= 32, "bounded actual training shape")
    save("TRAINING_TOKENS.json", {k: v.detach().cpu().tolist() for k, v in batch.items()})
    for layer in (8, 12, 14, 16, 20):
        stage("train_layer_" + str(layer))
        matrix = model.model.layers[layer].mlp.down_proj
        matrix_pin = namespace.tensor_hash(matrix.weight)
        rank = namespace.RankOne(layer)
        parametrize.register_parametrization(matrix, "weight", rank)
        require(sum(p.numel() for p in model.parameters() if p.requires_grad) == 5760, "only original rank-one factors")
        optimizer = torch.optim.Adam([rank.u, rank.v], lr=0.0003, betas=(0.9, 0.999), eps=1e-8,
                                     weight_decay=0, amsgrad=False, foreach=False, fused=False)
        try:
            for step in (1, 2):
                budget()
                namespace.phase("qualification_fit")
                optimizer.zero_grad(set_to_none=True)
                output = model(**batch, use_cache=False)
                COUNTS["backward_requested"] += 1
                output.loss.backward()
                namespace.finite(rank.u.grad, "qualification u gradient")
                namespace.finite(rank.v.grad, "qualification v gradient")
                COUNTS["backward_completed"] += 1
                COUNTS["optimizer_requested"] += 1
                optimizer.step()
                namespace.finite(rank.u, "qualification u")
                namespace.finite(rank.v, "qualification v")
                COUNTS["optimizer_completed"] += 1
                del output
                torch.cuda.synchronize()
                append({"layer": layer, "step": step, "loss_or_quality_recorded": False, "cost": costs()})
        finally:
            parametrize.remove_parametrizations(matrix, "weight", leave_parametrized=False)
            require(namespace.tensor_hash(matrix.weight) == matrix_pin, "qualification exact matrix inverse")
            del optimizer, rank
            gc.collect()
    del batch
    stage("fixed_train_derived_512_prefix_generation")
    token_list = []
    for x, answers in train_data["train"]:
        token_list += tok(namespace.prompt(x) + " " + answers[0] + "\n", add_special_tokens=True)["input_ids"]
    require(bool(token_list), "training-derived token sequence")
    repeated = (token_list * ((512 + len(token_list) - 1) // len(token_list)))[:512]
    ids = torch.tensor([repeated] * 32, device="cuda:0")
    mask = torch.ones_like(ids)
    namespace.phase("qualification_generation")
    before = dict(namespace.COUNTS)
    with torch.no_grad():
        generated = model.generate(input_ids=ids, attention_mask=mask, max_new_tokens=6,
            min_new_tokens=6, do_sample=False, num_beams=1, use_cache=True, pad_token_id=tok.pad_token_id)
    require(tuple(generated.shape) == (32, 518), "six fixed resource-stress generation steps")
    requested = namespace.COUNTS["forward_requested"] - before["forward_requested"]
    completed = namespace.COUNTS["forward_completed"] - before["forward_completed"]
    require(requested == completed == 6, "fixed generation call accounting")
    save("GENERATION_RESOURCE_RECORD.json", {"input_shape": [32, 512], "output_shape": list(generated.shape),
        "input_token_sha256": hashlib.sha256(ids.detach().cpu().numpy().tobytes()).hexdigest(),
        "output_token_sha256": hashlib.sha256(generated.detach().cpu().numpy().tobytes()).hexdigest(),
        "test_inputs_used": False, "quality_or_text_decoded": False,
        "min_new_tokens_six_is_resource_stress_only_not_the_scientific_policy": True,
        "cost": costs()})
    del ids, mask, generated
    gc.collect()
    stage("fixed_train_derived_512_teacher_loss")
    ids = torch.tensor([repeated], device="cuda:0")
    namespace.phase("qualification_teacher_loss")
    with torch.no_grad():
        output = model(input_ids=ids, labels=ids, use_cache=False)
    namespace.finite(output.loss, "qualification teacher loss")
    del output, ids
    gc.collect()
    torch.cuda.synchronize()
    require(COUNTS == {"forward_requested": 17, "forward_completed": 17,
        "backward_requested": 10, "backward_completed": 10,
        "optimizer_requested": 10, "optimizer_completed": 10}, "whole qualification work")
    require(namespace.COUNTS["forward_requested"] == namespace.COUNTS["forward_completed"] == 17,
            "all original-hook calls accounted")
    require(namespace.parameter_inventory(model) == original_inventory, "complete original words restored")
    for h in hooks:
        h.remove()
    require(torch.cuda.max_memory_reserved(0) <= CUDA_CAP, "observed allocator-reserved acceptance cap")
    require(torch.cuda.max_memory_allocated(0) <= CUDA_CAP, "observed allocator-allocated acceptance cap")
    for name, item in contract["inputs"].items():
        require(pin(item["path"]) == item["pin"], "input unchanged " + name)
    for name, wanted in contract["model_assets"].items():
        require(pin(model_root / name) == wanted, "model asset unchanged " + name)
    for name, path in (("torch_c", torch._C.__file__), ("torch_init", torch.__file__),
                       ("python", Path(sys.executable).resolve())):
        require(pin(path) == contract["runtime_core"][name]["pin"], "runtime unchanged " + name)
    require(pin(qwen_source.__file__) == source_pins["qwen2"]
            and pin(generation_source.__file__) == source_pins["generation"], "Transformers sources unchanged")
    require(pin(__file__) == contract["source"], "source unchanged")
    budget()
    save("RESULT.json", {"schema": "hepta.icl.desktop-memory-qualification.result.v1",
        "status": "RESOURCE_QUALIFIED", "profile": PROFILE,
        "all_parameter_and_buffer_words_restored": True,
        "scientific_driver_unmodified_and_not_executed": True,
        "no_test_data_read": True, "quality_selection": False,
        "forward_shapes_are_resource_stress_not_quality_results": True,
        "future_success_or_all_possible_peak_behavior_not_proved": True,
        "cost": costs()})
    print(json.dumps({"status": "RESOURCE_QUALIFIED", "cost": costs()}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", required=True)
    parser.add_argument("--contract-sha256", required=True)
    args = parser.parse_args()
    try:
        main(args)
    except BaseException as exc:
        if OWNED:
            save("FAILURE.json", {"status": "RESOURCE_QUALIFICATION_FAILED", "phase": PHASE,
                "error_type": type(exc).__name__, "message": str(exc)[:2000], "cost": costs(),
                "automatic_retry": False, "candidate_selected": False})
        raise
