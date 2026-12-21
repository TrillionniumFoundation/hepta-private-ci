"""Tiny payload provider plus observation; no weights or real vocabulary lookup."""
import sys
from types import SimpleNamespace

from locality_common import require


def tensor_record(value):
    return dict(shape=list(value.shape), dtype=str(value.dtype), device=str(value.device),
                values=value.detach().cpu().tolist())


def rng_hex(torch):
    return bytes(torch.get_rng_state().tolist()).hex()


class Spy:
    def __init__(self, torch, case, budget, emit, provenance):
        self.torch, self.case, self.budget, self.emit = torch, case, budget, emit
        self.device, self.model = torch.device("cpu"), SimpleNamespace(embed_tokens=self.embed_tokens)
        self.block, self.iteration, self.forward_count = -1, None, 0
        self.last_canvas, self.last_before = None, None
        self.events, self.menus, self.position_draws = [], [], []
        self.helper_counts = dict(top_p_logits=0, top_k_logits=0, sample_tokens=0)
        self.originals, self.namespace, self.original_multinomial = None, None, None
        self.original_trace, self.sample_code = None, None
        self.trace_install_attempted = False
        self.menu_line = provenance["menu_observation_line"]

    def event(self, kind, **fields):
        value = dict(event=kind, case_id=self.case["case_id"], ordinal=len(self.events),
                     block=self.block, iteration=self.iteration, **fields)
        self.events.append(value)
        self.emit(value)

    def progress(self, values):
        self.block += 1
        self.event("block_iterator", values=list(values))
        for i in values:
            self.iteration = i
            yield i

    def embed_tokens(self, canvas):
        require(canvas.ndim == 2 and canvas.shape[0] <= 2 and canvas.shape[1] <= 6, "Tiny canvas")
        require(canvas.device.type == "cpu" and canvas.dtype == self.torch.int64, "CPU integer canvas")
        require(bool(((canvas >= 0) & ((canvas < 3) | (canvas == 151684))).all()), "Toy ids or no-lookup BOA")
        self.last_canvas = canvas.clone()
        self.event("embed", canvas=tensor_record(canvas), lookup_performed=False)
        return canvas.to(self.torch.float64).unsqueeze(-1)

    def forward_dream(self, input_ids, attention_mask, position_ids, *, inputs_embeds):
        require(input_ids is None and attention_mask is None and position_ids is None, "No CFG or real model inputs")
        require(inputs_embeds.ndim == 3 and inputs_embeds.shape[-1] == 1
                and inputs_embeds.dtype == self.torch.float64 and inputs_embeds.device.type == "cpu", "Spy embeddings")
        canvas = inputs_embeds[..., 0].to(self.torch.int64)
        require(self.torch.equal(canvas, self.last_canvas), "Actual current canvas")
        self.budget["spy_forwards"] += 1
        require(self.budget["spy_forwards"] <= 40, "Fixed 40 forward hard limit")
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
        if step is None:
            for row, column, token in self.case["prefill"]:
                require(0 <= row < canvas.shape[0] and 1 <= column < canvas.shape[1] and token == 1, "Declared prefill")
                canvas[row, column] = token
        self.last_canvas = canvas.clone()
        fields = dict(step=step, canvas=tensor_record(canvas))
        if step is not None:
            start = 1 + self.block * self.case["block_size"]
            end = min(canvas.shape[1], start + self.case["block_size"])
            fields.update(before=tensor_record(self.last_before), block_interval=[start, end],
                before_block_masks=int((self.last_before[:, start:end] == 2).sum()),
                changed_positions=(canvas != self.last_before).nonzero().tolist())
        self.event("tokens_hook", **fields)
        return canvas

    def logits_hook(self, step, canvas, logits):
        self.event("logits_hook", step=step, canvas=tensor_record(canvas), logits=tensor_record(logits))
        return logits

    def trace(self, frame, event, arg):
        if frame.f_code is not self.sample_code:
            return None
        if event == "line" and frame.f_lineno == self.menu_line:
            data = frame.f_locals
            value = dict(block=int(data["block_idx"]), iteration=int(data["i"]), steps=int(data["steps"]),
                positions=tensor_record(data["positions"]), masks=tensor_record(data["mask_index"]),
                confidence=tensor_record(data["confidence"]), proposals=tensor_record(data["x0"]),
                transfers=[tensor_record(x) for x in data["transfers"]],
                time_t=float(data["t"].item()).hex(), time_s=float(data["s"].item()).hex())
            self.menus.append(value)
            self.emit(dict(event="menu_observation", case_id=self.case["case_id"], **value))
        return self.trace

    def attach(self, namespace):
        require(self.originals is None and sys.gettrace() is None, "Fresh observation hooks")
        self.namespace, self.sample_code = namespace, namespace["_sample"].__code__
        self.originals = {name: namespace[name] for name in (*self.helper_counts, "tqdm")}
        for name in self.helper_counts:
            original = self.originals[name]
            def observed(*args, _name=name, _original=original, **kwargs):
                self.helper_counts[_name] += 1
                self.event("helper_start", name=_name, logits=tensor_record(args[0]), positional=list(args[1:]), keyword=kwargs)
                result = _original(*args, **kwargs)
                payload = [tensor_record(x) for x in result] if isinstance(result, tuple) else tensor_record(result)
                self.event("helper_return", name=_name, result=payload)
                return result
            namespace[name] = observed
        self.original_multinomial = self.torch.multinomial
        def sampled(probabilities, *, num_samples):
            result = self.original_multinomial(probabilities, num_samples=num_samples)
            value = dict(block=self.block, iteration=self.iteration, probabilities=tensor_record(probabilities),
                         num_samples=num_samples, indices=tensor_record(result))
            self.position_draws.append(value)
            self.emit(dict(event="position_draw", case_id=self.case["case_id"], **value))
            return result
        self.torch.multinomial = sampled
        namespace["tqdm"] = self.progress
        self.trace_install_attempted = True
        sys.settrace(self.trace)

    def detach(self):
        if self.trace_install_attempted:
            sys.settrace(self.original_trace)
        if self.original_multinomial is not None:
            self.torch.multinomial = self.original_multinomial
        if self.originals is not None:
            self.namespace.update(self.originals)
            self.event("hooks_restored", names=sorted(self.originals))
            self.originals = None
