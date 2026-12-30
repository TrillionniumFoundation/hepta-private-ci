"""Structured encoder memory and zero-initialized persistent residual context.

Uses a caller-loaded, exact pinned original image/speech model. No owner, optimizer,
serialization, native authority, or quality claim is implemented here.
"""
import hashlib
import inspect
from pathlib import Path
import time
import torch
from torch import nn

MODEL_SHAS = {
    "image": "69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa",
    "speech": "704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344",
}
STEM_SHA = "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3"
PROFILE = {"image": (28, 28, 784, 68592, 66480),
           "speech": (64, 64, 4096, 285024, 282912)}
INACTIVE = {"stem.blocks.1.gate.weight", "stem.blocks.1.gate.bias",
            "stem.blocks.1.out.weight", "stem.blocks.1.out.bias"}


def file_digest(cls):
    return hashlib.sha256(Path(inspect.getfile(cls)).read_bytes()).hexdigest()


def finite64(value):
    return (isinstance(value, torch.Tensor) and value.device.type == "cpu" and
            value.dtype == torch.float64 and bool(torch.isfinite(value).all()))


class ContextHead(nn.Module):
    """Zero-initialized residual context; original per-event embeddings are retained."""
    def __init__(self, kind, seed):
        super().__init__()
        if kind not in PROFILE or type(seed) is not int or not 0 <= seed < 2**31:
            raise ValueError("explicit supported modality and initialization seed")
        self.kind, self.seed = kind, seed
        self.steps = PROFILE[kind][0]
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed)
            self.linear = nn.Linear(self.steps*32, 32, device="cpu", dtype=torch.float64)
            with torch.no_grad():
                self.linear.weight.zero_()
                self.linear.bias.zero_()
        self.initialization = "zero_residual_context_v1"

    def forward(self, embedding, mask):
        if (not finite64(embedding) or tuple(embedding.shape[1:]) != (self.steps,32) or
                type(mask) is not torch.Tensor or mask.device.type != "cpu" or
                mask.dtype != torch.bool or mask.shape != embedding.shape[:2] or
                any(not finite64(p) for p in self.parameters())):
            raise ValueError("finite CPU float64 ordered embedding and Boolean mask required")
        result = torch.tanh(self.linear((embedding*mask[...,None]).reshape(embedding.shape[0],-1)))
        if not finite64(result) or not bool((result.abs() <= 1).all()):
            raise ArithmeticError("bounded context construction failed")
        return result


class ContextStream:
    """Single-threaded trusted API. Training graphs stay attached; failures poison it."""
    def __init__(self, model, head, kind, generation):
        if kind not in PROFILE or type(head) is not ContextHead or head.kind != kind:
            raise ValueError("one exact ContextHead and modality")
        if type(generation) is not str or len(generation) != 64 or any(c not in "0123456789abcdef" for c in generation):
            raise ValueError("caller-frozen generation identity required")
        if file_digest(type(model)) != MODEL_SHAS[kind] or file_digest(type(model.stem)) != STEM_SHA:
            raise ValueError("original model/stem source identity")
        self.model, self.head, self.kind, self.generation = model, head, kind, generation
        self.steps, self.input_dim, self.output_dim, allocated, active = PROFILE[kind]
        config = model.stem.config
        if (config.width != 32 or config.layers != 2 or config.input_dim != self.input_dim or
                config.dt_min != .05 or config.dt_max != 1. or
                config.initial_boundary != .5 or config.initial_ready != .5 or config.heads):
            raise ValueError("exact original HCSN profile")
        values = dict(model.named_parameters())
        if (sum(p.numel() for p in values.values()) != allocated or
                sum(p.numel() for p in values.values() if p.requires_grad) != active or
                {n for n,p in values.items() if not p.requires_grad} != INACTIVE):
            raise ValueError("original active allocation")
        self.events, self.poisoned, self.encoded = [], False, False
        self.slot, self.context, self.states, self.valid_steps = 0, None, None, None
        self.embedding = None
        self._embedding_version = None
        self._versions = None
        self._context_version = None
        self._state_versions = None
        self._length_version = None

    def _parameters(self):
        return list(self.model.named_parameters()) + [("context_head."+n,p) for n,p in self.head.named_parameters()]

    def _version(self):
        return tuple((name,id(p),p._version,p.requires_grad,str(p.dtype),str(p.device)) for name,p in self._parameters())

    def _invoke(self, phase, body):
        if self.poisoned:
            raise RuntimeError("poisoned stream cannot retry")
        if len(self.events) >= 256:
            self.poisoned = True
            raise RuntimeError("bounded attempt trace exhausted")
        row = dict(index=len(self.events), phase=phase, status="STARTED", slot_before=self.slot,
                   kernel_started=False, declared_dense_macs_for_completed_call=None)
        self.events.append(row)
        started = time.monotonic()
        try:
            if torch.is_inference_mode_enabled():
                raise ValueError("use no_grad for inference; versioned tensors are required")
            if any(not finite64(p) for _,p in self._parameters()):
                raise ValueError("all original/head parameters must be finite CPU float64 before compute")
            if self._versions is not None and self._version() != self._versions:
                raise ValueError("parameters changed within one context episode")
            if self.context is not None and (id(self.context),self.context._version) != self._context_version:
                raise ValueError("context was changed in place")
            if self.embedding is not None and (id(self.embedding),self.embedding._version) != self._embedding_version:
                raise ValueError("retained encoder memory was changed in place")
            if self.states is not None and tuple((id(v),v._version) for pair in self.states for v in pair) != self._state_versions:
                raise ValueError("fast state was changed outside the stream")
            if self.valid_steps is not None and (id(self.valid_steps),self.valid_steps._version) != self._length_version:
                raise ValueError("valid event metadata was changed outside the stream")
            result = body(row)
            if self.states is not None:
                self._state_versions = tuple((id(v),v._version) for pair in self.states for v in pair)
                self._length_version = (id(self.valid_steps),self.valid_steps._version)
            row.update(status="SUCCEEDED", slot_after=self.slot)
            return result
        except BaseException as error:
            self.poisoned = True
            row.update(status="FAILED", error_type=type(error).__name__, error=str(error),
                       failed_model_kernel_work_unknown=row["kernel_started"])
            raise
        finally:
            row["host_seconds"] = time.monotonic()-started

    def encode_once(self, inputs, valid_samples=None):
        def compute(row):
            if self.encoded:
                raise ValueError("one encoding per stream; use a new charged episode")
            if not finite64(inputs) or inputs.ndim != (3 if self.kind == "image" else 2) or not 1 <= inputs.shape[0] <= 8:
                raise ValueError("bounded finite CPU float64 input batch")
            batch = inputs.shape[0]
            if self.kind == "image":
                if inputs.shape != (batch,28,28) or valid_samples is not None or not bool(((inputs>=0)&(inputs<=1)).all()):
                    raise ValueError("original image input contract")
                frames = inputs
                lengths = torch.full((batch,),28,dtype=torch.int64)
            else:
                if (inputs.shape != (batch,4096) or not bool(((inputs>=-1)&(inputs<1)).all()) or
                        type(valid_samples) is not torch.Tensor or valid_samples.device.type != "cpu" or
                        valid_samples.dtype != torch.int64 or valid_samples.shape != (batch,) or
                        not bool(((valid_samples>0)&(valid_samples<=4096)).all())):
                    raise ValueError("original speech input/length contract")
                sample_mask = torch.arange(4096)[None,:] < valid_samples[:,None]
                frames = (inputs*sample_mask).reshape(batch,64,64)
                lengths = torch.div(valid_samples-1,64,rounding_mode="floor")+1
            event_mask = torch.arange(self.steps)[None,:] < lengths[:,None]
            row["kernel_started"] = True
            embedded = self.model.stem.input_projection(frames)
            context = self.head(embedded,event_mask)
            if context.shape != (batch,32) or not finite64(context):
                raise ArithmeticError("context shape/domain")
            states = tuple((torch.full_like(context,.5),torch.full_like(context,.5)) for _ in range(2))
            self.context, self.states = context, states
            self.embedding = embedded
            self._embedding_version = (id(embedded),embedded._version)
            self.valid_steps, self.slot, self.encoded = lengths.clone(), 0, True
            self._versions, self._context_version = self._version(), (id(context),context._version)
            row.update(declared_dense_macs_for_completed_call=batch*self.steps*(self.input_dim*32+32*32),
                       original_projection_calls=1, context_head_calls=1,
                       context_tensor_bytes=context.numel()*context.element_size(),
                       retained_embedding_tensor_bytes=embedded.numel()*embedded.element_size(),
                       retained_encoder_memory_bytes=(embedded.numel()+context.numel())*8,
                       initialization=self.head.initialization,
                       fast_state_tensor_bytes=sum(v.numel()*v.element_size() for pair in states for v in pair))
            return context
        return self._invoke("encode",compute)

    def advance_one(self):
        def compute(row):
            if not self.encoded or self.slot >= self.steps:
                raise ValueError("encoded stream with an unconsumed declared event required")
            batch = self.context.shape[0]
            row["kernel_started"] = True
            hidden, proposed, caches = self.model.stem._forward_blocks(
                self.embedding[:,self.slot:self.slot+1,:] + self.context[:,None,:],
                self.states, True, None, "sequential")
            if len(proposed) != 2:
                raise ArithmeticError("two actual HCSN state pairs required")
            active = (self.slot < self.valid_steps)[:,None]
            chosen = []
            for old, new in zip(self.states,proposed):
                if len(new) != 2 or any(not finite64(v) or v.shape != (batch,32) for v in new):
                    raise ArithmeticError("actual HCSN state schema")
                chosen.append(tuple(torch.where(active,after,before) for before,after in zip(old,new)))
            self.states = tuple(chosen)
            self.slot += 1
            row.update(declared_dense_macs_for_completed_call=batch*2*4*32*32, original_block_calls=2,
                       completed_block_events=batch*2, context_read_elements=batch*32,
                       context_read_bytes=batch*32*8,
                       embedding_read_elements=batch*32, embedding_read_bytes=batch*32*8,
                       residual_add_elements=batch*32)
            return dict(states=self.states, hidden=hidden, block_cache=caches, slot=self.slot)
        return self._invoke("advance",compute)

    def decode(self):
        def compute(row):
            if not self.encoded:
                raise ValueError("encode before explicit decode")
            latent = torch.cat([value for pair in self.states for value in pair],dim=-1)
            row["kernel_started"] = True
            output = self.model.decode(latent)
            shape = (latent.shape[0],28,28) if self.kind == "image" else (latent.shape[0],4096)
            if not finite64(output) or output.shape != shape:
                raise ArithmeticError("original decoder output contract")
            row.update(declared_dense_macs_for_completed_call=latent.shape[0]*(128*64+64*self.output_dim),
                       original_decode_calls=1, output_tensor_bytes=output.numel()*output.element_size())
            return dict(reconstruction=output, latent=latent, states=self.states, context=self.context)
        return self._invoke("decode",compute)

    def reset_fast_preserving_context(self):
        def compute(row):
            if not self.encoded:
                raise ValueError("no context to preserve")
            self.states = tuple((torch.full_like(self.context,.5),torch.full_like(self.context,.5)) for _ in range(2))
            self.slot = 0
            row.update(declared_dense_macs_for_completed_call=0, context_reencoded=False,
                       retained_embedding_reencoded=False,
                       state_elements_allocated=4*self.context.numel(),
                       zero_dense_macs_does_not_mean_zero_host_or_memory_cost=True)
            return self.states
        return self._invoke("reset_fast_preserve_encoder_memory",compute)
