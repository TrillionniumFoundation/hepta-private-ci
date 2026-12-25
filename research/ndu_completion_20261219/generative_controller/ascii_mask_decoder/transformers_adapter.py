"""One-use, batch-one adapter for pinned Transformers; no model runs at import."""
from dataclasses import dataclass
import importlib.metadata as metadata
import math
import time

from mask_fsa import MaskFSA, current_caption_mask, require
from tokenizer_admission import EOS_IDS, TokenizerAdmission

TEMPERATURE = 0.7
SCORE_STAGE = "actual GenerateDecoderOnlyOutput.scores after ASCII mask, temperature, top_k, top_p"


@dataclass(frozen=True)
class CommittedPrefix:
    prompt_ids: tuple[int, ...]

    def __post_init__(self):
        require(1 <= len(self.prompt_ids) <= 1024, "prompt length is outside the fixed contract")
        require(all(type(value) is int and value >= 0 for value in self.prompt_ids), "invalid prompt IDs")

    def suffix(self, actual_ids):
        require(all(type(value) is int and value >= 0 for value in actual_ids), "invalid committed IDs")
        require(tuple(actual_ids[:len(self.prompt_ids)]) == self.prompt_ids,
                "generated sequence does not retain the bound prompt prefix")
        return tuple(actual_ids[len(self.prompt_ids):])


def check_legal_scores(values):
    require(values and all(math.isfinite(value) for value in values), "legal scores are empty or nonfinite")


def build_generation_config(token_limit):
    from transformers import GenerationConfig
    require(type(token_limit) is int and 1 <= token_limit <= 64, "invalid proven token bound")
    return GenerationConfig(
        do_sample=True, temperature=TEMPERATURE, top_k=20, top_p=0.8,
        num_beams=1, num_beam_groups=1, num_return_sequences=1,
        max_new_tokens=token_limit, min_length=0, min_new_tokens=0,
        eos_token_id=list(EOS_IDS), pad_token_id=EOS_IDS[-1], bos_token_id=EOS_IDS[0], use_cache=True,
        forced_bos_token_id=None, forced_eos_token_id=None, forced_decoder_ids=None,
        bad_words_ids=None, force_words_ids=None, constraints=None,
        suppress_tokens=None, begin_suppress_tokens=None, sequence_bias=None,
        no_repeat_ngram_size=0, repetition_penalty=1.0, stop_strings=None, max_time=None,
        token_healing=False, remove_invalid_values=False, renormalize_logits=False,
        watermarking_config=None, guidance_scale=None, penalty_alpha=None,
        dola_layers=None, prompt_lookup_num_tokens=None, return_dict_in_generate=True,
        output_scores=True, output_logits=False,
    )


class MaskLogitsProcessor:
    """Replay actual committed IDs; mask before the fixed sampling warpers."""

    def __init__(self, machine, prefix):
        self.machine, self.prefix = machine, prefix

    def __call__(self, input_ids, scores):
        import torch
        require(input_ids.ndim == 2 and input_ids.shape[0] == 1, "only one committed sequence is supported")
        require(scores.ndim == 2 and scores.shape[0] == 1 and torch.is_floating_point(scores),
                "invalid model score shape or dtype")
        suffix = self.prefix.suffix(input_ids[0].tolist())
        allowed = self.machine.allowed_token_ids(suffix)
        require(allowed and max(allowed) < scores.shape[1], "allowed token lies outside the model logits")
        index = torch.tensor(allowed, dtype=torch.long, device=scores.device)
        legal = scores[0].index_select(0, index).to(torch.float32)
        check_legal_scores(legal.tolist())
        require(torch.isfinite(legal/TEMPERATURE).all().item(), "temperature scaling makes legal scores nonfinite")
        masked = torch.full(scores.shape, -torch.inf, dtype=torch.float32, device=scores.device)
        masked[0, index] = legal
        return masked


class PreparedDecode:
    """Prepare before durable caller intent; dispatch once and report synchronization."""

    def __init__(self, model, tokenizer, admission: TokenizerAdmission, prompt_inputs, damaged, seed):
        import torch
        require(metadata.version("transformers") == "4.51.3", "generation library version changed")
        current_caption_mask(damaged)
        require(type(seed) is int and 0 <= seed < 2**63, "invalid predeclared seed")
        admission.verify_binding(tokenizer)
        require(admission.eos_ids == EOS_IDS, "the fixed model EOS contract is required")
        require(type(model).__module__ == "transformers.models.qwen3.modeling_qwen3"
                and type(model).__name__ == "Qwen3ForCausalLM", "unexpected model implementation")
        require(model.config.model_type == "qwen3" and model.config.is_encoder_decoder is False
                and model.training is False, "a fixed eval-mode Qwen3 decoder is required")
        require(set(prompt_inputs) == {"input_ids", "attention_mask"}, "unsupported model input fields")
        ids, attention = prompt_inputs["input_ids"], prompt_inputs["attention_mask"]
        require(torch.is_tensor(ids) and ids.ndim == 2 and ids.shape[0] == 1 and ids.dtype == torch.long,
                "expected one integer-token prompt")
        require(torch.is_tensor(attention) and attention.shape == ids.shape and attention.device == ids.device
                and (attention == 1).all().item(), "only an unpadded single prompt is supported")
        self.prefix = CommittedPrefix(tuple(ids[0].tolist()))
        require(max(self.prefix.prompt_ids) < model.config.vocab_size, "prompt ID exceeds the model vocabulary")
        self.machine = MaskFSA(damaged, admission.table, admission.eos_ids)
        require(max((*admission.table.payloads, *admission.eos_ids)) < model.config.vocab_size,
                "admitted token ID exceeds the model vocabulary")
        require(len(self.prefix.prompt_ids)+self.machine.maximum_new_tokens <= model.config.max_position_embeddings,
                "prompt plus proven generation bound exceeds model context")
        self._model, self._tokenizer, self._admission = model, tokenizer, admission
        self._inputs = {name: value.detach().clone() for name, value in prompt_inputs.items()}
        self._configuration = build_generation_config(self.machine.maximum_new_tokens)
        self._seed, self._used = seed, False
        self._state = {"model_dispatch_started": False, "model_generate_returned": False,
                       "synchronized_completed": False, "output_validated": False}

    @property
    def execution_state(self):
        return dict(self._state)

    @property
    def generation_configuration(self):
        return self._configuration.to_dict()

    def generate(self, on_synchronized):
        """No retry/fallback. The callback persists physical completion before decode."""
        import torch
        from transformers import LogitsProcessorList
        from uncertainty_observation import ARITHMETIC, step_statistics
        require(not self._used, "a prepared decode cannot dispatch twice")
        require(callable(on_synchronized), "a durable synchronization callback is required")
        self._used = True
        self._admission.verify_binding(self._tokenizer)
        require(self._model.training is False, "model left eval mode after preparation")
        processor = MaskLogitsProcessor(self.machine, self.prefix)
        torch.manual_seed(self._seed)
        device = self._inputs["input_ids"].device
        if device.type == "cuda":
            torch.cuda.manual_seed_all(self._seed)
        self._state["model_dispatch_started"] = True
        with torch.inference_mode():
            generated = self._model.generate(**self._inputs, generation_config=self._configuration,
                                             logits_processor=LogitsProcessorList([processor]), synced_gpus=False,
                                             use_model_defaults=False)
        self._state["model_generate_returned"] = True
        if device.type == "cuda":
            torch.cuda.synchronize(device)
        self._state["synchronized_completed"] = True
        on_synchronized(self.execution_state)
        sequences = generated.sequences
        require(sequences.ndim == 2 and sequences.shape[0] == 1, "generation returned multiple sequences")
        token_ids = self.prefix.suffix(sequences[0].tolist())
        self.machine.complete(token_ids)
        require(isinstance(generated.scores, tuple) and len(generated.scores) == len(token_ids),
                "returned scores are not aligned with actual generated token IDs")
        dense_scores = list(generated.scores)
        del sequences, generated
        reduced_at = time.perf_counter()
        observations = []
        for index, selected in enumerate(token_ids):
            scores = dense_scores[index]
            require(scores.ndim == 2 and scores.shape[0] == 1 and scores.dtype == torch.float32,
                    "expected one actual binary32 post-warper score row")
            row = scores[0]
            require((torch.isfinite(row) | torch.isneginf(row)).all().item(),
                    "returned scores contain NaN or positive infinity")
            finite = torch.isfinite(row).nonzero().flatten()
            support = finite.tolist()
            require(set(support) <= set(self.machine.allowed_token_ids(token_ids[:index])),
                    "returned finite score support violates the mask")
            values = row.index_select(0, finite).to(device="cpu", dtype=torch.float64).tolist()
            statistics = step_statistics(support, values, selected)
            observations.append({"step_index": index, "selected_token_id": selected,
                                 "is_eos": selected in self.machine.eos_ids,
                                 "score_stage": SCORE_STAGE,
                                 "support_token_ids": support, "post_warper_scores": values, **statistics})
            dense_scores[index] = None
            del scores, row, finite
        del dense_scores
        reduction_seconds = time.perf_counter()-reduced_at
        validation_started = time.perf_counter()
        raw = self._admission.complete(self._tokenizer, self.machine, token_ids)
        validation_seconds = time.perf_counter()-validation_started
        self._state["output_validated"] = True
        return {"schema": "hepta.ndu.ascii-mask-decoded-output.v1", "raw_text": raw,
                "output_token_ids": list(token_ids), "output_token_count": len(token_ids),
                "output_ascii_bytes": len(raw), "seed": self._seed, "terminal_eos_id": token_ids[-1],
                "maximum_new_tokens": self.machine.maximum_new_tokens,
                "postprocessing_applied": False, "projection_applied": False,
                "token_observations": observations,
                "score_stage": SCORE_STAGE,
                "normalization_arithmetic": ARITHMETIC,
                "score_reduction_wall_seconds": reduction_seconds,
                "whole_output_validation_wall_seconds": validation_seconds,
                "execution_state": self.execution_state,
                "tokenizer_admission_contract_sha256": self._admission._contract_sha256}
