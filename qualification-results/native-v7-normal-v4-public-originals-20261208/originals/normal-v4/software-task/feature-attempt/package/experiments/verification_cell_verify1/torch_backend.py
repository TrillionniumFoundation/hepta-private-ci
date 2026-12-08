"""Pinned, local PyTorch inference with an explicitly declared device."""

import importlib.metadata
import inspect
import math
from pathlib import Path

from .model_backend import normalized_yes, pinned_assets
from .model_protocol import DECODER, LIMITS, digest, file_sha, messages


def candidate_ids(tokenizer):
    candidates = [tokenizer.encode(label, add_special_tokens=False) for label in DECODER["candidates"]]
    if any(not ids or len(ids) > 8 for ids in candidates) or candidates[0] == candidates[1]:
        raise ValueError("invalid candidate tokenization")
    if any(a == b[:len(a)] for a, b in ((candidates[0], candidates[1]), (candidates[1], candidates[0]))):
        raise ValueError("candidate token sequences must be prefix-free")
    return candidates


def sequence_log_probability(logits, prefix_length, candidate):
    """Sum every next-token log probability, including the first candidate token."""
    if prefix_length < 1 or not candidate or logits.shape[0] != prefix_length + len(candidate) - 1:
        raise ValueError("candidate and forward length mismatch")
    rows = logits[prefix_length - 1:].float().log_softmax(dim=-1)
    return sum(rows[index, token].item() for index, token in enumerate(candidate))


class TorchBackend:
    def __init__(self, journal, manifest, manifest_sha, device="cuda"):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if device not in ("cuda", "cpu"):
            raise ValueError("explicit cpu or cuda device required")
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("the cloud backend requires an actual CUDA device")
        self.torch, self.journal, self.models, self.device = torch, journal, {}, device
        torch.set_float32_matmul_precision("highest")
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        with journal.operation("asset_verification", {"manifest_sha256": manifest_sha}) as receipt:
            self.identities = pinned_assets(manifest, manifest_sha)
            receipt["identities"] = self.identities
            import json
            journal.write("asset_preparation_manifest.json", json.loads(Path(manifest).read_text()))
        dependencies = {name: importlib.metadata.version(name) for name in ("torch", "transformers", "tokenizers", "safetensors", "numpy")}
        sources = {}
        for key, identity in self.identities.items():
            with journal.operation("model_load", {"model": key, "base_sha256": identity["base_sha256"]}) as receipt:
                tokenizer = AutoTokenizer.from_pretrained(identity["directory"], local_files_only=True, trust_remote_code=False)
                model = AutoModelForCausalLM.from_pretrained(identity["directory"], local_files_only=True,
                    trust_remote_code=False, torch_dtype=torch.float32, attn_implementation="eager")
                model.requires_grad_(False).eval().to(device)
                if device == "cuda":
                    torch.cuda.synchronize()
                self.models[key] = (model, tokenizer)
                source = inspect.getsourcefile(type(model))
                sources[key] = {"class": type(model).__qualname__, "module_sha256": file_sha(source)}
                receipt.update(model_type=model.config.model_type, parameters=sum(p.numel() for p in model.parameters()), dtype="float32")
        self.runtime_identity = {"backend": "torch_"+device, "dependencies": dependencies,
            "device": {"name": torch.cuda.get_device_name(0) if device == "cuda" else "cpu", "cuda": torch.version.cuda},
            "model_sources": sources, "asset_manifest_sha256": manifest_sha, "models": self.identities,
            "dtype": "float32", "tf32": False, "attention": "eager"}
        journal.write("runtime_identity.json", self.runtime_identity)

    def _messages(self, view, role):
        return messages(view, role)

    def _prepare(self, key, role, view, context, kind):
        self.journal.consume(assessments=1)
        model, tokenizer = self.models[key]
        prompt = tokenizer.apply_chat_template(self._messages(view, role), tokenize=False, add_generation_prompt=True, enable_thinking=False)
        tokens = tokenizer.encode(prompt, add_special_tokens=False)
        if not tokens or len(tokens) > self.journal.limits["prompt_tokens"]:
            raise ValueError("prompt token limit")
        return model, tokenizer, tokens, {"inference_kind": kind, "model": key, "role": role, "context": context,
            "base_sha256": self.identities[key]["base_sha256"], "adapter_sha256": None,
            "view": view, "evidence_sha256": digest(view), "prompt": prompt, "prompt_sha256": digest(prompt),
            "prompt_token_ids": tokens, "prompt_tokens": len(tokens), "decoder": DECODER,
            "calibrated": False, "interpretation": "normalized candidate score"}

    def _forward(self, model, tokens, hidden=False):
        self.journal.consume(forward_passes=1, input_tokens=len(tokens))
        with self.torch.inference_mode():
            inputs = self.torch.tensor([tokens], dtype=self.torch.long, device=self.device)
            if hidden:
                result = model.model(input_ids=inputs, use_cache=False, return_dict=True).last_hidden_state[:, -1, :]
            else:
                result = model(input_ids=inputs, use_cache=False, return_dict=True).logits
            if self.device == "cuda":
                self.torch.cuda.synchronize()
            return result

    def score(self, key, role, view, context):
        with self.journal.operation("model_score", context) as receipt:
            model, tokenizer, tokens, detail = self._prepare(key, role, view, context, "yes_no_likelihood")
            receipt.update(detail)
            candidates = candidate_ids(tokenizer)
            if all(len(ids) == 1 for ids in candidates):
                last = self._forward(model, tokens)[0, -1].float().log_softmax(dim=-1)
                logs = [last[ids[0]].item() for ids in candidates]
            else:
                logs = [sequence_log_probability(self._forward(model, tokens + ids[:-1])[0], len(tokens), ids) for ids in candidates]
            receipt.update(candidate_token_ids=candidates, candidate_log_likelihoods=logs, score=normalized_yes(*logs))
            return {"score": receipt["score"], "operation_id": receipt["operation_id"],
                "base_sha256": receipt["base_sha256"], "adapter_sha256": None,
                "prompt_sha256": receipt["prompt_sha256"], "evidence_sha256": receipt["evidence_sha256"]}

    def features(self, view, context):
        with self.journal.operation("model_features", context) as receipt:
            model, _, tokens, detail = self._prepare("qwen", "neutral", view, context, "frozen_final_hidden")
            receipt.update(detail)
            vector = self._forward(model, tokens, hidden=True)[0].float().cpu().tolist()
            if not vector or any(not math.isfinite(value) for value in vector):
                raise ValueError("invalid model hidden state")
            receipt.update(feature_sha256=digest(vector), feature_dimension=len(vector))
            return {"values": vector, "operation_id": receipt["operation_id"], "base_sha256": receipt["base_sha256"],
                "prompt_sha256": receipt["prompt_sha256"], "evidence_sha256": receipt["evidence_sha256"]}
