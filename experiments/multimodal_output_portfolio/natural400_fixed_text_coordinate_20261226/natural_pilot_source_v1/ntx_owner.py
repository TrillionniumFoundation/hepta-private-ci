"""Only94 consumed text rows at one byte position;1598 original words."""
from hashlib import sha256
import numpy as np
import natural400_heads as heads
from nhp_owner import blocks, with_head
from text_replace_distance import ASCII
from text_replace_head_plan import constant_head_plan

def change_report(original,candidate,position):
    left,right=blocks(original),blocks(candidate)
    rows={};changed=outside=allowed=0
    indices=tuple(position*257+a for a in ASCII)
    for name,a in left.items():
        b=right[name]
        if a.shape!=b.shape or a.dtype!=b.dtype:raise ValueError("Original17-block layout")
        diff=a.view(np.uint64)!=b.view(np.uint64)
        mask=np.zeros(a.shape,dtype=bool)
        if name=="head_w0":mask[list(indices),:]=True
        if name=="head_b0":mask[list(indices)]=True
        count=int(np.count_nonzero(diff));bad=int(np.count_nonzero(diff & ~mask))
        rows[name]={"changed_words":count,"unselected_changed_words":bad,
          "original_sha256":sha256(a.tobytes()).hexdigest(),"candidate_sha256":sha256(b.tobytes()).hexdigest()}
        changed+=count;outside+=bad;allowed+=int(mask.sum())
    return {"passed":allowed==1598 and outside==0 and changed<=1598,
       "original_owner":original.identity,"candidate_owner":candidate.identity,
       "parameter_words":825327,"allowed_words":allowed,"changed_words":changed,
       "unselected_changed_words":outside,"blocks":rows,"position":position}

def materialize(original,position,code):
    original.validate()
    if type(position) is not int or not 0<=position<63:
        raise ValueError("Admitted single byte position")
    if type(code) is not int or code not in ASCII:
        raise ValueError("One non-incumbent consumed ASCII33..126")
    weights,biases=list(original.head_owner.weights),list(original.head_owner.biases)
    plan=constant_head_plan(position,code)
    weights[0]=weights[0].copy();biases[0]=biases[0].copy()
    for row in plan["rows"]:
        i=row["flattened_output_row"]
        weights[0][i,:]=0.0;biases[0][i]=row["bias"]
    # The incumbent runner branch never calls this constructor.
    candidate=with_head(original,heads.make_owner(tuple(weights),tuple(biases)))
    change=change_report(original,candidate,position)
    if not change["passed"]:raise AssertionError("Unselected original word changed")
    return {"candidate":candidate,"position":position,"code":code,"plan":plan,
            "owner_change":change,"hard_generation_not_yet_done":True,
            "new_random_initialization":False}
