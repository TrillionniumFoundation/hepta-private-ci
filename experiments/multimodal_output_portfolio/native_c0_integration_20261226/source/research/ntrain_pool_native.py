"""Actual eight-context CE and matched objective-specific microbatch tilts."""
from dataclasses import dataclass
import math
import numpy as np
import natural400_bank as bank
import natural400_objective_native as objective
from natural400_common import checked, owned

@dataclass(frozen=True)
class Microbatch:
    positions:tuple
    indices:tuple
    embedding:np.ndarray
    packets:tuple
    observations_identity:str

def batches(observations):
    if type(observations) is not bank.Observations:
        raise TypeError("Original complete eight-row Observations")
    observations.validate()
    return tuple(Microbatch((start,start+1),observations.indices[start:start+2],
        owned(observations.embedding[start:start+2]),observations.packets[start:start+2],
        observations.identity) for start in (0,2,4,6))

def validate_objects(objects,*,scope):
    if type(objects) is not tuple or len(objects)!=4:
        raise ValueError("Four complete two-row objective returns")
    first=objects[0]
    for obj in objects:
        objective._admit_objective(obj.tree,obj)
        if (obj.scope!=scope or len(obj.tree.packets)!=2
            or obj.tree.owner.identity!=first.tree.owner.identity
            or obj.tree.kernel.source_id!=first.tree.kernel.source_id
            or obj.tree.static!=first.tree.static):
            raise ValueError("Same owner/kernel/mode/scope for all four batch objectives")
    return objects

def pool(objects,*,scope,expected_packets):
    validate_objects(objects,scope=scope)
    actual=tuple(p.identity for obj in objects for p in obj.tree.packets)
    if type(expected_packets) is not tuple or len(expected_packets)!=8 or actual!=expected_packets:
        raise ValueError("Complete original eight-context order; duplicates are not discarded")
    returned={}
    for which in ("recursive_ndu","external_ce"):
        batch_roots=owned(np.array([getattr(obj,which) for obj in objects],dtype="<f8"))
        # This is CE of four batch CEs, not their arithmetic average.
        root,tilt=objective._context(batch_roots)
        if (not math.isfinite(root) or np.any(tilt<=0)
            or abs(math.fsum(map(float,tilt))-1)>1e-12):
            raise FloatingPointError("Finite normalized complete-context tilt")
        returned[which]={"value":root,"batch_values":batch_roots,"batch_tilt":tilt,
                         "objective_identities":tuple(obj.identity for obj in objects)}
    return {"scope":scope,"context_count":8,"batch_size":2,"batches":4,
        "owner_identity":objects[0].tree.owner.identity,
        "kernel_source_id":objects[0].tree.kernel.source_id,"static":objects[0].tree.static,
        "packet_identities":tuple(p.identity for obj in objects for p in obj.tree.packets),
        "recursive_ndu":returned["recursive_ndu"]["value"],
        "external_ce":returned["external_ce"]["value"],
        "details":returned,"eta":4.0,"context_weights":(1/8,)*8,
        "conditional_law":"one original target quartet per original row",
        "biased_proposal_chain":scope==objective.PROPOSAL,
        "finite_sample_score_bar_is_pathwise_gradient":False}

def select_tilt(pooled,objects,which):
    if which not in ("recursive_ndu","external_ce") or pooled["scope"]!=objective.PROPOSAL:
        raise ValueError("Explicit proposal objective for the pooled cotangent")
    validate_objects(objects,scope=objective.PROPOSAL)
    row=pooled["details"][which]
    if row["objective_identities"]!=tuple(obj.identity for obj in objects):
        raise ValueError("Do not mix hard-root weights with proposal cotangents")
    checked(row["batch_tilt"],(4,),"same-proposal outer CE tilt")
    return row["batch_tilt"]
