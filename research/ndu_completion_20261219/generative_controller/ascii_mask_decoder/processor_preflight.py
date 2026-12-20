"""Actual pinned processor and tokenizer checks, using synthetic CPU scores only."""
import hashlib
import importlib.metadata as metadata

from mask_fsa import ConstraintError, MaskFSA, current_caption_mask, require
from transformers_adapter import CommittedPrefix, MaskLogitsProcessor, build_generation_config


def preflight_processor(tokenizer, admission, damaged_inputs, vocabulary_size):
    """Fail before weights or model calls; this is not neural-generation evidence."""
    import torch
    from types import SimpleNamespace
    from transformers import GenerationConfig, LogitsProcessorList
    from transformers.generation.utils import GenerationMixin
    from transformers.generation.logits_process import (
        TemperatureLogitsWarper, TopKLogitsWarper, TopPLogitsWarper,
    )
    from uncertainty_observation import step_statistics
    require(metadata.version("transformers") == "4.51.3", "processor library version changed")
    admission.verify_binding(tokenizer)
    require(type(vocabulary_size) is int and vocabulary_size > 0, "invalid model vocabulary size")
    require(max((*admission.table.payloads, *admission.eos_ids)) < vocabulary_size,
            "admitted IDs exceed model vocabulary")
    # Exercise the actual upstream merge method without constructing a model.
    model_defaults = GenerationConfig(transformers_version="4.51.3", do_sample=True,
        suppress_tokens=[0], stop_strings=["synthetic default stop"], min_p=0.1, renormalize_logits=True)
    shim = SimpleNamespace(generation_config=model_defaults)
    requested = build_generation_config(6)
    inherited, inherited_kwargs = GenerationMixin._prepare_generation_config(shim, requested)
    isolated, isolated_kwargs = GenerationMixin._prepare_generation_config(shim, requested, use_model_defaults=False)
    merge_fields = ("suppress_tokens", "stop_strings", "min_p", "renormalize_logits")
    require(all(getattr(inherited, field) == getattr(model_defaults, field) for field in merge_fields),
            "the positive-control model-default merge no longer matches pinned semantics")
    require(isolated.to_dict() == requested.to_dict() and not inherited_kwargs and not isolated_kwargs,
            "explicit use_model_defaults=False failed to isolate the declared generation settings")
    merge_guard = {"actual_upstream_method": "GenerationMixin._prepare_generation_config",
                   "use_model_defaults": False, "model_instantiated": False,
                   "positive_control_inherited_fields": list(merge_fields),
                   "isolated_configuration_equals_requested": True,
                   "decoder_start_token_id": "None in both configs; decoder-only model has no decoder-start input"}
    masks, configurations = [], {}
    for damaged in damaged_inputs:
        raw = current_caption_mask(damaged)
        machine = MaskFSA(damaged, admission.table, admission.eos_ids)
        config = build_generation_config(machine.maximum_new_tokens)
        require(config.get_generation_mode().value == "sample", "generation mode is not sampling")
        masks.append({"mask_sha256": hashlib.sha256(raw).hexdigest(), "input_bytes": len(raw),
                      "maximum_new_tokens": machine.maximum_new_tokens})
        configurations[str(machine.maximum_new_tokens)] = config.to_dict()
    require(masks, "no input masks were admitted")
    one_byte = {raw[0]: token for token, raw in admission.table.payloads.items() if len(raw) == 1}
    prefix = CommittedPrefix((admission.eos_ids[0],))
    scores = torch.arange(vocabulary_size, dtype=torch.float32, device="cpu").unsqueeze(0)
    warpers = LogitsProcessorList([TemperatureLogitsWarper(0.7), TopKLogitsWarper(20, min_tokens_to_keep=1),
                                  TopPLogitsWarper(0.8, min_tokens_to_keep=1)])
    observations, checked_positions = [], 0
    for damaged in ("a_ _", "'_ _'", "a_"*31+"a"):
        machine = MaskFSA(damaged, admission.table, admission.eos_ids)
        processor = MaskLogitsProcessor(machine, prefix)
        committed, support_counts = [], []
        for position in range(len(damaged)+1):
            actual = torch.tensor([prefix.prompt_ids+tuple(committed)], dtype=torch.long)
            masked = processor(actual, scores)
            allowed = machine.allowed_token_ids(committed)
            require(masked[0].isfinite().nonzero().flatten().tolist() == list(allowed),
                    "actual mask processor finite support differs from the FSA")
            final = warpers(actual, masked)
            support = final[0].isfinite().nonzero().flatten().tolist()
            require(support and set(support) <= set(allowed), "actual warpers destroyed legal support")
            probabilities = torch.softmax(final, dim=-1)
            require(probabilities.isfinite().all().item() and probabilities.sum().item() > 0,
                    "actual filtered softmax is not sampleable")
            statistics = step_statistics(support, final[0, support].to(torch.float64).tolist(), support[0])
            support_counts.append(statistics["finite_support_count"])
            checked_positions += 1
            if position == len(damaged):
                committed.append(support[0])
            else:
                # Exercise the longest legal path, not a claim that these IDs were sampled.
                byte = ord("a") if damaged[position] == "_" else ord(damaged[position])
                committed.append(one_byte[byte])
        raw = admission.complete(tokenizer, machine, committed)
        observations.append({"mask": damaged, "raw_text": raw, "committed_token_ids": committed,
                             "synthetic_path_tokens": len(committed), "finite_support_counts": support_counts})
    machine = MaskFSA("a_ _", admission.table, admission.eos_ids)
    processor = MaskLogitsProcessor(machine, prefix)
    original = torch.tensor([prefix.prompt_ids], dtype=torch.long)
    legal = machine.allowed_token_ids(())[0]
    negatives = 0
    for bad in (float("nan"), float("inf"), -float("inf")):
        altered = scores.clone()
        altered[0, legal] = bad
        try:
            processor(original, altered)
        except ConstraintError:
            negatives += 1
        else:
            raise ConstraintError("nonfinite legal score was accepted")
    for ids in ((admission.eos_ids[-1],), prefix.prompt_ids+(admission.eos_ids[0],)):
        try:
            processor(torch.tensor([ids], dtype=torch.long), scores)
        except ConstraintError:
            negatives += 1
        else:
            raise ConstraintError("changed prompt or premature EOS was accepted")
    return {"schema": "hepta.ndu.actual-processor-preflight.v1", "passed": True,
            "scope": "actual pinned CPU processor/warpers/tokenizer; synthetic scores and committed paths",
            "model_generate_calls": 0, "model_weight_loads": 0, "gpu_tensor_calls": 0,
            "libraries": {name: metadata.version(name) for name in ("torch", "transformers", "tokenizers")},
            "admitted_input_masks": masks, "generation_configurations_by_maximum_tokens": configurations,
            "model_default_merge_guard": merge_guard,
            "processor_positions_checked": checked_positions, "negative_rejections": negatives,
            "synthetic_longest_paths": observations}
