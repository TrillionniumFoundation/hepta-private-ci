"""Frozen real-library Qwen3 CPU interface qualification; no public weights.

The original tensor_checks.verify and policy functions are executed unchanged.
The additional oracle uses the actual Qwen3 full-prefix CausalLM interface.
No model method is replaced and no production or framework source is patched.
"""
import argparse
import datetime
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
V4 = HERE.parent / "generative_controller/neural_adapter_v4"
PRIOR = V4 / "cpu_autograd_qualification_20261220"


def require(value, message):
    if not value:
        raise AssertionError(message)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def vector(tensor):
    return tensor.detach().double().reshape(-1).tolist()


def source_binding():
    freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
    actual = {name: identity(ROOT / name) for name in freeze["repository_files"]}
    require(actual == freeze["repository_files"], "repository source binding differs")
    site = Path(importlib.util.find_spec("transformers").origin).parent.parent
    libraries = {name: identity(site / name) for name in freeze["installed_library_files"]}
    require(libraries == freeze["installed_library_files"], "installed framework source changed")
    return {"repository_files": actual, "installed_library_files": libraries,
            "freeze": identity(HERE / "SOURCE_FREEZE.json")}


def load_original():
    spec = importlib.util.spec_from_file_location("retained_cpu_autograd_helpers", PRIOR / "check_autograd.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    modules = helper.production(PRIOR / "PRODUCTION_MODULES.json")
    manifest = json.loads((V4 / "frozen_bundle/BUNDLE_MANIFEST.json").read_text())
    path = V4 / "tensor_checks.py"
    require(identity(path) == manifest["modules"]["tensor_checks"], "original tensor gate identity differs")
    gate = types.ModuleType("retained_original_tensor_checks")
    gate.__file__ = "frozen-v4/tensor_checks.py"
    exec(compile(path.read_bytes(), gate.__file__, "exec"), gate.__dict__)
    return helper, modules, gate


def buffers_identity(model):
    result = {}
    for name, value in model.named_buffers():
        raw = value.detach().cpu().contiguous().numpy().tobytes(order="C")
        result[name] = {"shape": list(value.shape), "dtype": str(value.dtype),
                        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return result


def compare(helper, label, actual, reference, tolerances, quantity):
    spec = tolerances[quantity]
    a, b = vector(actual), vector(reference)
    result = helper.compare(label, a, b, spec["atol"], spec["rtol"])
    if quantity == "gradient":
        error = math.sqrt(math.fsum((x-y)**2 for x, y in zip(a, b)))
        norm = math.sqrt(math.fsum(x*x for x in b))
        require(norm > 1e-10, "reference gradient is unexpectedly dead")
        result["relative_l2_error"] = error / norm
        result["relative_l2_limit"] = tolerances["gradient_relative_l2"]
        require(error / norm <= result["relative_l2_limit"], label + ": relative L2 bound exceeded")
    return result


def full_prefix(torch, model, context, path, counter):
    """Independent actual CausalLM/full-head calls, no cached feature API."""
    from mask_fsa import Cursor
    cursor = Cursor()
    prefix = list(context.prompt_ids)
    rows, terms = [], []
    for token in path:
        legal = context.machine._allowed[cursor.position]
        require(token in legal, "reference path is not FSA admitted")
        result = model(input_ids=torch.tensor([prefix], dtype=torch.long),
                       attention_mask=torch.ones((1, len(prefix)), dtype=torch.long),
                       use_cache=False, return_dict=True, output_hidden_states=True,
                       logits_to_keep=1)
        counter["full_causal_no_cache"] += 1
        require(result.past_key_values is None, "full-prefix reference unexpectedly used a cache")
        hidden = result.hidden_states[-1][:, -1, :].detach()
        require(not result.hidden_states[-1].requires_grad, "frozen full-prefix hidden retained gradients")
        indices = torch.tensor(legal, dtype=torch.long)
        with torch.no_grad():
            base = model.lm_head.base(hidden).reshape(-1).float().index_select(0, indices)
        logits = result.logits[0, -1, :].index_select(0, indices)
        chosen = legal.index(token)
        terms.append(torch.log_softmax(logits.double(), dim=0)[chosen])
        rows.append({"hidden": hidden, "base": base, "logits": logits,
                     "prefix": list(prefix), "legal": list(legal), "chosen": token})
        cursor = context.machine.advance(cursor, token)
        prefix.append(token)
    require(cursor.ended, "full-prefix path did not include terminal EOS")
    return torch.stack(terms).sum(), rows


def path_check(torch, helper, policy, model, head, binding, context, path, tolerance, counter, label):
    binding.path = list(path)
    text = binding.complete(context, path)
    features, receipt = policy.canonical_features(model, head, binding, context, text)
    counter["production_canonical_features"] += receipt["backbone_forward_calls"]
    cached_score = policy.teacher_path_logq(head, features)
    reference_score, full = full_prefix(torch, model, context, path, counter)
    rows = []
    for i, (cached, direct) in enumerate(zip(features, full)):
        require(cached["token_id"] == direct["chosen"], "chosen token differs")
        require(cached["indices"].tolist() == direct["legal"], "legal normalizer differs")
        require(not cached["hidden"].requires_grad and not cached["base"].requires_grad,
                "production frozen feature retained a gradient")
        logits = head.legal_logits(cached["hidden"], cached["base"], cached["indices"])
        rows.append({"prefix": direct["prefix"], "chosen": direct["chosen"],
                     "legal": direct["legal"],
                     "hidden": compare(helper, label + "/hidden/" + str(i), cached["hidden"], direct["hidden"], tolerance, "hidden"),
                     "base": compare(helper, label + "/base/" + str(i), cached["base"], direct["base"], tolerance, "logits"),
                     "legal_logits": compare(helper, label + "/logits/" + str(i), logits, direct["logits"], tolerance, "logits")})
    cached_gradient = helper.gradient(torch, cached_score, head)
    direct_gradient = helper.gradient(torch, reference_score, head)
    split = head.A.numel()
    require(any(abs(x) > 1e-10 for x in cached_gradient[:split]), "A derivative is dead")
    require(any(abs(x) > 1e-10 for x in cached_gradient[split:]), "B derivative is dead")
    require(all(x == 0 for x in cached_gradient[split + 11 * 4:]), "unadmitted row acquired a derivative")
    row = {"path": list(path), "raw_text": text, "canonical_receipt": receipt, "positions": rows,
           "score": compare(helper, label + "/score", cached_score.reshape(1), reference_score.reshape(1), tolerance, "score"),
           "gradient": compare(helper, label + "/gradient", torch.tensor(cached_gradient, dtype=torch.float64),
                               torch.tensor(direct_gradient, dtype=torch.float64), tolerance, "gradient"),
           "A_B_gradients_nonzero": True, "unadmitted_row_gradient_zero": True}
    return row, cached_score, cached_gradient


def cache_trace(torch, helper, policy, model, head, fixture, tolerance, counter):
    from transformers.cache_utils import DynamicCache
    past, prefix, result = None, [], []
    for index, (feed, length) in enumerate(zip(fixture["cache_trace_feeds"], fixture["cache_trace_lengths"])):
        previous = past
        saved = [] if past is None else [(k.clone(), v.clone()) for k, v in zip(past.key_cache, past.value_cache)]
        feature, past = policy.frozen_feature(model, head, feed, past, length, list(range(12)))
        counter["production_frozen_feature"] += 1
        prefix.extend(feed)
        require(len(prefix) == length, "cache trace token count differs")
        require(isinstance(past, DynamicCache) and len(past) == 2, "actual DynamicCache type/layers differ")
        require(previous is None or past is previous, "actual cache object identity changed")
        with torch.no_grad():
            direct = model.model(input_ids=torch.tensor([prefix], dtype=torch.long),
                                 attention_mask=torch.ones((1, length), dtype=torch.long),
                                 use_cache=True, return_dict=True)
        counter["full_backbone_cache"] += 1
        layers = []
        for layer, (key, value) in enumerate(zip(past.key_cache, past.value_cache)):
            require(tuple(key.shape) == tuple(value.shape) == (1, 1, length, 8), "actual KV tensor shape differs")
            require(key.dtype == value.dtype == head.base.weight.dtype, "actual KV dtype differs")
            require(not key.requires_grad and not value.requires_grad, "frozen cache retained a gradient")
            require(past.get_seq_length(layer) == length, "actual per-layer cache length differs")
            if previous is not None:
                old_key, old_value = saved[layer]
                require(torch.equal(key[..., :old_key.shape[-2], :], old_key)
                        and torch.equal(value[..., :old_value.shape[-2], :], old_value), "existing KV prefix changed on append")
            layers.append({"layer": layer, "shape": list(key.shape), "dtype": str(key.dtype),
                           "key": compare(helper, "cache/" + str(index) + "/key/" + str(layer), key, direct.past_key_values.key_cache[layer], tolerance, "hidden"),
                           "value": compare(helper, "cache/" + str(index) + "/value/" + str(layer), value, direct.past_key_values.value_cache[layer], tolerance, "hidden")})
        result.append({"feed": feed, "prefix": list(prefix), "sequence_length": length,
                       "cache_class": type(past).__module__ + "." + type(past).__name__,
                       "frozen_prefix_preserved": True, "layers": layers,
                       "last_hidden": compare(helper, "cache/" + str(index) + "/hidden", feature["hidden"], direct.last_hidden_state[:, -1, :], tolerance, "hidden")})
    return result


def attention_checks(torch, helper, model, fixture, tolerance, counter):
    ids = fixture["attention_input"]
    def call(tokens, mask):
        with torch.no_grad():
            out = model.model(input_ids=torch.tensor([tokens], dtype=torch.long),
                              attention_mask=torch.tensor([mask], dtype=torch.long),
                              use_cache=False, return_dict=True, output_attentions=True)
        counter["attention_backbone_no_cache"] += 1
        return out
    all_ones = call(ids, [1] * len(ids))
    prefix = call(ids[:2], [1, 1])
    masked = call(ids, fixture["attention_key_mask"])
    result = {"prefix_causality": compare(helper, "attention/future_extension_hidden", all_ones.last_hidden_state[:, :2, :], prefix.last_hidden_state, tolerance, "hidden"), "layers": []}
    require(len(all_ones.attentions) == len(masked.attentions) == 2, "actual attention layers missing")
    for layer, (control, changed) in enumerate(zip(all_ones.attentions, masked.attentions)):
        require(tuple(control.shape) == tuple(changed.shape) == (1, 2, 4, 4), "actual attention shape differs")
        upper = torch.triu(control, diagonal=1)
        require(bool((upper == 0).all()), "causal future attention is nonzero")
        require(bool((changed[..., 1] == 0).all()), "zero-masked key received attention")
        require(bool((control[:, :, -1, 1] > 0).all()), "all-ones positive control did not attend to key")
        errors = [float((a.float().sum(-1) - 1).abs().max()) for a in (control, changed)]
        require(max(errors) <= tolerance["attention_row_sum_atol"], "attention rows do not normalize")
        result["layers"].append({"layer": layer, "all_ones_attention": control.tolist(),
                                 "masked_attention": changed.tolist(), "row_sum_max_errors": errors,
                                 "future_attention_exact_zero": True, "masked_key_exact_zero": True,
                                 "same_key_positive_in_control": True})
    return result


def qualify_dtype(torch, helper, modules, protocol, dtype_name, event):
    from transformers import Qwen3Config, Qwen3ForCausalLM
    policy, fsa = modules["policy"], modules["mask_fsa"]
    plan, fixture = protocol["extended_model"], protocol["fixture"]
    tolerance = protocol["tolerances"][dtype_name]
    torch.manual_seed(plan["seed"])
    model = Qwen3ForCausalLM(Qwen3Config(**plan["config"])).to(dtype=getattr(torch, dtype_name), device="cpu")
    require(model.config._attn_implementation == "eager", "declared attention backend differs")
    require(sum(p.numel() for p in model.parameters()) < 10000, "small model parameter bound exceeded")
    head = policy.install_head(model, 4, protocol["adapter"]["seed"], .02)
    require(head.A.numel() + head.B.numel() == 112, "declared trainable coordinate count differs")
    table = fsa.TokenBytes({int(k): v.encode("ascii") for k, v in fixture["ordinary_tokens"].items()})
    contexts = [policy.PreparedContext(i, "train", fixture["mask"], tuple(prompt),
                hashlib.sha256(json.dumps({"synthetic_prompt_ids": prompt}, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                fsa.MaskFSA(fixture["mask"], table, fixture["eos_ids"])) for i, prompt in enumerate(fixture["prompts"])]
    binding = helper.FixtureBinding(contexts)
    before, versions, buffers = policy.frozen_parameter_digest(model), policy.frozen_versions(model), buffers_identity(model)
    counter = {name: 0 for name in ("production_frozen_feature", "production_canonical_features", "production_rollout", "full_causal_no_cache", "full_backbone_cache", "attention_backbone_no_cache")}
    initial, _ = policy.frozen_feature(model, head, list(contexts[0].prompt_ids), None, len(contexts[0].prompt_ids), contexts[0].machine._allowed[0])
    counter["production_frozen_feature"] += 1
    require(torch.equal(head.legal_logits(initial["hidden"], initial["base"], initial["indices"]).detach(), initial["base"]), "zero B changed real-model base logits")
    with torch.no_grad():
        head.B.copy_(torch.tensor([[((i+2)*(r+3) % 7-3)/64 for r in range(4)] for i in range(12)], dtype=torch.float32))
    adapter_before = policy.tensor_state_digest(policy.state_cpu(head))
    result = {"dtype": dtype_name, "actual_model_class": type(model).__module__ + "." + type(model).__name__,
              "actual_config": model.config.to_dict(), "parameter_count": sum(p.numel() for p in model.parameters()),
              "frozen_parameter_identity_before": before, "frozen_buffers_before": buffers,
              "zero_B_preserved_real_model_base": True, "fixed_paths": [], "sampled_paths": []}
    result["cache_trace"] = cache_trace(torch, helper, policy, model, head, fixture, tolerance, counter)
    result["attention"] = attention_checks(torch, helper, model, fixture, tolerance, counter)
    for i, (context_id, path) in enumerate(fixture["fixed_paths"]):
        row, _, _ = path_check(torch, helper, policy, model, head, binding, contexts[context_id], path, tolerance, counter, dtype_name + "/fixed/" + str(i))
        result["fixed_paths"].append(row)
    event("fixed_paths_and_cache_completed", dtype=dtype_name, fixed_paths=4)
    for i, (context_id, seed) in enumerate(zip(fixture["sampled_context_order"], fixture["sampled_seeds"])):
        context = contexts[context_id]
        row, graph = policy.rollout(model, head, binding, context, seed, True)
        counter["production_rollout"] += row["backbone_forward_calls"]
        score, error = policy.committed_path_logq(graph)
        check, replay_score, replay_gradient = path_check(torch, helper, policy, model, head, binding, context, row["output_token_ids"], tolerance, counter, dtype_name + "/sampled/" + str(i))
        observed_gradient = helper.gradient(torch, score, head)
        replay = helper.compare(dtype_name + "/sampled/replay_gradient/" + str(i), observed_gradient, replay_gradient,
                                protocol["tolerances"]["same_cached_replay_gradient_absolute"], protocol["tolerances"]["same_cached_replay_gradient_relative"])
        score_error = abs(float(score.detach() - replay_score.detach()))
        require(score_error <= 1e-12 and error <= 1e-12, "same cached-prefix replay changed committed score")
        result["sampled_paths"].append({"production_row": row, "same_logits_error": error,
                                        "same_cached_replay_score_error": score_error,
                                        "same_cached_replay_gradient": replay, "full_prefix_check": check})
    after = policy.frozen_parameter_digest(model)
    require(after == before and policy.frozen_versions(model) == versions, "frozen model parameter identity/version changed")
    require(buffers_identity(model) == buffers, "model buffer identity changed")
    require(policy.tensor_state_digest(policy.state_cpu(head)) == adapter_before, "adapter changed during interface qualification")
    require(all(p.grad is None for name, p in model.named_parameters() if name not in ("lm_head.A", "lm_head.B")), "frozen parameters received gradients")
    require(not model.training and not model.model.training, "model left eval mode")
    require(all(p.device.type == "cpu" for p in model.parameters()) and not torch.cuda.is_initialized(), "CPU scope violated")
    result.update(passed=True, frozen_parameter_identity_after=after, frozen_buffers_unchanged=True,
                  frozen_versions_unchanged=True, frozen_gradients_none=True, adapter_unchanged=True,
                  qwen_backbone_forward_calls_by_source=counter, qwen_backbone_forward_calls=sum(counter.values()))
    event("dtype_qualification_completed", dtype=dtype_name, qwen_forward_calls=sum(counter.values()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--publication-commit", required=True)
    args = parser.parse_args()
    require(re.fullmatch("[0-9a-f]{40}", args.publication_commit) is not None, "need retained publication commit")
    require(not args.output.exists(), "refuse to overwrite result")
    journal = args.output.with_suffix(args.output.suffix + ".events.jsonl")
    require(not journal.exists(), "refuse to overwrite journal")
    started = time.perf_counter()
    result = {"schema": "hepta.ndu.real-qwen3-small-cpu-interface-result.v1", "passed": False,
              "source_publication_commit": args.publication_commit, "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "public_weights_loaded": False, "original_cloud_request_touched": False,
              "original_cloud_gate_passed": False, "actual_tokenizer_model_composition_qualified": False,
              "monkey_patches": False, "dtypes": []}
    with journal.open("x", encoding="utf-8") as log:
        def event(kind, **facts):
            line = json.dumps({"event": kind, "elapsed_seconds": time.perf_counter() - started, **facts}, sort_keys=True)
            log.write(line + "\n"); log.flush(); os.fsync(log.fileno()); print(line, flush=True)
        try:
            before = source_binding()
            result["sources"] = before
            protocol = json.loads((HERE / "PROTOCOL.json").read_text())
            versions = {name: importlib.metadata.version(name) for name in ("torch", "numpy", "transformers", "tokenizers")}
            require(all(versions[k] == protocol["environment"][k] for k in versions), "pinned distribution differs")
            os.environ["CUDA_VISIBLE_DEVICES"] = ""
            import torch
            require(torch.__version__ == "2.14.1+cpu" and torch.version.cuda is None, "need exact CPU torch build")
            require(list(sys.version_info[:2]) == [3, 12], "need Python 3.12")
            torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
            result["environment"] = {"versions": versions, "python": platform.python_version(),
                                     "system": platform.system(), "machine": platform.machine(),
                                     "torch_cuda": torch.version.cuda, "threads": torch.get_num_threads()}
            helper, modules, original_gate = load_original()
            result["original_tensor_checks_cpu"] = original_gate.verify()
            require(result["original_tensor_checks_cpu"]["passed"], "original CPU tensor gate failed")
            event("unchanged_original_tensor_checks_completed")
            for name in protocol["extended_model"]["dtypes"]:
                result["dtypes"].append(qualify_dtype(torch, helper, modules, protocol, name, event))
            require(source_binding() == before, "source bytes changed during execution")
            result["source_bytes_unchanged"] = True
            result["passed"] = True
            event("qualification_completed")
        except BaseException as exc:
            message, trace = str(exc), traceback.format_exc()
            for old, new in ((str(ROOT), "<repository>"), (str(Path(sys.executable).parent.parent), "<isolated-environment>")):
                message, trace = message.replace(old, new), trace.replace(old, new)
            result["error"] = {"class": type(exc).__name__, "message": message, "traceback": trace}
            event("qualification_failed", error_class=type(exc).__name__, message=message)
        finally:
            result["wall_seconds"] = time.perf_counter() - started
            result["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            result["journal_sha256"] = identity(journal)["sha256"]
            raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
            with args.output.open("xb") as output:
                output.write(raw); output.flush(); os.fsync(output.fileno())
            print(json.dumps({"passed": result["passed"], "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "wall_seconds": result["wall_seconds"]}), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
