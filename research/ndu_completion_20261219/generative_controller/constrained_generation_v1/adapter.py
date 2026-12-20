"""Pinned Transformers interface for the existing admitted ASCII-mask FSA.

The model receives only its prompt and previously committed token IDs. The
sampling constraint is evaluated before temperature/top-k/top-p processing.
This module imports Torch and Transformers only inside their actual boundary.
"""
import importlib.metadata as metadata

from mask_fsa import MaskFSA, current_caption_mask, require


class MaskTokenProcessor:
    """Bind an immutable prompt and recompute state from committed tokens."""

    def __init__(self, damaged, table, eos_ids, prompt_ids):
        current_caption_mask(damaged)
        require(isinstance(prompt_ids, (list, tuple)) and 0 < len(prompt_ids) <= 1024,
                "one nonempty prompt of at most 1024 tokens is required")
        require(all(type(value) is int and value >= 0 for value in prompt_ids),
                "prompt token IDs must be nonnegative integers")
        self.prompt_ids = tuple(prompt_ids)
        self.machine = MaskFSA(damaged, table, eos_ids)

    def committed(self, whole_ids):
        require(isinstance(whole_ids, (list, tuple)), "token sequence must be explicit")
        require(tuple(whole_ids[:len(self.prompt_ids)]) == self.prompt_ids,
                "prompt token prefix changed during generation")
        return whole_ids[len(self.prompt_ids):]

    def allowed_for(self, whole_ids):
        return self.machine.allowed_token_ids(self.committed(whole_ids))

    def __call__(self, input_ids, scores):
        import torch
        require(input_ids.ndim == 2 and input_ids.shape[0] == 1,
                "constraint requires batch size one")
        require(scores.ndim == 2 and scores.shape[0] == 1 and scores.is_floating_point(),
                "one floating-point logits row is required")
        require(input_ids.dtype == torch.long, "committed token IDs must be int64")
        ids = self.allowed_for(input_ids[0].tolist())
        require(ids and max(ids) < scores.shape[1], "legal token IDs exceed the logits vocabulary")
        indices = torch.tensor(ids, dtype=torch.long, device=scores.device)
        legal = scores[0].index_select(0, indices)
        require(bool(torch.isfinite(legal).all()), "nonfinite legal logits")
        result = torch.full_like(scores, -float("inf"))
        result[0].index_copy_(0, indices, legal)
        return result


def generation_config(machine, eos_ids):
    """Build from defaults, so a model's inherited forcing rules cannot interfere."""
    require(metadata.version("transformers") == "4.51.3", "pinned Transformers required")
    from transformers import GenerationConfig
    return GenerationConfig(
        do_sample=True, temperature=0.7, top_k=20, top_p=0.8,
        num_beams=1, num_beam_groups=1, num_return_sequences=1,
        max_new_tokens=machine.maximum_new_tokens, min_length=0, min_new_tokens=0,
        eos_token_id=list(eos_ids), pad_token_id=eos_ids[0], bos_token_id=None,
        use_cache=True, return_dict_in_generate=False, output_scores=False,
        repetition_penalty=1.0, encoder_repetition_penalty=1.0,
        no_repeat_ngram_size=0, encoder_no_repeat_ngram_size=0,
        bad_words_ids=None, force_words_ids=None, constraints=None,
        forced_bos_token_id=None, forced_eos_token_id=None,
        suppress_tokens=None, begin_suppress_tokens=None, sequence_bias=None,
        exponential_decay_length_penalty=None, stop_strings=None,
        watermarking_config=None, remove_invalid_values=False,
        renormalize_logits=False, token_healing=False,
    )


def prompt_text(damaged):
    current_caption_mask(damaged)
    return ("Restore a short English kitchen-action caption. Each underscore is exactly one missing character. "
            "Preserve every visible character, every space, and the exact character count. "
            "Return only the completed caption, with no explanation or quotation marks.\nDamaged caption: "
            + damaged)


def prepare(tokenizer, admission, damaged, device):
    """Admission and output grammar are checked before dispatch to the decoder."""
    admission.verify_binding(tokenizer)
    text = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt_text(damaged)}], tokenize=False,
        add_generation_prompt=True, enable_thinking=False,
    )
    encoded = tokenizer(text, return_tensors="pt").to(device)
    require(encoded["input_ids"].shape[0] == 1, "one encoded prompt required")
    processor = MaskTokenProcessor(damaged, admission.table, admission.eos_ids,
                                   encoded["input_ids"][0].tolist())
    return encoded, processor, generation_config(processor.machine, admission.eos_ids)


def complete(tokenizer, admission, processor, generated):
    require(generated.ndim == 2 and generated.shape[0] == 1, "one generated sequence required")
    ids = processor.committed(generated[0].tolist())
    return admission.complete(tokenizer, processor.machine, ids), ids


def verify_torch_boundary():
    """Exercise the actual tensor mask and pinned warper order without model calls."""
    import torch
    from transformers import LogitsProcessorList
    from transformers.generation.logits_process import (
        TemperatureLogitsWarper, TopKLogitsWarper, TopPLogitsWarper,
    )
    from mask_fsa import ConstraintError, TokenBytes
    table = TokenBytes({0: b"a", 1: b"b", 2: b"c", 3: b"d", 4: b"ab", 5: b"cd"})
    processor = MaskTokenProcessor("a_c_", table, [6], [91, 92])
    prompt = torch.tensor([[91, 92]], dtype=torch.long)
    scores = torch.tensor([[1.0, 99.0, 2.0, 98.0, 3.0, 97.0, 100.0]])
    masked = processor(prompt, scores)
    require(torch.equal(torch.isfinite(masked), torch.tensor([[True, False, False, False, True, False, False]])),
            "tensor mask offered an illegal prefix")
    warped = LogitsProcessorList([processor, TemperatureLogitsWarper(0.7),
                                 TopKLogitsWarper(20), TopPLogitsWarper(0.8)])(prompt, scores)
    require(bool(torch.isfinite(warped).any()), "sampling warpers removed all legal scores")
    require(not bool(torch.isfinite(warped[0, [1, 2, 3, 5, 6]]).any()), "warper restored an illegal score")
    terminal = processor(torch.tensor([[91, 92, 4, 5]]), scores)
    require(torch.equal(torch.isfinite(terminal), torch.tensor([[False, False, False, False, False, False, True]])),
            "terminal state did not offer only EOS")
    rejected = 0
    for change in (float("nan"), float("inf"), -float("inf")):
        invalid = scores.clone()
        invalid[0, 0] = change
        try:
            processor(prompt, invalid)
        except ConstraintError:
            rejected += 1
    require(rejected == 3, "nonfinite legal logits were accepted")
    return {"passed": True, "actual_torch_tensor_mask": True,
            "sampling_warper_order_checked": True, "terminal_eos_checked": True,
            "nonfinite_cases_rejected": rejected, "model_calls": 0}
