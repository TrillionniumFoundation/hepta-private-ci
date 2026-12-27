"""Target-free complete eight-row generations precede every candidate's scoring."""
from dataclasses import dataclass
import numpy as np
import natural400_core as core
import natural400_terminal as terminal
import natural400_objective as objective
import natural400_bank as bank
from ntrain_pool import batches, pool

@dataclass(frozen=True)
class GeneratedBatch:
    indices:tuple
    positions:tuple
    tree:object
    emissions:dict
    retained:dict

@dataclass(frozen=True)
class EvaluatedBatch:
    generated:GeneratedBatch
    scores:dict
    objective:object

def latest(m,operation):
    if not m.completed:raise ValueError("No completely retained original call")
    call_id,row=next(reversed(m.completed.items()))
    if row["operation"]!=operation or row["phase"]!=m.phase or row["case"]!=m.case:
        raise ValueError("Immediate retained call identity differs")
    return {"call_id":call_id,**row}

def generation_view(group):
    return {"indices":group.indices,"positions":group.positions,
        "tree_identity":group.tree.identity,"owner_identity":group.tree.owner.identity,
        "retained":group.retained,"static":group.tree.static,
        "packet_identities":tuple(p.identity for p in group.tree.packets)}

def ids(observations):
    observations.validate()
    return tuple(p.identity for p in observations.packets)

def full_static(m,owner,kernel,observations,label):
    if type(observations) is not bank.Observations:raise TypeError("Complete original N8 batch")
    observations.validate();m.case=label
    tree=core.forward(owner,observations.embedding,observations.packets,kernel,static=True)
    tr=latest(m,"tree_forward")
    emitted=core.emit_all(tree);er=latest(m,"emit_all")
    returned=GeneratedBatch(observations.indices,tuple(range(8)),tree,emitted,{"tree":tr,"emissions":er})
    m.keep(label+"_all_generated",generation_view(returned))
    return returned

def forest(m,owner,kernel,observations,*,static,label):
    observations.validate()
    result=[]
    for number,part in enumerate(batches(observations)):
        m.case=label+"_batch"+str(number)
        tree=core.forward(owner,part.embedding,part.packets,kernel,static=static)
        tr=latest(m,"tree_forward")
        emitted=core.emit_all(tree);er=latest(m,"emit_all")
        result.append(GeneratedBatch(part.indices,part.positions,tree,emitted,{"tree":tr,"emissions":er}))
    result=tuple(result)
    m.keep(label+"_all8_generated",tuple(generation_view(x) for x in result))
    m.store.event("candidate_all_eight_generated",{
        "label":label,"owner_identity":owner.identity,"static":static,
        "observations_identity":observations.identity,"indices":list(observations.indices),
        "tree_identities":[r.tree.identity for r in result],
        "actual_complete_emission_rows":sum(len(rows) for r in result for rows in r.emissions.values()),
        "target_access_in_generation":False})
    return result

def score_full_static(m,generated,targets,adapter,label):
    m.case=label
    if generated.positions!=tuple(range(8)) or not generated.tree.static:
        raise ValueError("Original complete N8 static generation required")
    scores=terminal.score_tree(generated.tree,generated.emissions,targets);sr=latest(m,"score_tree")
    value=objective.evaluate_actual(generated.tree,scores,adapter,retain_c0=m.c0_retainer());vr=latest(m,"objective_actual")
    returned=EvaluatedBatch(generated,scores,value)
    m.keep(label+"_returned",{"generation":generation_view(generated),"scores":sr,"objective":vr,
                             "objective_identity":value.identity})
    return returned

def score_forest(m,generated,observations,targets,adapter,label):
    if type(generated) is not tuple or len(generated)!=4 or type(targets) is not tuple or len(targets)!=8:
        raise ValueError("All four generated batches and all eight original target rows")
    expected=batches(observations)
    for a,b in zip(generated,expected):
        if a.positions!=b.positions or a.indices!=b.indices or tuple(p.identity for p in a.tree.packets)!=tuple(p.identity for p in b.packets):
            raise ValueError("Exact complete eight-row generation order")
    result=[];retained=[]
    for number,item in enumerate(generated):
        m.case=label+"_batch"+str(number)
        local=tuple(targets[index] for index in item.positions)
        scores=terminal.score_tree(item.tree,item.emissions,local);sr=latest(m,"score_tree")
        value=objective.evaluate_actual(item.tree,scores,adapter,retain_c0=m.c0_retainer());vr=latest(m,"objective_actual")
        result.append(EvaluatedBatch(item,scores,value))
        retained.append({"generation":generation_view(item),"scores":sr,"objective":vr,"identity":value.identity})
    result=tuple(result)
    pooled=m.call("pool_actual",pool,tuple(x.objective for x in result),
                  scope=objective.ACTUAL,expected_packets=ids(observations))
    m.keep(label+"_all8_scored",{"batches":tuple(retained),"pooled":pooled})
    return result,pooled

def check_observations(actual,original):
    if (actual.indices!=original.indices or actual.split!=original.split
        or actual.identity!=original.identity or ids(actual)!=ids(original)
        or actual.groups!=original.groups):
        raise ValueError("Current original bank observations differ from retained qualification")
    for name in ("embedding","missing"):
        a,b=getattr(actual,name),getattr(original,name)
        if a.dtype!=b.dtype or a.shape!=b.shape or a.tobytes()!=b.tobytes():
            raise ValueError("Original observed feature words differ")
