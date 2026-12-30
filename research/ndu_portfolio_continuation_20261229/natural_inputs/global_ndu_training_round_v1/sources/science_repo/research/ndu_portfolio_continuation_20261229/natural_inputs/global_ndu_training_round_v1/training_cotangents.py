"""Frozen finite-law NDU cotangents for an explicitly replayed second pass.

Source candidate only. CPU float64 training fork, 1..128 atoms, fixed logits/rate/profile.
This module computes no model forward, optimizer step, or adoption decision.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import torch
from training_implicit_ndu import Profile, Trace, ndu_backup


def _tensor(value, shape, name, *, requires_grad=False):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.dtype != torch.float64 or tuple(value.shape) != tuple(shape)
            or bool(value.requires_grad) != requires_grad
            or not bool(torch.isfinite(value).all())):
        raise ValueError(name + ": finite CPU float64 tensor and declared graph required")


def _bytes(value):
    return value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()


def _sha(value):
    return hashlib.sha256(_bytes(value)).hexdigest()


def _identifiers(keys, count):
    if (type(keys) is not tuple or len(keys) != count
            or any(type(key) is not str or not 1 <= len(key) <= 96
                   or not key.isascii() or not all(c.isalnum() or c in "._-/" for c in key)
                   for key in keys)):
        raise ValueError("ordered unique bounded atom identifiers required")
    if len(set(keys)) != count:
        raise ValueError("ordered unique bounded atom identifiers required")


@dataclass(frozen=True)
class FrozenCotangents:
    keys: tuple
    generation: str
    profile: Profile
    continuation: torch.Tensor
    logits: torch.Tensor
    rate: torch.Tensor
    value: torch.Tensor
    weights: torch.Tensor
    content_digest: str


def _digest(keys, generation, profile, tensors):
    metadata = dict(keys=list(keys), generation=generation, profile=asdict(profile),
                    tensors={name:dict(shape=list(value.shape), sha256=_sha(value))
                             for name,value in tensors.items()})
    return hashlib.sha256(json.dumps(metadata,sort_keys=True,separators=(",",":"),
                                    allow_nan=False).encode()).hexdigest()


def _verify(record):
    if (type(record) is not FrozenCotangents or type(record.profile) is not Profile
            or type(record.keys) is not tuple):
        raise ValueError("nominal frozen cotangent record required")
    if (type(record.generation) is not str or len(record.generation) != 64
            or any(c not in "0123456789abcdef" for c in record.generation)):
        raise ValueError("actual caller-bound generation identity required")
    count = len(record.keys)
    if not 1 <= count <= 128:
        raise ValueError("one to one-hundred-twenty-eight atoms required")
    _identifiers(record.keys,count)
    tensors = dict(continuation=record.continuation,logits=record.logits,
                   rate=record.rate,value=record.value,weights=record.weights)
    for name,value in tensors.items():
        _tensor(value,(count,) if name in ("continuation","logits","weights") else (),name)
    if _digest(record.keys,record.generation,record.profile,tensors) != record.content_digest:
        raise ValueError("frozen values or metadata changed")
    return count


def build_cotangents(continuation, logits, rate, profile, *, keys, generation, trace=None):
    """One original scalar forward/backward, using first-pass detached values.

    Caller must freeze actual parameter/input/RNG identities before the first
    model pass. A generation string here records that external identity; it
    does not establish ownership, authorize execution, or freeze model memory.
    """
    if torch.is_inference_mode_enabled():
        raise ValueError("inference_mode is incompatible with the qualified scalar backward")
    if (not isinstance(continuation,torch.Tensor) or continuation.ndim != 1
            or not 1 <= continuation.numel() <= 128):
        raise ValueError("one to one-hundred-twenty-eight atoms required")
    count = continuation.numel()
    _identifiers(keys,count)
    if (type(generation) is not str or len(generation)!=64
            or any(c not in "0123456789abcdef" for c in generation)):
        raise ValueError("actual caller-bound generation identity required")
    if type(profile) is not Profile or (trace is not None and type(trace) is not Trace):
        raise ValueError("original qualified Profile and Trace required")
    _tensor(continuation,(count,),"first-pass continuation")
    _tensor(logits,(count,),"fixed logits")
    _tensor(rate,(),"fixed rate")
    frozen_y,frozen_logits,frozen_rate = (
        value.detach().clone() for value in (continuation,logits,rate))
    with torch.enable_grad():
        leaf = frozen_y.clone().requires_grad_(True)
        value = ndu_backup(leaf,frozen_logits,frozen_rate,profile,trace)
        weights, = torch.autograd.grad(value,leaf)
    value,weights = value.detach().clone(),weights.detach().clone()
    denominator = (1.0+profile.delta*profile.rho
                   +profile.delta*profile.lam*torch.tanh(value))
    if (not bool(torch.isfinite(weights).all()) or bool((weights<0).any())
            or not bool(torch.isclose(weights.sum(),1.0/denominator,atol=2e-12,rtol=2e-10))
            or leaf.grad is not None):
        raise ArithmeticError("qualified first-order cotangent diagnostics failed")
    tensors = dict(continuation=frozen_y,logits=frozen_logits,rate=frozen_rate,
                   value=value,weights=weights)
    record = FrozenCotangents(keys,generation,profile,**tensors,
        content_digest=_digest(keys,generation,profile,tensors))
    _verify(record)
    return record


def chunk_surrogate(record, start, continuation, *, keys, generation):
    """Return the exact weighted chunk loss and a coverage descriptor.

    No model backward occurs here. The caller must differentiate this scalar,
    retain its actual completion evidence, and discard its graph before
    computing the next chunk.
    """
    if torch.is_inference_mode_enabled() or not torch.is_grad_enabled():
        raise ValueError("chunk surrogate requires enabled ordinary autograd")
    count = _verify(record)
    if (type(start) is not int or not 0 <= start < count
            or not isinstance(continuation,torch.Tensor) or continuation.ndim != 1):
        raise ValueError("bounded ordered chunk required")
    stop = start + continuation.numel()
    if not start < stop <= count or generation != record.generation:
        raise ValueError("chunk range or actual generation mismatch")
    _tensor(continuation,(stop-start,),"replayed continuation",requires_grad=True)
    if type(keys) is not tuple or keys != record.keys[start:stop]:
        raise ValueError("exact ordered chunk identifiers required")
    reference = record.continuation[start:stop]
    if _bytes(continuation) != _bytes(reference):
        raise ValueError("second-pass values differ from the frozen first pass")
    weights = record.weights[start:stop]
    loss = torch.sum(weights*continuation)
    descriptor = dict(start=start,stop=stop,keys=list(keys),
        law_digest=record.content_digest,continuation_sha256=_sha(reference),
        weights_sha256=_sha(weights))
    return loss,descriptor


def verify_partition(record, descriptors):
    """Check scalar-law coverage only; this is not a backward/adoption receipt."""
    count = _verify(record)
    if type(descriptors) not in (list,tuple) or not 1 <= len(descriptors) <= count:
        raise ValueError("bounded complete chunk descriptor sequence required")
    next_start = 0
    for row in descriptors:
        if type(row) is not dict or set(row) != {
                "start","stop","keys","law_digest","continuation_sha256","weights_sha256"}:
            raise ValueError("exact chunk descriptor schema required")
        start,stop = row["start"],row["stop"]
        if type(start) is not int or type(stop) is not int or start != next_start or not start < stop <= count:
            raise ValueError("partition overlap, gap or order mismatch")
        if (row["keys"] != list(record.keys[start:stop])
                or row["law_digest"] != record.content_digest
                or row["continuation_sha256"] != _sha(record.continuation[start:stop])
                or row["weights_sha256"] != _sha(record.weights[start:stop])):
            raise ValueError("partition identity mismatch")
        next_start = stop
    if next_start != count:
        raise ValueError("partition omits finite-law atoms")
    return dict(atoms=count,chunks=len(descriptors),coverage_complete=True,
                model_backwards_verified=False,optimizer_steps=0,adoption_authorized=False)
