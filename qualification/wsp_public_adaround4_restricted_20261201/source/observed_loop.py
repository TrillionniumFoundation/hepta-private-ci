"""DRAFT observation proxies for the unchanged first 4-bit AdaRound loop.

No global Torch monkeypatch: only the pinned function namespace receives the
facade. The real functions execute once with their original arguments. Copies
and checkpoint hashing are extra observation work included in the future budget.
Completed backward counts are source-implied by the subsequent completed step,
not independent autograd hooks. A sink must durably preserve each callback before
returning. The separately pinned retention.py implements this contract; it and
the new ordinary GPU profile remain source-only DRAFTs until reviewed.
"""
from types import SimpleNamespace

LAYERS = ("conv1", "conv2", "conv3", "conv4", "fc")
ITERS = 10000
BATCH = 64
CHECKPOINT_EVERY = 1000


class OptimizerView:
    def __init__(self, observer, real, parameter):
        self.observer, self.real, self.parameter = observer, real, parameter

    def zero_grad(self, *args, **kwargs):
        o = self.observer
        o.budget()
        o.counts["zero_grad_attempted"] += 1
        out = self.real.zero_grad(*args, **kwargs)
        o.counts["zero_grad_returned"] += 1
        return out

    def step(self, *args, **kwargs):
        if args or kwargs:
            raise ValueError("author step has no closure or arguments")
        o = self.observer
        o.budget()
        if o.layer_random_returned != o.layer_step_returned + 1:
            raise ValueError("one original minibatch per step")
        o.counts["adam_step_attempted"] += 1
        out = self.real.step()
        o.counts["adam_step_returned"] += 1
        o.layer_step_returned += 1
        if o.layer_step_returned % CHECKPOINT_EVERY == 0:
            o.checkpoint("fixed_1000_step")
        o.budget()
        return out


class TorchView:
    def __init__(self, observer):
        self._o = observer
        self.optim = SimpleNamespace(Adam=observer.adam)

    def __getattr__(self, name):
        return getattr(self._o.torch, name)

    def randint(self, *args, **kwargs):
        return self._o.randint(*args, **kwargs)


class LoopObserver:
    def __init__(self, torch, budget, sink):
        self.torch, self.budget, self.sink = torch, budget, sink
        self.phase = "UNSET"
        self.layer = None
        self.layer_random_returned = self.layer_step_returned = 0
        self.pending_indices = []
        self.last_returned_unbuffered_indices = None
        self.optimizer = None
        self.counts = {k: 0 for k in (
            "randint_attempted", "randint_returned", "sampled_indices_returned",
            "adam_construct_attempted", "adam_construct_returned",
            "adam_step_attempted", "adam_step_returned",
            "zero_grad_attempted", "zero_grad_returned",
            "target_layer_forward_attempted", "target_layer_forward_returned",
            "optimization_layer_forward_attempted", "optimization_layer_forward_returned",
            "quantized_prefix_forward_attempted", "quantized_prefix_forward_returned",
            "fixed_checkpoints_retained", "failure_checkpoints_retained")}
        self.facade = TorchView(self)
        self.layer_history = []

    def begin_layer(self, name, expected_numel):
        if (name != LAYERS[len(self.layer_history)] or self.pending_indices or
            (self.layer is not None and self.layer_step_returned != ITERS)):
            raise ValueError("one fixed layer order")
        self.layer = name
        self.expected_numel = expected_numel
        self.layer_random_returned = self.layer_step_returned = 0
        self.optimizer = None
        self.phase = "OPTIMIZE"

    def adam(self, parameters, **kwargs):
        self.budget()
        if (self.phase != "OPTIMIZE" or self.optimizer is not None or
            type(parameters) is not list or len(parameters) != 1 or
            kwargs != {"lr": 0.001}):
            raise ValueError("original one V / default Adam / fixed learning rate")
        p = parameters[0]
        if (p.dtype != self.torch.float32 or not p.is_leaf or not p.requires_grad or
            p.numel() != self.expected_numel):
            raise ValueError("one soft-rounding parameter")
        self.counts["adam_construct_attempted"] += 1
        real = self.torch.optim.Adam(parameters, **kwargs)
        self.counts["adam_construct_returned"] += 1
        self.optimizer = OptimizerView(self, real, p)
        self.sink("ADAM_DEFAULTS", {"layer": self.layer, "defaults": dict(real.defaults)})
        return self.optimizer

    def randint(self, *args, **kwargs):
        self.budget()
        if (self.phase != "OPTIMIZE" or args != (0, 1024, (BATCH,)) or
            kwargs != {"device": "cuda:0"} or self.layer_random_returned >= ITERS):
            raise ValueError("fixed original minibatch draw")
        self.counts["randint_attempted"] += 1
        out = self.torch.randint(*args, **kwargs)
        self.counts["randint_returned"] += 1
        self.counts["sampled_indices_returned"] += out.numel()
        self.layer_random_returned += 1
        # Preserve actual returned indices, not a reconstructed stream. This copy
        # is observation work, not another RNG call or a model forward.
        self.last_returned_unbuffered_indices = out
        self.pending_indices.append(out.detach().clone())
        self.last_returned_unbuffered_indices = None
        return out

    def wrap_layer_op(self, original):
        def observed(name, x, w, b):
            key = {"TARGET": "target_layer_forward", "OPTIMIZE": "optimization_layer_forward",
                   "PREFIX": "quantized_prefix_forward"}.get(self.phase)
            if key is None:
                raise ValueError("declared layer phase")
            if self.phase != "TARGET" and name != self.layer:
                raise ValueError("current layer identity")
            self.budget()
            self.counts[key + "_attempted"] += 1
            out = original(name, x, w, b)
            self.counts[key + "_returned"] += 1
            if self.phase == "TARGET":
                self.sink("RETURNED_FLOAT_TARGET_IDENTITY",
                          {"layer": name, "tensor_identity_only": out})
            self.budget()
            return out
        return observed

    def checkpoint(self, reason):
        if self.optimizer is None:
            raise ValueError("optimizer exists")
        opt = self.optimizer
        state = opt.real.state.get(opt.parameter, {})
        # Save the actual keys, returned words and RNG state before checking
        # whether this runtime produced the predeclared default Adam structure.
        self.torch.cuda.synchronize(0)
        value = {"layer": self.layer, "reason": reason,
            "random_calls_returned": self.layer_random_returned,
            "steps_returned": self.layer_step_returned,
            "pending_indices": self.torch.stack(self.pending_indices) if self.pending_indices else None,
            "last_returned_unbuffered_indices": self.last_returned_unbuffered_indices,
            "V": opt.parameter.detach(),
            "optimizer_state_keys": list(state),
            "optimizer": {k: v.detach() if self.torch.is_tensor(v) else v for k, v in state.items()},
            "cpu_rng_state": self.torch.get_rng_state(),
            "cuda_rng_state": self.torch.cuda.get_rng_state(0),
            "counts_before_retention": dict(self.counts)}
        self.sink("TRAINING_CHECKPOINT", value)
        self.pending_indices.clear()
        self.counts["fixed_checkpoints_retained" if reason == "fixed_1000_step" else
                    "failure_checkpoints_retained"] += 1
        if reason == "fixed_1000_step":
            if set(state) != {"step", "exp_avg", "exp_avg_sq"}:
                raise ValueError("default Adam state keys; actual state already retained")
            for key in ("exp_avg", "exp_avg_sq"):
                x = state[key]
                if (not self.torch.is_tensor(x) or x.dtype != self.torch.float32 or
                    tuple(x.shape) != tuple(opt.parameter.shape) or
                    not bool(self.torch.isfinite(x).all())):
                    raise ValueError("finite default Adam moment; words already retained")
            step = state["step"]
            if (not self.torch.is_tensor(step) or step.ndim != 0 or
                step.dtype != self.torch.float32 or
                float(step.item()) != self.layer_step_returned or
                not bool(self.torch.isfinite(opt.parameter).all())):
                raise ValueError("finite V and original Adam step; actual words retained")

    def end_layer(self, codes):
        # Returned codes are preserved by the caller before assertions.
        if self.layer_step_returned != ITERS or self.layer_random_returned != ITERS:
            raise ValueError("complete original iteration count")
        if self.pending_indices:
            raise ValueError("last fixed checkpoint retained")
        self.layer_history.append({"layer": self.layer, "iterations": self.layer_step_returned,
                                   "returned_code_words": codes.numel()})

    def failure_prefix(self):
        # An exception does not authorize another optimizer step. Capture only
        # already observed state; a failed CUDA read leaves earlier durable prefix.
        if self.optimizer is not None:
            self.checkpoint("failure_observed_state")
        return {"counts": dict(self.counts), "layers": list(self.layer_history),
                "current_layer": self.layer, "current_phase": self.phase,
                "completed_backward_count_is_source_implied": True}
