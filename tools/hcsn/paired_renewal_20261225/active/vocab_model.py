"""A fixed Pythia-14M. Compare actual model edits to the exact one-column cache."""

from pathlib import Path
import json
import hashlib
from time import perf_counter, process_time
from contextlib import contextmanager

import torch
from tokenizers import Tokenizer
from vocab_math import activate

DIGESTS = {
    "model.safetensors": "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1",
    "tokenizer.json": "870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2",
    "config.json": "f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17",
    "fixture.json": "7111d7138eb062d58a000fc5d49e778d171d60a6c0f28f6c8e272c732e5cbc77",
}
UNIT = 55


@contextmanager
def timer(out, key):
    t, cpu = perf_counter(), process_time()
    yield
    out[key] = dict(wall=perf_counter() - t, cpu=process_time() - cpu)


def digest(x):
    return hashlib.sha256(x.detach().cpu().contiguous().numpy().tobytes()).hexdigest()


class Backbone:
    def __init__(self, directory):
        from transformers import GPTNeoXForCausalLM

        folder = Path(directory)
        for file, expected in DIGESTS.items():
            if hashlib.sha256((folder / file).read_bytes()).hexdigest() != expected:
                raise ValueError(file)
        self.tasks = json.loads((folder / "fixture.json").read_text())
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.net = (
            GPTNeoXForCausalLM.from_pretrained(
                folder,
                local_files_only=True,
                dtype=torch.float32,
                attn_implementation="eager",
            )
            .eval()
            .requires_grad_(False)
        )
        self.norm = self.net.gpt_neox.final_layer_norm
        self.head = self.net.embed_out
        self.mlp = self.net.gpt_neox.layers[5].mlp
        self.parts = (
            self.mlp.dense_h_to_4h.weight[UNIT],
            self.mlp.dense_h_to_4h.bias[UNIT : UNIT + 1],
            self.mlp.dense_4h_to_h.weight[:, UNIT],
        )
        self.origin = torch.cat(self.parts)
        assert self.origin.shape == (257,) and self.head.bias is None
        self.calls = 0

    def encode(self, text):
        return self.tok.encode(text, add_special_tokens=False).ids

    def panel(self, item, split):
        p = item["prompt"]
        tok = self.encode(item["target_text"])
        assert len(tok) == 1
        return (
            [p]
            + [
                s + p
                for s in self.tasks[
                    "train_prefixes" if split == "dev" else "test_prefixes"
                ]
            ]
            + self.tasks[split + "_preservation"]
        ), tok[0]

    def install(self, v):
        if not (v.shape == (257,) and torch.isfinite(v).all()):
            raise ArithmeticError("patch")
        for row, new in zip(self.parts, v.split([128, 1, 128]), strict=True):
            row.copy_(new)
        assert torch.equal(v, torch.cat(self.parts))

    @torch.no_grad()
    def run(self, texts, edit=None, method="gelu", *, last_only=False):
        """Run all six layers. Cache at the exact two internal tensor boundaries."""
        tokens = [self.encode(t) for t in texts]
        width = max(map(len, tokens))
        ids = torch.tensor([t + [0] * (width - len(t)) for t in tokens])
        last = torch.tensor(list(map(len, tokens))) - 1
        mask = (torch.arange(width)[None, :] <= last[:, None]).long()
        select = torch.arange(len(texts)), last
        cache = {}

        def record(k):
            def save(module, args):
                cache[k] = args[0][select].clone()

            return save

        def change(module, args, out):
            z = out.clone()
            z[..., UNIT] = activate(args[0][..., UNIT], method, physical=True)
            return z

        assert torch.equal(self.origin, torch.cat(self.parts))
        callbacks = []
        try:
            if edit is not None:
                self.install(edit)
                if method.startswith("option"):
                    callbacks.append(self.mlp.act.register_forward_hook(change))
            callbacks.append(
                self.mlp.dense_h_to_4h.register_forward_pre_hook(record("x"))
            )
            callbacks.append(self.norm.register_forward_pre_hook(record("z")))
            self.calls += 1
            if last_only:
                state = self.net.gpt_neox(
                    input_ids=ids, attention_mask=mask, use_cache=False
                )
                logits = self.head(state.last_hidden_state[select])
            else:
                logits = (
                    self.net(input_ids=ids, attention_mask=mask, use_cache=False)
                    .logits[select]
                    .contiguous()
                )
        finally:
            for handle in callbacks:
                handle.remove()
            self.install(self.origin)
        x = cache["x"]
        u = x @ self.origin[:128] + self.origin[128]
        z = cache["z"] - activate(u, "gelu")[:, None] * self.origin[None, 129:]
        if not torch.isfinite(logits).all():
            raise ArithmeticError("bad logits")
        return x, z, logits

    def cached(self, x, z, v, method):
        u = x @ v[:128] + v[128]
        return self.head(self.norm(z + activate(u, method)[:, None] * v[None, 129:]))
