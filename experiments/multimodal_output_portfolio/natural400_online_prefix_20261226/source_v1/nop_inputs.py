"""One exposed observation from the original successful C owner, without a new Bank."""
import hashlib
import json
import sys
from dataclasses import dataclass
import numpy as np
from natural400_common import owned,checked
from natural400_frozen_c import Recovery,FrozenCInitial,SOURCE_MANIFEST

@dataclass(frozen=True)
class Inputs:
    owner:object
    kernel:object
    embedding:np.ndarray
    packet:object
    bank_index:int
    original_observation_identity:str
    original_C_provenance:dict

def subset(value,expected_binding_sha256):
    if type(value) is not FrozenCInitial:raise TypeError("Original successful-C restoration")
    provenance=value.provenance;gate=provenance["gate"];obs=value.observations
    if (provenance["split"]!="train" or provenance["source_manifest"]!=SOURCE_MANIFEST
            or gate["binding_sha256"]!=expected_binding_sha256
            or gate["all_47_original_cases_passed"] is not True
            or provenance["new_initializers"]!=0 or provenance["new_models"]!=0
            or provenance["new_codec_calls"]!=0 or provenance["targets_recovered"] is not False):
        raise ValueError("Original train-only C source and successful return required")
    obs.validate()
    if tuple(obs.indices)!=tuple(range(8,16)) or obs.split!="train" or len(obs.packets)!=8:
        raise ValueError("The fixed original exposed train8 order is required")
    checked(obs.embedding,(8,4,768),"original retained embedding words")
    embedding=owned(obs.embedding[0:1])
    if embedding.tobytes(order="C")!=obs.embedding[0:1].tobytes(order="C"):
        raise ValueError("N=1 input selection changed original words")
    value.owner.validate();value.kernel.check()
    return Inputs(value.owner,value.kernel,embedding,obs.packets[0],8,obs.identity,provenance)

def restore(binding,expected_binding_sha256,*,retain):
    if not callable(retain):raise TypeError("Immediate retained-return callback")
    raw=json.dumps(binding,sort_keys=True,separators=(",",":")).encode()
    if hashlib.sha256(raw).hexdigest()!=expected_binding_sha256:
        raise ValueError("Exact frozen original C binding")
    retain({"operation":"online_C_restoration","phase":"request","binding":binding,
            "canonical_binding_sha256":expected_binding_sha256})
    reader=Recovery(binding,retain=retain);value=None;primary=traceback=None
    try:value=reader.load("train")
    except BaseException as error:primary,traceback=error,sys.exc_info()[2]
    try:reader.close()
    except BaseException as error:
        if primary is None:primary,traceback=error,sys.exc_info()[2]
        else:
            try:print("Original C close failure: "+repr(error),file=sys.stderr,flush=True)
            except BaseException:pass
    if primary is not None:raise primary.with_traceback(traceback)
    result=subset(value,expected_binding_sha256)
    retain({"operation":"online_C_restoration","phase":"returned","return":result,
            "new_bank_reads":0,"old_score_fields_not_passed_to_inference":True})
    return result
