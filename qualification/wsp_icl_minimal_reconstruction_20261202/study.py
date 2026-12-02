"""One fixed public-delta reconstruction and Appendix A.7 rank-one comparator.

No downloads, installations, external editor or provider operations occur here.
The root-owned launcher must supply an authorized, hash-bound local contract.
"""
import argparse
import gc
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import unicodedata
import re
from fractions import Fraction

T0, CPU0 = time.monotonic(), time.process_time()
OUT = None
OWNED = False
TORCH = None
SCIENCE0 = None
FIT0 = None
PHASE = "setup"
COUNTS = {"forward_requested": 0, "forward_completed": 0, "sequence_rows": 0,
          "nonpadding_input_tokens": 0, "backward_requested": 0,
          "backward_completed": 0, "optimizer_requested": 0,
          "optimizer_completed": 0, "rank_one_materializations": 0}
PHASE_COUNTS = {}
LAYERS = (8, 12, 14, 16, 20)
LRS = (0.0003, 0.001, 0.003)
TEMPLATES = {
    "train": ("Input: {x}\nOutput:", "Input: {x}\nOutput: {y}\n\n"),
    "qa": ("Q: {x}\nA:", "Q: {x}\nA: {y}\n\n"),
    "arrow": ("{x} ->", "{x} -> {y}\n"),
    "word_answer": ("word: {x}\nanswer:", "word: {x}\nanswer: {y}\n\n"),
}
MODEL_SHA = "88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342"
SPLIT_SHA = "82a3fdd7041db20805992c4307b7556e7f13603ae7d4ce1507438286b9d2c397"
DELTA_SHA = "39a91b481de8e141b10fcb510e5fbbb5e1f46741e70a890a006390b83ca4ef2d"
WIKI_SHA = "5f1bea067869d04849c0f975a2b29c4ff47d867f484f5010ea5e861eab246d91"


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_pin(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "regular input file")
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while block := f.read(1048576):
            h.update(block)
            size += len(block)
    return {"bytes": size, "sha256": h.hexdigest()}


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {"bytes": len(raw), "sha256": digest(raw)}


def append(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()
    with Path(path).open("ab") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def budget():
    now = time.monotonic()
    require(now - T0 < 2760, "whole cooperative budget expired")
    if SCIENCE0 is not None:
        require(now - SCIENCE0 < 1800, "science budget expired")
    if FIT0 is not None:
        require(now - FIT0 < 1200, "complete fixed-grid fit budget expired")


def costs():
    result = {"wall_seconds": time.monotonic() - T0,
              "CPU_seconds": time.process_time() - CPU0,
              "max_RSS_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "counts": dict(COUNTS), "phase_counts": PHASE_COUNTS,
              "external_editor_calls": 0, "downloads_in_scientific_driver": 0,
              "active_GPU_compute_seconds": None,
              "GPU_time_note": "CPU/wall and CUDA memory reported; no active-GPU timing claim"}
    if TORCH is not None and TORCH.cuda.is_initialized():
        result.update(cuda_peak_allocated=TORCH.cuda.max_memory_allocated(),
                      cuda_peak_reserved=TORCH.cuda.max_memory_reserved())
    return result


def normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.strip().lower().split("\n")[0].strip()
    text = re.sub(r'[\.\,\;\:\!\?\"“”‘’]+$', "", text).strip()
    return text.strip("'\"")


def correct(text, answers, strict=False):
    g = normalize(text)
    if not g:
        return False
    return any(g == normalize(a) or (not strict and
               (g.startswith(normalize(a) + " ") or g.startswith(normalize(a) + ",")))
               for a in answers)


def prompt(x, template="train", demos=()):
    query, example = TEMPLATES[template]
    return "".join(example.format(x=dx, y=ys[0]) for dx, ys in demos) + query.format(x=x)


def finite(tensor, label):
    require(bool(TORCH.isfinite(tensor).all().item()), "nonfinite " + label)


def tensor_hash(tensor):
    flat = tensor.detach().contiguous().view(-1)
    h = hashlib.sha256()
    for start in range(0, flat.numel(), 262144):
        budget()
        h.update(flat[start:start + 262144].cpu().numpy().tobytes())
    return {"shape": list(tensor.shape), "dtype": str(tensor.dtype),
            "words": tensor.numel(), "sha256": h.hexdigest()}


def parameter_inventory(model):
    """Hash every unique parameter and buffer; the tied embedding is checked separately."""
    values = {name: tensor_hash(value) for name, value in model.named_parameters()}
    values.update({"buffer::" + name: tensor_hash(value) for name, value in model.named_buffers()})
    return values


def phase(name):
    global PHASE
    PHASE = name
    PHASE_COUNTS.setdefault(name, {"requested": 0, "completed": 0, "rows": 0, "tokens": 0})


def hooks(model):
    def before(module, args, kwargs):
        budget()
        COUNTS["forward_requested"] += 1
        PHASE_COUNTS[PHASE]["requested"] += 1
        require(COUNTS["forward_requested"] <= 6000, "forward request cap")
        ids = kwargs.get("input_ids", args[0] if args else None)
        require(ids is not None and ids.ndim == 2 and 0 < ids.shape[0] <= 32, "fixed batch shape")
        rows = int(ids.shape[0])
        mask = kwargs.get("attention_mask")
        tokens = int(mask[:, -ids.shape[1]:].sum().item()) if mask is not None else int(ids.numel())
        COUNTS["sequence_rows"] += rows
        COUNTS["nonpadding_input_tokens"] += tokens
        PHASE_COUNTS[PHASE]["rows"] += rows
        PHASE_COUNTS[PHASE]["tokens"] += tokens

    def after(module, args, kwargs, output):
        finite(output.logits, "actual model logits")
        if output.loss is not None:
            finite(output.loss, "actual answer loss")
        COUNTS["forward_completed"] += 1
        PHASE_COUNTS[PHASE]["completed"] += 1
        budget()

    return (model.register_forward_pre_hook(before, with_kwargs=True),
            model.register_forward_hook(after, with_kwargs=True))


def evaluate(model, tok, items, label, template="train", demos=(), destination=None):
    phase(label)
    tok.padding_side = "left"
    rows = []
    with TORCH.no_grad():
        for start in range(0, len(items), 32):
            batch = items[start:start + 32]
            prompts = [prompt(x, template, demos) for x, _ in batch]
            encoded = tok(prompts, return_tensors="pt", padding=True).to("cuda:0")
            generated = model.generate(**encoded, max_new_tokens=6, do_sample=False,
                                       num_beams=1, use_cache=True, pad_token_id=tok.pad_token_id)
            ids = generated[:, encoded["input_ids"].shape[1]:].cpu().tolist()
            texts = tok.batch_decode(ids, skip_special_tokens=True)
            for offset, ((x, gold), tokens, text) in enumerate(zip(batch, ids, texts)):
                row = {"index": start + offset, "input": x, "gold": gold,
                       "prompt": prompts[offset],
                       "input_ids": encoded["input_ids"][offset].detach().cpu().tolist(),
                       "attention_mask": encoded["attention_mask"][offset].detach().cpu().tolist(),
                       "raw_generation": text, "generated_ids": tokens,
                       "normalized": normalize(text), "correct": correct(text, gold),
                       "strict_correct": correct(text, gold, strict=True),
                       "template": template, "condition": label}
                rows.append(row)
                if destination is not None:
                    append(destination, row)
    require(len(rows) == len(items), "complete evaluation records")
    return rows


def training_batch(tok, train):
    encodings = []
    for x, answers in train:
        p = prompt(x)
        pids = tok(p, add_special_tokens=True)["input_ids"]
        ids = tok(p + " " + answers[0] + "\n", add_special_tokens=True)["input_ids"]
        require(ids[:len(pids)] == pids and len(ids) > len(pids), "training token prefix")
        encodings.append((ids, len(pids)))
    length = max(len(ids) for ids, _ in encodings)
    ids, mask, labels = [], [], []
    for row, prefix in encodings:
        padding = length - len(row)
        ids.append(row + [tok.pad_token_id] * padding)
        mask.append([1] * len(row) + [0] * padding)
        labels.append([-100] * prefix + row[prefix:] + [-100] * padding)
    return {"input_ids": TORCH.tensor(ids, device="cuda:0"),
            "attention_mask": TORCH.tensor(mask, device="cuda:0"),
            "labels": TORCH.tensor(labels, device="cuda:0")}


def fit_grid(model, tok, split):
    global FIT0
    from torch.nn.utils import parametrize
    FIT0 = time.monotonic()
    batch = training_batch(tok, split["train"])
    save(OUT / "TRAINING_TOKENS.json", {k: v.cpu().tolist() for k, v in batch.items()})
    best = None
    visited = 0

    class RankOne(TORCH.nn.Module):
        def __init__(self, layer):
            super().__init__()
            generator = TORCH.Generator(device="cpu").manual_seed(20261202 + layer)
            self.u = TORCH.nn.Parameter(TORCH.zeros(896, device="cuda:0"))
            self.v = TORCH.nn.Parameter((TORCH.randn(4864, generator=generator) * 0.02).to("cuda:0"))

        def forward(self, weight):
            COUNTS["rank_one_materializations"] += 1
            return weight + TORCH.outer(self.u, self.v)

    for layer in LAYERS:
        matrix = model.model.layers[layer].mlp.down_proj
        base_pin = tensor_hash(matrix.weight)
        for lr in LRS:
            budget()
            rank = RankOne(layer)
            parametrize.register_parametrization(matrix, "weight", rank)
            require(sum(p.numel() for p in model.parameters() if p.requires_grad) == 5760,
                    "only two rank-one factors train")
            optimizer = TORCH.optim.Adam([rank.u, rank.v], lr=lr, betas=(0.9, 0.999),
                                         eps=1e-8, weight_decay=0, amsgrad=False,
                                         foreach=False, fused=False)
            try:
                for step in range(1, 121):
                    phase("fit")
                    optimizer.zero_grad(set_to_none=True)
                    output = model(**batch, use_cache=False)
                    loss = output.loss
                    COUNTS["backward_requested"] += 1
                    require(COUNTS["backward_requested"] <= 1800, "backward cap")
                    loss.backward()
                    finite(rank.u.grad, "u gradient")
                    finite(rank.v.grad, "v gradient")
                    COUNTS["backward_completed"] += 1
                    COUNTS["optimizer_requested"] += 1
                    require(COUNTS["optimizer_requested"] <= 1800, "optimizer cap")
                    optimizer.step()
                    finite(rank.u, "u")
                    finite(rank.v, "v")
                    COUNTS["optimizer_completed"] += 1
                    append(OUT / "FIT_STEPS.jsonl", {"layer": layer, "lr": lr, "step": step,
                        "loss": float(loss.detach()), "cost": costs()})
                    del output, loss
                    if step % 10 == 0:
                        dev = evaluate(model, tok, split["dev"], "selection_dev")
                        train = evaluate(model, tok, split["train"], "selection_train")
                        score = (sum(r["correct"] for r in dev), sum(r["correct"] for r in train))
                        visited += 1
                        append(OUT / "CHECKPOINTS.jsonl", {"layer": layer, "lr": lr, "step": step,
                            "score": score, "dev": dev, "train": train})
                        if best is None or score > best["score"]:
                            best = {"score": score, "layer": layer, "lr": lr, "step": step,
                                    "u": rank.u.detach().cpu().clone(),
                                    "v": rank.v.detach().cpu().clone()}
                append(OUT / "CONFIGURATIONS.jsonl", {"layer": layer, "lr": lr,
                    "steps": 120, "status": "complete", "cost": costs()})
            finally:
                parametrize.remove_parametrizations(matrix, "weight", leave_parametrized=False)
                require(tensor_hash(matrix.weight) == base_pin, "fit base matrix exact restoration")
                del optimizer, rank
                gc.collect()
    require(visited == 180 and COUNTS["optimizer_completed"] == 1800, "complete fixed grid")
    FIT0 = None
    return best


def perplexity(model, ids, label):
    phase(label)
    losses = []
    with TORCH.no_grad():
        for i in range(24):
            x = ids[i * 512:(i + 1) * 512][None].to("cuda:0")
            loss = model(input_ids=x, labels=x, use_cache=False).loss
            losses.append(float(loss))
    mean = math.fsum(losses) / 24
    return {"window_losses": losses, "windows": 24, "tokens": 12288,
            "predicted_tokens": 12264, "mean_loss": mean,
            "ppl_F64": math.exp(mean), "ppl_official_F32_exp": float(TORCH.exp(TORCH.tensor(mean)))}


def all_eval(model, tok, split, wiki_ids, name):
    result = {}
    for template in TEMPLATES:
        result[template] = evaluate(model, tok, split["test"], name + "/" + template,
            template=template, destination=OUT / (name + "__" + template + ".jsonl"))
    for part in ("train", "dev"):
        result[part + "_split"] = evaluate(model, tok, split[part], name + "/" + part + "_split",
            destination=OUT / (name + "__" + part + "_split.jsonl"))
    result["perplexity"] = perplexity(model, wiki_ids, name + "/perplexity")
    save(OUT / (name + "_METRICS.json"), {"accuracy_counts": {
        key: {"correct": sum(r["correct"] for r in rows),
              "strict": sum(r["strict_correct"] for r in rows), "n": len(rows)}
        for key, rows in result.items() if isinstance(rows, list)},
        "perplexity": result["perplexity"]})
    return result


def paired(a, b):
    cells = {"both_correct": 0, "fix": 0, "break": 0, "both_wrong": 0}
    require(len(a) == len(b) == 129, "paired complete public test")
    for x, y in zip(a, b):
        require(x["input"] == y["input"] and x["gold"] == y["gold"], "paired identities")
        key = "both_correct" if x["correct"] and y["correct"] else (
            "fix" if x["correct"] else "break" if y["correct"] else "both_wrong")
        cells[key] += 1
    m = cells["fix"] + cells["break"]
    p = min(Fraction(1), Fraction(2 * sum(math.comb(m, k) for k in
             range(min(cells["fix"], cells["break"]) + 1)), 2 ** m)) if m else Fraction(1)
    return cells, p


def main(args):
    global OUT, OWNED, TORCH, SCIENCE0
    contract_path = Path(args.contract).resolve()
    raw = contract_path.read_bytes()
    require(digest(raw) == args.contract_sha256, "caller-bound execution contract")
    contract = json.loads(raw)
    require(contract["schema"] == "hepta.wsp.icl-minimal.execution.v1"
            and contract["execution_authorized"] is True, "execution not authorized")
    require(file_pin(__file__)["sha256"] == contract["source_sha256"], "exact scientific source")
    assets = Path(contract["assets_root"]).resolve()
    OUT = Path(contract["output_root"]).resolve()
    OUT.mkdir()
    OWNED = True
    save(OUT / "EXECUTION_CONTRACT.json", contract)
    with (OUT / "EXECUTION_CONTRACT.original.json").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    source_bytes = Path(__file__).read_bytes()
    require(digest(source_bytes) == contract["source_sha256"], "captured source identity")
    with (OUT / "EXECUTED_SOURCE.py").open("xb") as f:
        f.write(source_bytes)
        f.flush()
        os.fsync(f.fileno())
    phase("setup")
    for relative, wanted in contract["assets"].items():
        require(not Path(relative).is_absolute() and ".." not in Path(relative).parts,
                "relative assets")
        require(file_pin(assets / relative) == wanted, "asset pin " + relative)
        budget()
    require(file_pin(assets / "model/model.safetensors") ==
            {"bytes": 988097824, "sha256": MODEL_SHA}, "fixed original model weights")
    require(file_pin(assets / "SPLIT.json") == {"bytes": 11335, "sha256": SPLIT_SHA}, "fixed split")
    require(file_pin(assets / "selected_delta.pt") == {"bytes": 23445, "sha256": DELTA_SHA}, "fixed released delta")
    require(file_pin(assets / "wikitext.parquet") == {"bytes": 732610, "sha256": WIKI_SHA}, "fixed Wiki corpus")
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        require(os.environ.get(key) == "1", "process-local thread identity")
    require(os.environ.get("CUBLAS_WORKSPACE_CONFIG") == ":4096:8", "deterministic CUDA workspace")
    import torch
    import numpy as np
    import pyarrow.parquet as pq
    import transformers
    TORCH = torch
    torch_version = re.match(r"^(\d+)\.(\d+)", torch.__version__)
    require(torch_version is not None and tuple(map(int, torch_version.groups())) >= (2, 2),
            "runtime-owned PyTorch >=2.2; never upgrade inside this driver")
    require(int(np.__version__.split(".")[0]) < 3, "NumPy major version below three")
    require(transformers.__version__ == "4.57.1", "fixed Transformers implementation")
    for name, expected in {"tokenizers": "0.22.1", "huggingface-hub": "0.36.0", "safetensors": "0.6.2"}.items():
        require(importlib.metadata.version(name) == expected, "fixed dependency " + name)
    require(torch.cuda.is_available(), "one CUDA device required; no backend fallback")
    torch.cuda.set_device(0)
    require(torch.cuda.get_device_properties(0).total_memory >= 15000000000, "device memory contract")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(20261202)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    torch.cuda.reset_peak_memory_stats()
    versions = {name: importlib.metadata.version(name) for name in
                ("torch", "numpy", "transformers", "tokenizers", "safetensors", "huggingface-hub", "pyarrow")}
    import transformers.models.qwen2.modeling_qwen2 as qwen_source
    import transformers.generation.utils as generation_source
    runtime = {"versions": versions, "python": sys.version, "executable": sys.executable,
        "torch_cuda": torch.version.cuda, "cudnn": torch.backends.cudnn.version(),
        "GPU": torch.cuda.get_device_name(0), "GPU_memory": torch.cuda.get_device_properties(0).total_memory,
        "torch_native": file_pin(torch._C.__file__), "qwen_modeling_source": file_pin(qwen_source.__file__),
        "generation_source": file_pin(generation_source.__file__), "dtype": "float32", "attention": "eager",
        "historical_environment_bit_reproduction": False}
    save(OUT / "PRE_MODEL_RUNTIME_SEAL.json", runtime)
    split = json.loads((assets / "SPLIT.json").read_text())
    require([len(split[k]) for k in ("train", "dev", "test")] == [16, 30, 129], "fixed split sizes")
    tok = transformers.AutoTokenizer.from_pretrained(assets / "model", local_files_only=True,
                                                     trust_remote_code=False)
    tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    require({w: tok.encode(w, add_special_tokens=False) for w in ("Input", "Output", "English", "French")} ==
            {"Input": [2505], "Output": [5097], "English": [22574], "French": [43197]}, "format-token identities")
    SCIENCE0 = time.monotonic()
    model = transformers.AutoModelForCausalLM.from_pretrained(assets / "model", local_files_only=True,
        trust_remote_code=False, torch_dtype=torch.float32, attn_implementation="eager").to("cuda:0").eval()
    for p in model.parameters():
        p.requires_grad_(False)
        finite(p, "original parameter")
    require(sum(p.numel() for p in model.parameters()) == 494032768, "full model parameter identity")
    require(model.lm_head.weight is model.model.embed_tokens.weight, "actual tied embedding identity")
    config = model.config
    require((config.num_hidden_layers, config.hidden_size, config.intermediate_size, config.vocab_size) ==
            (24, 896, 4864, 151936), "architecture")
    base_inventory = parameter_inventory(model)
    save(OUT / "BASE_PARAMETER_INVENTORY.json", base_inventory)
    handles = hooks(model)
    texts = pq.read_table(assets / "wikitext.parquet", columns=["text"])["text"].to_pylist()
    wiki = "\n\n".join(t for t in texts if t.strip())[:400000]
    wiki_ids = tok(wiki, return_tensors="pt")["input_ids"][0][:12288]
    require(wiki_ids.numel() == 12288, "complete fixed Wiki windows")
    save(OUT / "WIKITEXT_TOKEN_SEAL.json", {"token_ids": wiki_ids.tolist(), "text_prefix_sha256": digest(wiki.encode())})
    best = fit_grid(model, tok, split)
    require(parameter_inventory(model) == base_inventory, "all fifteen configurations restore original model")
    layer = best["layer"]
    matrix = model.model.layers[layer].mlp.down_proj.weight
    base_matrix = matrix.detach().cpu().clone()
    u, v = best.pop("u"), best.pop("v")
    # Materialize using the exact CUDA F32 outer/add path used by parametrization.
    with torch.no_grad():
        candidate = (matrix + torch.outer(u.to("cuda:0"), v.to("cuda:0"))).cpu()
    finite(candidate, "selected stored matrix")
    np.savez(OUT / "RANK1_STORED_PATCH.npz", old=base_matrix.numpy(), new=candidate.numpy(), u=u.numpy(), v=v.numpy())
    with np.load(OUT / "RANK1_STORED_PATCH.npz", allow_pickle=False) as stored:
        require(set(stored.files) == {"old", "new", "u", "v"}, "rank-one patch members")
        require(all(stored[k].dtype == value.numpy().dtype and stored[k].shape == tuple(value.shape)
                    and np.array_equal(stored[k].view(np.uint32), value.numpy().view(np.uint32))
                    for k, value in (("old", base_matrix), ("new", candidate), ("u", u), ("v", v))),
                "stored rank-one patch words")
    best.update(patch=file_pin(OUT / "RANK1_STORED_PATCH.npz"),
                matrix_name=f"model.layers.{layer}.mlp.down_proj.weight", selection_complete_before_test=True)
    save(OUT / "SELECTED_CHECKPOINT_BEFORE_TEST.json", best)
    baseline = all_eval(model, tok, split, wiki_ids, "base")
    for template in TEMPLATES:
        evaluate(model, tok, split["test"], "ICL16/" + template, template=template,
                 demos=split["train"], destination=OUT / ("ICL16__" + template + ".jsonl"))
    artifact = torch.load(assets / "selected_delta.pt", map_location="cpu", weights_only=True)
    require(set(artifact["delta"]) == {"model.embed_tokens.weight"}, "one released parameter tensor")
    delta = artifact["delta"]["model.embed_tokens.weight"]
    idx, val = delta["idx"], delta["val"]
    require(set(delta) == {"idx", "val", "shape"} and tuple(delta["shape"]) == (151936, 896)
            and idx.dtype == torch.int64 and val.dtype == torch.float32
            and idx.shape == val.shape == (1788,), "sparse released schema")
    require(bool((idx[1:] > idx[:-1]).all()) and int(idx[0]) >= 0 and int(idx[-1]) < 151936 * 896,
            "sorted unique bounded delta indices")
    require({int(r): int(((idx // 896) == r).sum()) for r in (2505, 5097)} == {2505: 894, 5097: 894}, "two exact rows")
    finite(val, "published delta")
    embedding = model.model.embed_tokens.weight
    ids_gpu = idx.to("cuda:0")
    saved = embedding.detach().view(-1)[ids_gpu].clone()
    try:
        phase("delta_apply")
        torch.cuda.synchronize()
        start = time.monotonic()
        with torch.no_grad():
            embedding.view(-1)[ids_gpu] += val.to("cuda:0")
        torch.cuda.synchronize()
        actual = embedding.detach().view(-1)[ids_gpu].cpu()
        changed = int((actual.view(torch.int32) != saved.cpu().view(torch.int32)).sum())
        require(changed == 1788, "actual released changed-word count")
        edited_inventory = parameter_inventory(model)
        require([n for n in base_inventory if edited_inventory[n] != base_inventory[n]] ==
                ["model.embed_tokens.weight"], "released edit touches only its allowed tensor")
        saved_cpu = saved.cpu()
        np.savez(OUT / "RELEASED_STORED_PATCH.npz", idx=idx.numpy(), old=saved_cpu.numpy(), new=actual.numpy())
        with np.load(OUT / "RELEASED_STORED_PATCH.npz", allow_pickle=False) as stored:
            require(set(stored.files) == {"idx", "old", "new"}, "released patch members")
            for key, value in (("idx", idx), ("old", saved_cpu), ("new", actual)):
                require(stored[key].dtype == value.numpy().dtype and stored[key].shape == tuple(value.shape)
                        and stored[key].tobytes() == value.numpy().tobytes(), "released patch disk words " + key)
        copy_discrepancy = {}
        for target, donor in ((2505, 22574), (5097, 43197)):
            a, b = embedding[target].detach().cpu(), embedding[donor].detach().cpu()
            copy_discrepancy[str(target)] = {"donor": donor, "unequal_words": int((a.view(torch.int32) != b.view(torch.int32)).sum()),
                "max_absolute_difference": float((a.double() - b.double()).abs().max())}
        save(OUT / "RELEASED_EDIT_AUDIT.json", {"changed_words": changed, "inventory": edited_inventory,
            "donor_copy_discrepancy": copy_discrepancy, "apply_and_audit_wall_seconds": time.monotonic() - start,
            "construction_cost_excluded_and_reported_separately": True})
        edited = all_eval(model, tok, split, wiki_ids, "released")
    finally:
        with torch.no_grad():
            embedding.view(-1)[ids_gpu] = saved
        require(parameter_inventory(model) == base_inventory, "published delta full-word inverse")
        save(OUT / "RELEASED_INVERSE.json", {"all_original_parameter_hashes_equal": True, "subtract_delta_used": False})
    try:
        with torch.no_grad():
            matrix.copy_(candidate.to("cuda:0"))
        require(tensor_hash(matrix) == tensor_hash(candidate), "merged selected F32 matrix")
        edited_inventory = parameter_inventory(model)
        require(all(edited_inventory[n] == base_inventory[n] for n in base_inventory if n != best["matrix_name"]),
                "rank-one comparator allowed tensor")
        changes = candidate.numpy().view(np.uint32) != base_matrix.numpy().view(np.uint32)
        diff = candidate.double() - base_matrix.double()
        save(OUT / "RANK1_EDIT_AUDIT.json", {"inventory": edited_inventory, "changed_words": int(changes.sum()),
            "stored_delta_L2": float(diff.square().sum().sqrt()), "equal_edit_budget_not_claimed": True})
        trained = all_eval(model, tok, split, wiki_ids, "rank1")
        merged_score = (sum(row["correct"] for row in trained["dev_split"]),
                        sum(row["correct"] for row in trained["train_split"]))
        require(merged_score == tuple(best["score"]), "merged stored matrix preserves selected dev/train counts")
        save(OUT / "RANK1_MERGE_PARITY.json", {"selected_score": best["score"],
            "merged_score": merged_score, "used_existing_evaluations_only": True})
    finally:
        with torch.no_grad():
            matrix.copy_(base_matrix.to("cuda:0"))
        require(parameter_inventory(model) == base_inventory, "rank-one full-word inverse")
        save(OUT / "RANK1_INVERSE.json", {"all_original_parameter_hashes_equal": True})
    comparisons = []
    for name, a, b in (("released-base", edited, baseline), ("rank1-base", trained, baseline),
                       ("released-rank1", edited, trained)):
        cells, p = paired(a["train"], b["train"])
        comparisons.append({"name": name, "cells": cells, "p": p})
    running = Fraction(0)
    for rank, row in enumerate(sorted(comparisons, key=lambda r: (r["p"], r["name"]))):
        running = max(running, min(Fraction(1), (3 - rank) * row["p"]))
        row["Holm_p"] = running
        row["reject_at_0.05"] = running <= Fraction(1, 20)
    for row in comparisons:
        for key in ("p", "Holm_p"):
            p = row[key]
            row[key] = {"numerator": str(p.numerator), "denominator": str(p.denominator), "decimal": float(p)}
    for handle in handles:
        handle.remove()
    for relative, wanted in contract["assets"].items():
        require(file_pin(assets / relative) == wanted, "post-science asset drift")
    require(file_pin(__file__)["sha256"] == contract["source_sha256"], "post-science source drift")
    require((OUT / "EXECUTED_SOURCE.py").read_bytes() == source_bytes, "captured source stability")
    require((OUT / "EXECUTION_CONTRACT.original.json").read_bytes() == raw, "captured contract stability")
    budget()
    save(OUT / "RESULT.json", {"status": "COMPLETE", "comparisons": comparisons,
        "selected_checkpoint": best, "public_previously_disclosed_suite": True,
        "new_editor_run": False, "same_information_or_construction_compute_not_claimed": True,
        "cost": costs()})
    print(json.dumps({"status": "COMPLETE", "output": str(OUT), "counts": COUNTS}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", required=True)
    parser.add_argument("--contract-sha256", required=True)
    arguments = parser.parse_args()
    try:
        main(arguments)
    except BaseException as exc:
        if OWNED:
            save(OUT / "FAILURE.json", {"status": "INCOMPLETE", "type": type(exc).__name__,
                "message": str(exc)[:2000], "phase": PHASE, "cost": costs(),
                "automatic_retry": False, "missing_work_is_not_zero": True})
        raise
