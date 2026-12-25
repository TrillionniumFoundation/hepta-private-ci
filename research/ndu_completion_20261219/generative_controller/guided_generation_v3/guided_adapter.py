"""Qwen logits plus an absolute finite-guide log-h approximation."""
import math
import time

from adapter import MaskTokenProcessor, generation_config, prompt_text
from mask_fsa import current_caption_mask, require
from lookahead import BackwardLookahead


class GuidedMaskTokenProcessor(MaskTokenProcessor):
    def __init__(self, damaged, table, eos_ids, prompt_ids, guide, temperature=0.7):
        super().__init__(damaged, table, eos_ids, prompt_ids)
        require(guide.mask == self.machine.mask, "guide and FSA masks differ")
        require(temperature == 0.7, "frozen guidance temperature required")
        self.guide, self.temperature = guide, temperature
        self.step_observations = []
        self.processor_wall_seconds = 0.0

    def candidate_log_h(self, whole_ids):
        committed = self.committed(whole_ids)
        offered = self.machine.allowed_token_ids(committed)
        prefix = b"".join(self.machine.tokens.payloads[token] for token in committed)
        values = tuple(self.guide.terminal(prefix) if token in self.machine.eos_ids
                       else self.guide.after(prefix, self.machine.tokens.payloads[token])
                       for token in offered)
        require(all(math.isfinite(value) for value in values), "nonfinite candidate continuation")
        return offered, values, prefix

    def __call__(self, input_ids, scores):
        import torch
        started = time.perf_counter()
        require(input_ids.ndim == 2 and input_ids.shape[0] == 1 and input_ids.dtype == torch.long,
                "one int64 prefix required")
        require(scores.ndim == 2 and scores.shape[0] == 1 and scores.is_floating_point(),
                "one floating logits row required")
        offered, values, prefix = self.candidate_log_h(input_ids[0].tolist())
        require(offered and max(offered) < scores.shape[1], "legal token exceeds logits vocabulary")
        indices = torch.tensor(offered, dtype=torch.long, device=scores.device)
        legal = scores[0].index_select(0, indices)
        require(bool(torch.isfinite(legal).all()), "nonfinite base legal logits")
        bias = torch.tensor(values, dtype=scores.dtype, device=scores.device)*self.temperature
        guided = legal+bias
        require(bool(torch.isfinite(guided).all()), "nonfinite guided legal logits")
        result = torch.full_like(scores, -float("inf"))
        result[0].index_copy_(0, indices, guided)
        self.step_observations.append({
            "step": len(self.step_observations), "byte_position": len(prefix),
            "context_id": self.guide.context(prefix),
            "absolute_current_log_h": self.guide.after(prefix, b""),
            "candidate_count": len(offered), "minimum_next_log_h": min(values),
            "maximum_next_log_h": max(values), "temperature_multiplier": self.temperature,
        })
        self.processor_wall_seconds += time.perf_counter()-started
        return result

    def completion_evidence(self, ids):
        require(len(ids) == len(self.step_observations), "generation step trace count differs")
        prefix, selected = b"", []
        for token, observation in zip(ids, self.step_observations):
            value = (self.guide.terminal(prefix) if token in self.machine.eos_ids
                     else self.guide.after(prefix, self.machine.tokens.payloads[token]))
            require(observation["byte_position"] == len(prefix)
                    and observation["context_id"] == self.guide.context(prefix),
                    "observed guidance prefix differs from committed output")
            selected.append(value)
            if token not in self.machine.eos_ids:
                prefix += self.machine.tokens.payloads[token]
        return {"guide": self.guide.receipt, "steps": self.step_observations,
                "selected_token_next_log_h": selected,
                "processor_wall_seconds": self.processor_wall_seconds}


def prepare_guided(tokenizer, admission, damaged, log_prob, device):
    admission.verify_binding(tokenizer)
    current_caption_mask(damaged)
    text = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt_text(damaged)}], tokenize=False,
        add_generation_prompt=True, enable_thinking=False,
    )
    encoded = tokenizer(text, return_tensors="pt").to(device)
    before = time.perf_counter()
    guide = BackwardLookahead(log_prob, damaged)
    lookahead_seconds = time.perf_counter()-before
    processor = GuidedMaskTokenProcessor(damaged, admission.table, admission.eos_ids,
                                        encoded["input_ids"][0].tolist(), guide)
    return encoded, processor, generation_config(processor.machine, admission.eos_ids), lookahead_seconds


def verify_guided_torch_boundary():
    import torch
    import numpy as np
    from transformers.generation.logits_process import TemperatureLogitsWarper
    from mask_fsa import TokenBytes
    alphabet = "abcd "
    k = len(alphabet)
    random = np.random.default_rng(31)
    prob = random.random(((k+1)**2, k))+0.1
    prob /= prob.sum(axis=1, keepdims=True)
    guide = BackwardLookahead(np.log(prob), "a_c_", alphabet)
    table = TokenBytes({0: b"a", 1: b"ab", 2: b"abc", 3: b"abcd", 4: b"b", 5: b"c", 6: b"d"})
    processor = GuidedMaskTokenProcessor("a_c_", table, [7], [91], guide)
    prompt = torch.tensor([[91]], dtype=torch.long)
    scores = torch.tensor([[0.2, 0.3, 0.4, 0.5, 99., 99., 99., 99.]], dtype=torch.float64)
    masked = processor(prompt, scores)
    warped = TemperatureLogitsWarper(0.7)(prompt, masked)
    offered, values, _ = processor.candidate_log_h([91])
    expected = scores[0, list(offered)]/0.7 + torch.tensor(values, dtype=torch.float64)
    require(torch.allclose(warped[0, list(offered)], expected, atol=2e-12, rtol=0),
            "temperature-scaled absolute guidance differs")
    require(not bool(torch.isfinite(warped[0, [4, 5, 6, 7]]).any()), "guidance restored illegal tokens")
    terminal = processor(torch.tensor([[91, 3]], dtype=torch.long), scores)
    require(torch.equal(torch.isfinite(terminal), torch.tensor([[False, False, False, False, False, False, False, True]])),
            "guided terminal must offer only EOS")
    require(terminal[0, 7] == scores[0, 7], "terminal h must contribute zero log bias")
    return {"passed": True, "actual_torch_temperature_scaling": True,
            "different_byte_length_candidates_checked": True,
            "absolute_scale_checked": True, "terminal_eos_checked": True, "model_calls": 0}
