"""Rank-four output adapter with a frozen Qwen backbone and full FSA support.

Torch imports are deferred until cloud dependency admission. Sampling uses
detached realized logits; scores retain those same logits' small adapter graph.
"""
from dataclasses import dataclass
import hashlib
import json
import time
from adapter import prompt_text
from mask_fsa import Cursor, MaskFSA, current_caption_mask, require


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def install_head(model, rank, seed, std):
    import torch
    from torch import nn
    require(rank == 4 and std == .02, "fixed adapter initialization required")
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    base = model.get_output_embeddings()

    class RankFourHead(nn.Module):
        def __init__(self):
            super().__init__()
            self.base = base
            generator = torch.Generator(device="cpu").manual_seed(seed)
            self.A = nn.Parameter((torch.randn(rank, base.in_features, generator=generator,
                                               dtype=torch.float32)*std).to(base.weight.device))
            self.B = nn.Parameter(torch.zeros(base.out_features, rank, dtype=torch.float32,
                                              device=base.weight.device))

        def legal_logits(self, hidden, base_legal_logits, legal_ids):
            require(not hidden.requires_grad and not base_legal_logits.requires_grad,
                    "frozen features unexpectedly require gradients")
            low = torch.nn.functional.linear(hidden.float(), self.A)
            delta = torch.nn.functional.linear(low, self.B.index_select(0, legal_ids)).reshape(-1)
            return base_legal_logits + delta

        def forward(self, hidden):
            with torch.no_grad():
                base_logits = self.base(hidden).float()
            return base_logits + torch.nn.functional.linear(
                torch.nn.functional.linear(hidden.float(), self.A), self.B)

    head = RankFourHead()
    model.set_output_embeddings(head)
    model.eval()
    require([name for name, p in model.named_parameters() if p.requires_grad]
            == ["lm_head.A", "lm_head.B"], "only A/B may be trainable")
    require(not model.model.training and not model.training, "backbone must remain in eval mode")
    return head


def state_cpu(head):
    return {name: getattr(head, name).detach().cpu().contiguous().clone() for name in ("A", "B")}


def load_state(head, state):
    import torch
    require(set(state) == {"A", "B"}, "checkpoint must contain exactly A/B")
    with torch.no_grad():
        for name in ("A", "B"):
            target, source = getattr(head, name), state[name]
            require(tuple(target.shape) == tuple(source.shape) and source.dtype == torch.float32,
                    "adapter tensor identity differs")
            require(bool(torch.isfinite(source).all()), "nonfinite adapter checkpoint")
            target.copy_(source.to(target.device))


def tensor_state_digest(state):
    digest = hashlib.sha256()
    for name in sorted(state):
        value = state[name].detach().cpu().contiguous()
        header = json.dumps([name, str(value.dtype), list(value.shape)], separators=(",", ":")).encode()
        digest.update(len(header).to_bytes(8, "little")); digest.update(header)
        digest.update(value.numpy().tobytes(order="C"))
    return digest.hexdigest()


def frozen_parameter_digest(model):
    digest, count = hashlib.sha256(), 0
    for name, value in model.named_parameters():
        if name in ("lm_head.A", "lm_head.B"):
            continue
        require(not value.requires_grad, "base parameter is trainable")
        header = json.dumps([name, str(value.dtype), list(value.shape)], separators=(",", ":")).encode()
        digest.update(len(header).to_bytes(8, "little")); digest.update(header)
        digest.update(value.detach().cpu().contiguous().numpy().tobytes(order="C"))
        count += value.numel()
    return {"sha256": digest.hexdigest(), "unique_parameter_count": count,
            "encoding": "named_parameters traversal; length-prefixed JSON header; native little-endian tensor bytes"}


def frozen_versions(model):
    return {name: (id(value), value._version) for name, value in model.named_parameters()
            if name not in ("lm_head.A", "lm_head.B")}


@dataclass(frozen=True)
class PreparedContext:
    packet_index: int
    split: str
    damaged: str
    prompt_ids: tuple
    rendered_prompt_sha256: str
    machine: object


class PhaseBinding:
    """Phase-owned tokenizer, with full checks at boundaries and per-path decode.

    Prompt encoding finishes before calls; this source never mutates tokenizer
    definitions. Table payloads are immutable. Full backend serialization is
    repeated at phase and branch boundaries; every path still uses real decode.
    """
    def __init__(self, tokenizer, admission, packets):
        self.tokenizer, self.admission = tokenizer, admission
        self.table, self.eos_ids = admission.table, tuple(admission.eos_ids)
        admission.verify_binding(tokenizer)
        self.contexts = {}
        for packet in packets:
            index, damaged = packet["packet_index"], packet["damaged_text"]
            require(index not in self.contexts, "duplicate context")
            require(sha(current_caption_mask(damaged)) == packet["input_sha256"], "mask identity differs")
            rendered = tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt_text(damaged)}], tokenize=False,
                add_generation_prompt=True, enable_thinking=False)
            encoded = tokenizer(rendered, add_special_tokens=True)["input_ids"]
            require(0 < len(encoded) <= 1024 and all(type(x) is int for x in encoded), "bad prompt IDs")
            machine = MaskFSA(damaged, self.table, self.eos_ids)
            self.contexts[index] = PreparedContext(index, packet["experimental_split"], damaged,
                                                    tuple(encoded), sha(rendered.encode()), machine)
        self.check()

    def check(self):
        self.admission.verify_binding(self.tokenizer)
        require(self.admission.table is self.table and tuple(self.admission.eos_ids) == self.eos_ids,
                "phase token table or EOS binding changed")
        for context in self.contexts.values():
            require(context.machine.tokens is self.table
                    and context.machine.eos_ids == frozenset(self.eos_ids), "phase FSA binding changed")
        return {"full_live_contract_verified": True, "context_count": len(self.contexts),
                "contract_sha256": self.admission.receipt["definition"]["contract_sha256"]}

    def complete(self, context, ids):
        require(self.contexts[context.packet_index] is context, "unbound context")
        require(self.tokenizer is self.admission._tokenizer and context.machine.tokens is self.table,
                "phase tokenizer identity changed")
        expected = context.machine.complete(ids)
        plain = self.tokenizer.decode(ids[:-1], skip_special_tokens=False,
                                       clean_up_tokenization_spaces=False)
        terminal = self.tokenizer.decode(ids, skip_special_tokens=True,
                                          clean_up_tokenization_spaces=False)
        require(plain == terminal == expected, "whole output decode differs from admitted bytes")
        return expected

    def canonical_tokens(self, context, target):
        require(context.split == "train", "canonical targets are train-only")
        ids = self.tokenizer.encode(target, add_special_tokens=False) + [151645]
        require(self.complete(context, ids) == target, "canonical target tokenization is not FSA-admitted")
        return ids


def frozen_feature(model, head, input_ids, past, sequence_length, legal_ids):
    import torch
    device = head.A.device
    with torch.no_grad():
        output = model.model(input_ids=torch.tensor([input_ids], dtype=torch.long, device=device),
                             attention_mask=torch.ones((1, sequence_length), dtype=torch.long, device=device),
                             past_key_values=past, use_cache=True, return_dict=True)
        hidden = output.last_hidden_state[:, -1, :].detach().clone()
        indices = torch.tensor(legal_ids, dtype=torch.long, device=device)
        base = head.base(hidden).reshape(-1).float().index_select(0, indices).detach()
    require(bool(torch.isfinite(hidden).all()) and bool(torch.isfinite(base).all()), "nonfinite frozen features")
    return {"hidden": hidden, "base": base, "indices": indices}, output.past_key_values


def canonical_features(model, head, binding, context, target):
    """One frozen incremental feature path, reused by teacher-forced updates."""
    ids = binding.canonical_tokens(context, target)
    cursor, past, feed = Cursor(), None, list(context.prompt_ids)
    sequence_length, features = len(feed), []
    for token in ids:
        legal = context.machine._allowed[cursor.position]
        require(token in legal, "canonical token is outside legal softmax")
        feature, past = frozen_feature(model, head, feed, past, sequence_length, legal)
        feature["chosen_index"] = legal.index(token)
        feature["token_id"] = token
        features.append(feature)
        cursor = context.machine.advance(cursor, token)
        feed, sequence_length = [token], sequence_length+1
    require(cursor.ended, "canonical path lacks EOS")
    return features, {"packet_index": context.packet_index, "canonical_ids": ids,
                       "output_token_count": len(ids), "input_token_count": len(context.prompt_ids),
                       "backbone_forward_calls": len(ids),
                       "backbone_input_tokens": len(context.prompt_ids)+len(ids)-1,
                       "includes_eos": True,
                       "target_tokenization_is_canonical_not_byte_marginal": True}


def teacher_path_logq(head, features):
    import torch
    terms = [torch.log_softmax(head.legal_logits(f["hidden"], f["base"], f["indices"]).double(), dim=0)
             [f["chosen_index"]] for f in features]
    return torch.stack(terms).sum()


def rollout(model, head, binding, context, seed, retain_gradient, progress_callback=None):
    """All legal tokens, T=1; keep precisely the logits used for sampling."""
    import torch
    device = head.A.device
    generator = torch.Generator(device=device).manual_seed(seed)
    cursor, past, feed = Cursor(), None, list(context.prompt_ids)
    sequence_length, ids, selected_logits, steps = len(feed), [], [], []
    before_version = (head.A._version, head.B._version)
    started = time.perf_counter()
    for step_index in range(context.machine.maximum_new_tokens):
        legal = context.machine._allowed[cursor.position]
        require(legal, "empty legal sampling support")
        feature, past = frozen_feature(model, head, feed, past, sequence_length, legal)
        with torch.set_grad_enabled(retain_gradient):
            logits = head.legal_logits(feature["hidden"], feature["base"], feature["indices"])
        require(bool(torch.isfinite(logits).all()), "nonfinite legal adapter logits")
        log_probs = torch.log_softmax(logits.detach().double(), dim=0)
        probabilities = log_probs.exp()
        require(bool(torch.isfinite(probabilities).all()) and bool((probabilities > 0).all()),
                "legal full-support probability underflow")
        chosen = int(torch.multinomial(probabilities, 1, generator=generator).item())
        token = legal[chosen]
        selected_logits.append((logits, chosen, float(log_probs[chosen].item())))
        steps.append({"step": step_index, "byte_position": cursor.position,
                      "legal_token_count": len(legal),
                      "legal_ids_sha256": sha(json.dumps(list(legal), separators=(",", ":")).encode()),
                      "chosen_id": token, "chosen_logit": float(logits.detach()[chosen].item()),
                      "log_normalizer": float(torch.logsumexp(logits.detach().double(), 0).item()),
                      "chosen_log_probability": float(log_probs[chosen].item()),
                      "minimum_legal_probability": float(probabilities.min().item())})
        ids.append(token)
        cursor = context.machine.advance(cursor, token)
        if progress_callback is not None:
            progress_callback(list(ids), steps[-1])
        if cursor.ended:
            break
        feed, sequence_length = [token], sequence_length+1
    require(cursor.ended and len(ids) <= context.machine.maximum_new_tokens, "incomplete bounded rollout")
    require(before_version == (head.A._version, head.B._version), "adapter changed during rollout")
    if device.type == "cuda":
        torch.cuda.synchronize()
    generation_seconds = time.perf_counter()-started
    verifying = time.perf_counter()
    raw_text = binding.complete(context, ids)
    row = {"packet_index": context.packet_index, "experimental_split": context.split,
           "seed": seed, "raw_text": raw_text, "raw_text_sha256": sha(raw_text.encode("ascii")),
           "damaged_input_sha256": sha(context.damaged.encode("ascii")),
           "output_token_ids": ids, "output_token_count": len(ids),
           "input_token_count": len(context.prompt_ids), "input_token_ids": list(context.prompt_ids),
           "rendered_prompt_sha256": context.rendered_prompt_sha256,
           "maximum_new_tokens": context.machine.maximum_new_tokens,
           "raw_bytes_verified": True, "postprocessing_applied": False, "eos_observed": True,
           "generation_call_wall_seconds": generation_seconds,
           "completion_verification_wall_seconds": time.perf_counter()-verifying,
           "backbone_forward_calls": len(ids),
           "backbone_input_tokens": len(context.prompt_ids)+len(ids)-1, "steps": steps,
           "sampled_path_log_probability": sum(s[2] for s in selected_logits),
           "policy": {"temperature": 1.0, "top_k": None, "top_p": None,
                      "all_FSA_legal_tokens": True, "normalizer_dtype": "float64",
                      "adapter_dtype": "float32", "base_logits_dtype": "float16_then_float32",
                      "manual_incremental_sampler": True, "transformers_generate_config_used": False}}
    return row, selected_logits


def committed_path_logq(selected_logits):
    """Evaluate only after all eight step-batch paths have been fixed."""
    import torch
    terms = [torch.log_softmax(logits.double(), dim=0)[chosen]
             for logits, chosen, observed in selected_logits]
    errors = [abs(float(term.detach().item())-observed)
              for term, (_, _, observed) in zip(terms, selected_logits)]
    require(max(errors, default=0.) <= 1e-12, "score differs from actual sampling probability")
    return torch.stack(terms).sum(), max(errors, default=0.)


def make_optimizer(head, plan):
    import torch
    require(plan["weight_decay"] == 0 and plan["learning_rate"] == .01, "fixed Adam required")
    optimizer = torch.optim.Adam([head.A, head.B], lr=plan["learning_rate"],
                                 betas=tuple(plan["betas"]), eps=plan["epsilon"], weight_decay=0)
    require(not optimizer.state, "branch optimizer must start empty")
    return optimizer


def update(head, optimizer, loss, clip):
    import torch
    require(bool(torch.isfinite(loss)), "nonfinite training objective")
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    require(all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in (head.A, head.B)),
            "missing or nonfinite adapter gradient")
    zero = all(bool((p.grad == 0).all()) for p in (head.A, head.B))
    old = state_cpu(head)
    norm = float(torch.nn.utils.clip_grad_norm_([head.A, head.B], max_norm=clip, error_if_nonfinite=True))
    clipped_norm = float(torch.sqrt(sum(p.grad.double().square().sum() for p in (head.A, head.B))))
    optimizer.step()
    new = state_cpu(head)
    delta = sum(float((new[k].double()-old[k].double()).square().sum()) for k in new)**.5
    require(all(bool(torch.isfinite(value).all()) for value in new.values()), "nonfinite updated adapter")
    return {"surrogate_value": float(loss.detach().item()), "gradient_l2_before_clip": norm,
            "gradient_l2_after_clip": clipped_norm, "clip_triggered": norm > clip,
            "gradient_exactly_zero": zero, "parameter_delta_l2": delta,
            "parameters_unchanged": delta == 0., "parameter_sha256_before": tensor_state_digest(old),
            "parameter_sha256_after": tensor_state_digest(new),
            "optimizer_steps": {name: float(optimizer.state[getattr(head, name)]["step"].item())
                                for name in ("A", "B")},
            "zero_gradient_can_move_from_existing_within_branch_adam_momentum": True}
