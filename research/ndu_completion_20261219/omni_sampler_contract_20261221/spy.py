"""Finite constant-logit payload provider and observational hooks, not a model."""
from types import SimpleNamespace

from common import PLAN, require


def tensor_record(value):
    return dict(shape=list(value.shape), dtype=str(value.dtype), device=str(value.device),
                values=value.detach().cpu().tolist())


def rng_hex(torch):
    return bytes(torch.get_rng_state().tolist()).hex()


class Spy:
    def __init__(self, torch, case, budget, emit):
        self.torch, self.case, self.budget, self.emit = torch, case, budget, emit
        self.device = torch.device("cpu")
        self.model = SimpleNamespace(embed_tokens=self.embed_tokens)
        self.block, self.iteration, self.forward_count = -1, None, 0
        self.last_canvas, self.last_before = None, None
        self.events, self.helper_counts = [], dict(top_p_logits=0, top_k_logits=0, sample_tokens=0)
        self.originals, self.namespace = None, None

    def event(self, kind, **fields):
        value = dict(event=kind, case_id=self.case["case_id"], ordinal=len(self.events),
                     block=self.block, iteration=self.iteration, **fields)
        self.events.append(value)
        self.emit(value)

    def progress(self, values):
        # Original range is yielded once, in order; no canvas/logit modification.
        self.block += 1
        self.event("block_iterator", values=list(values))
        for i in values:
            self.iteration = i
            yield i

    def embed_tokens(self, canvas):
        require(canvas.ndim == 2 and canvas.shape[0] <= PLAN["maximum_batch"]
                and canvas.shape[1] <= PLAN["maximum_sequence"], "Declared tiny canvas")
        require(canvas.device.type == "cpu" and canvas.dtype == self.torch.int64, "CPU integer canvas")
        allowed = (canvas >= 0) & ((canvas < PLAN["vocabulary"]) | (canvas == PLAN["boa_token_id"]))
        require(bool(allowed.all()), "Only declared toy tokens and explicit no-lookup BOA")
        self.last_canvas = canvas.clone()
        self.event("embed", canvas=tensor_record(canvas), lookup_performed=False)
        return canvas.to(self.torch.float64).unsqueeze(-1)

    def forward_dream(self, input_ids, attention_mask, position_ids, *, inputs_embeds):
        require(input_ids is None and position_ids is None and attention_mask is None,
                "No unused model inputs or CFG branch")
        require(inputs_embeds.ndim == 3 and inputs_embeds.shape[-1] == 1
                and inputs_embeds.dtype == self.torch.float64 and inputs_embeds.device.type == "cpu",
                "Spy's one-column canvas encoding")
        canvas = inputs_embeds[..., 0].to(self.torch.int64)
        require(self.torch.equal(canvas, self.last_canvas), "Embedding carries the actual current canvas")
        self.budget["spy_forwards"] += 1
        require(self.budget["spy_forwards"] <= PLAN["spy_forward_hard_limit"], "Finite forward hard limit")
        self.forward_count += 1
        self.last_before = canvas.clone()
        bsz, length = canvas.shape
        logits = self.torch.tensor(self.case["logits"], dtype=self.torch.float64).view(1, 1, 3)
        logits = logits.expand(bsz, length, 3).clone()
        self.event("forward", forward_index=self.forward_count, canvas=tensor_record(canvas),
                   inputs_embeds=tensor_record(inputs_embeds), logits=tensor_record(logits),
                   real_model_forward=False, trainable_parameters=0)
        return SimpleNamespace(logits=logits)

    def tokens_hook(self, step, canvas, logits):
        self.last_canvas = canvas.clone()
        fields = dict(step=step, canvas=tensor_record(canvas))
        if step is not None:
            require(self.last_before is not None, "Each poststep hook has a real Spy call")
            start = 1 + self.block * self.case["block_size"]
            end = min(canvas.shape[1], start + self.case["block_size"])
            fields.update(before=tensor_record(self.last_before), block_interval=[start, end],
                before_block_masks=int((self.last_before[:, start:end] == PLAN["mask_token_id"]).sum()),
                changed_positions=(canvas != self.last_before).nonzero().tolist())
        self.event("tokens_hook", **fields)
        return canvas

    def logits_hook(self, step, canvas, logits):
        self.event("logits_hook", step=step, canvas=tensor_record(canvas), logits=tensor_record(logits))
        return logits

    def attach(self, namespace):
        require(self.originals is None, "Attach once")
        self.namespace = namespace
        self.originals = {name: namespace[name] for name in (*self.helper_counts, "tqdm")}
        for name in self.helper_counts:
            original = self.originals[name]

            def observed(*args, _name=name, _original=original, **kwargs):
                self.helper_counts[_name] += 1
                self.event("helper_start", name=_name, logits=tensor_record(args[0]),
                    positional=list(args[1:]), keyword=kwargs)
                result = _original(*args, **kwargs)
                payload = [tensor_record(item) for item in result] if isinstance(result, tuple) else tensor_record(result)
                self.event("helper_return", name=_name, result=payload)
                return result

            namespace[name] = observed
        namespace["tqdm"] = self.progress

    def detach(self):
        if self.originals is not None:
            self.namespace.update(self.originals)
            self.event("hooks_restored", names=sorted(self.originals))
            self.originals = None
