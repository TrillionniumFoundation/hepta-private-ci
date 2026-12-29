"""Explicit scalar reports and complete NPZ checkpoints; originals stay in frames."""
from fractions import Fraction
import hashlib
import io
import math
import numpy as np
import n4_fraction
from ntrain_parameters import NAMES, admit, identity

def json_words(value):
    if type(value) is Fraction:return n4_fraction.encode(value)
    if value is None or type(value) in (str,bool,int):return value
    if type(value) is float:
        if not math.isfinite(value):raise ValueError("Finite report scalar required")
        return value
    if type(value) in (tuple,list):return [json_words(x) for x in value]
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise TypeError("String-key report required; tensor/path maps remain in frames")
        return {key:json_words(child) for key,child in value.items()}
    raise TypeError("Cannot stringify original returned objects: "+type(value).__name__)

def checkpoint(parameters,kernel):
    admit(parameters);kernel.check()
    arrays={name:parameters[name] for name in NAMES}
    arrays.update(kernel_weight=kernel.weight,kernel_bias=kernel.bias)
    output=io.BytesIO();np.savez(output,**arrays);raw=output.getvalue()
    with np.load(io.BytesIO(raw),allow_pickle=False) as check:
        if set(check.files)!=set(arrays):raise ValueError("Complete checkpoint layout")
        for name,array in arrays.items():
            recovered=check[name]
            if (recovered.dtype!=array.dtype or recovered.shape!=array.shape
                or recovered.tobytes()!=array.tobytes()):
                raise ValueError("Checkpoint original parameter words differ")
    return {"raw":raw,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
        "parameter_identity":identity(parameters),"kernel_source_id":kernel.source_id,
        "parameter_words":825327,"frozen_kernel_words":32,"optimizer_state_words":0,
        "scope":"Exact weights; this explicit one-round proposal has no Adam state"}

def scalar_pool_view(pooled):
    return {k:pooled[k] for k in ("scope","context_count","batch_size","batches","owner_identity",
        "kernel_source_id","static","packet_identities","recursive_ndu","external_ce",
        "eta","context_weights","biased_proposal_chain")}
