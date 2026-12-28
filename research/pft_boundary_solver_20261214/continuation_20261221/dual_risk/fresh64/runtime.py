"""Pinned eager CPU/F32 observation and reversible in-memory head installation.

Observation, teacher-prefix and greedy semantics follow the SHA-bound historical
probability_resume_v2 runner. No Torch import occurs until load_model is called.
"""
import hashlib
import time
import numpy as np
from evidence import array_record, exact_words


class ActualModel:
    def __init__(self, model, torch, deadline):
        self.model, self.torch, self.deadline = model, torch, deadline
        self.counter = {k: 0 for k in ("backbone_calls_started", "backbone_calls",
            "head_calls_started", "head_calls", "prompts_started", "prompts",
            "input_tokens_started", "input_tokens")}
        self.partial = None

    def state_digest(self, exclude_head=False):
        result = hashlib.sha256()
        for kind, pairs in [("parameter", self.model.named_parameters()),
                            ("buffer", self.model.named_buffers())]:
            for name, tensor in pairs:
                if exclude_head and kind == "parameter" and name == "embed_out.weight":
                    continue
                result.update((kind+name+str(tuple(tensor.shape))+str(tensor.dtype)).encode())
                result.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        return result.hexdigest()

    def observation(self, contexts):
        if time.monotonic() > self.deadline:
            raise TimeoutError("registered observation deadline reached")
        values = np.asarray(contexts, dtype=np.int64)
        if values.ndim == 1:
            values = values[None, :]
        if values.ndim != 2 or not values.size or np.any(values < 0) or np.any(values >= 50304):
            raise ValueError("bounded integer contexts required")
        ids = self.torch.from_numpy(values.copy())
        self.counter["backbone_calls_started"] += 1
        self.counter["prompts_started"] += len(values)
        self.counter["input_tokens_started"] += int(values.size)
        with self.torch.inference_mode():
            hidden = self.model.gpt_neox(input_ids=ids, attention_mask=self.torch.ones_like(ids),
                use_cache=False, return_dict=True).last_hidden_state[:, -1, :]
            self.counter["backbone_calls"] += 1
            self.counter["head_calls_started"] += 1
            logits = self.model.embed_out(hidden)
            self.counter["head_calls"] += 1
        self.counter["prompts"] += len(values)
        self.counter["input_tokens"] += int(values.size)
        hidden, logits = hidden.numpy().copy(), logits.numpy().copy()
        if (hidden.shape != (len(values), 128) or logits.shape != (len(values), 50304)
                or hidden.dtype != np.float32 or logits.dtype != np.float32
                or not np.isfinite(hidden).all() or not np.isfinite(logits).all()):
            raise FloatingPointError("actual observation shape/dtype/finiteness differs")
        return hidden, logits

    def sequence(self, rows, kind):
        self.partial = {"kind": kind, "pairs": []}
        for row in rows:
            self.partial["pairs"].append(self.observation(row))
        pairs = self.partial["pairs"]
        result = np.concatenate([p[0] for p in pairs]), np.concatenate([p[1] for p in pairs])
        self.partial = None
        return result

    def panel(self, contexts):
        return self.sequence([contexts[i:i+16] for i in range(0, len(contexts), 16)], "panel")

    def teacher(self, prompt, targets):
        return self.sequence([np.r_[prompt, targets[:i]] for i in range(len(targets))], "teacher")

    def greedy(self, prompt, targets, eos):
        trace = self.partial = {"kind": "greedy", "pairs": [], "generated": [], "margins": []}
        for target in targets:
            pair = self.observation(np.r_[prompt, trace["generated"]])
            trace["pairs"].append(pair)
            row = pair[1][0].astype(float)
            token = int(row.argmax())
            rivals = row.copy()
            rivals[target] = -np.inf
            trace["generated"].append(token)
            trace["margins"].append(float(row[target]-rivals.max()))
            if token != target or token == eos:
                break
        result = dict(generated_tokens=trace["generated"], target_margins=trace["margins"],
                      exact_sequence_including_eos=trace["generated"] == targets.tolist())
        self.partial = None
        return result

    def partial_arrays(self):
        arrays = {}
        if self.partial is not None:
            for i, pair in enumerate(self.partial["pairs"]):
                arrays[f"unfinished_batch_{i}_hidden"], arrays[f"unfinished_batch_{i}_logits"] = pair
        return arrays


def snapshot_all(model):
    tensors = {(kind, name): value for kind, pairs in
        [("parameter", model.named_parameters()), ("buffer", model.named_buffers())]
        for name, value in pairs}
    if any(p.grad is not None for p in model.parameters()):
        raise ValueError("parent gradients must be empty")
    return dict(tensors={k: v.detach().clone() for k, v in tensors.items()},
        requires_grad={name: value.requires_grad for name, value in model.named_parameters()},
        training={name: value.training for name, value in model.named_modules()})


def restore_all(runtime, snapshot, expected_digest):
    model = runtime.model
    current = {(kind, name): value for kind, pairs in
        [("parameter", model.named_parameters()), ("buffer", model.named_buffers())]
        for name, value in pairs}
    if set(current) != set(snapshot["tensors"]):
        raise ValueError("parameter/buffer identities changed")
    with runtime.torch.no_grad():
        for key, original in snapshot["tensors"].items():
            if current[key].shape != original.shape or current[key].dtype != original.dtype:
                raise ValueError("parameter/buffer shape or dtype changed")
            current[key].copy_(original)
        for name, value in model.named_parameters():
            value.requires_grad_(snapshot["requires_grad"][name])
            value.grad = None
        modules = dict(model.named_modules())
        if set(modules) != set(snapshot["training"]):
            raise ValueError("module identities changed")
        for name, value in modules.items():
            value.training = snapshot["training"][name]
    if runtime.state_digest() != expected_digest:
        raise ValueError("complete parent parameter/buffer restoration failed")
    if (any(p.grad is not None or p.requires_grad != snapshot["requires_grad"][name]
            for name, p in model.named_parameters())
            or any(m.training != snapshot["training"][name] for name, m in model.named_modules())):
        raise ValueError("gradient/evaluation metadata restoration failed")


def verify_head(runtime, expected):
    actual = runtime.model.embed_out.weight.detach().cpu().numpy()
    if not exact_words(actual, expected):
        raise ValueError("complete head words differ, including frozen rows")
    return array_record(actual)["sha256"]


def installation_arrays(parent_head, writable, update):
    if update.shape != (128, 28) or update.dtype != np.float64 or not np.isfinite(update).all():
        raise ValueError("finite F64 128x28 update required")
    old = parent_head[writable].copy()
    with np.errstate(over="raise", invalid="raise"):
        installed = (old.astype(np.float64)+update.T).astype(np.float32)
    expected = parent_head.copy()
    expected[writable] = installed
    return installed, expected, (installed.astype(np.float64)-old.astype(np.float64)).T


def load_model(model_path, profile, deadline):
    import torch
    from transformers import GPTNeoXForCausalLM
    torch.set_num_threads(profile["runtime"]["torch_threads"])
    torch.set_num_interop_threads(profile["runtime"]["interop_threads"])
    torch.use_deterministic_algorithms(True)
    model = GPTNeoXForCausalLM.from_pretrained(str(model_path), local_files_only=True,
        use_safetensors=True, torch_dtype=torch.float32, attn_implementation="eager").eval()
    model.requires_grad_(False)
    runtime = ActualModel(model, torch, deadline)
    snapshot, head = snapshot_all(model), model.embed_out.weight.detach().cpu().numpy().copy()
    if (runtime.state_digest() != profile["parent_state_sha256"]
            or array_record(head)["sha256"] != profile["parent_head_sha256"]
            or head.shape != (50304, 128) or head.dtype != np.float32
            or sum(p.numel() for p in model.parameters()) != 14067712
            or len(snapshot["tensors"]) != 77):
        raise ValueError("pinned parent state/head/parameter identities differ")
    if (model.config.tie_word_embeddings or model.embed_out.bias is not None
            or model.embed_out.weight.data_ptr() == model.gpt_neox.embed_in.weight.data_ptr()
            or model.config.eos_token_id != 0 or torch.get_default_dtype() != torch.float32):
        raise ValueError("untied bias-free F32 head/EOS contract differs")
    return runtime, snapshot, head
