"""Actual retained features and full NDU/CE gradients to the qualified Gram consumer."""
from fractions import Fraction
import hashlib
import numpy as np
from head_qp_bridge import HeadRequest, ALPHAS, solve_head, proposals
from qp_store import encoded, plain
from hq_contracts import arrays, head
from hq_objective import check
from hq_physics import check_cache


def words(matrix):
    value=np.asarray(matrix)
    if value.dtype!=np.float64 or not np.isfinite(value).all():
        raise ValueError("Complete finite F64 words are required before Gram admission")
    return tuple(tuple(float(x).hex() for x in row) for row in value)


def request(value,gradient,label):
    check(value);cache=value.generation.cache;check_cache(cache)
    if set(gradient)!={"weight","bias"}:
        raise ValueError("The complete head gradient layout differs")
    if gradient["weight"].shape!=(8,42) or gradient["bias"].shape!=(42,):
        raise ValueError("The complete head gradient dimensions differ")
    if len(cache.parent.observed)!=2 or len(cache.features)!=(1 if cache.mode=="static" else 2):
        raise ValueError("Only the fixed original two-context branches are admitted")
    rows=np.concatenate([np.concatenate((x,np.ones((2,1),dtype=np.float64)),axis=1)
                         for x in cache.features],axis=0)
    parameters=arrays(value.generation.head)
    theta=np.concatenate((parameters["weight"],parameters["bias"][None,:]),axis=0)
    grad=np.concatenate((gradient["weight"],gradient["bias"][None,:]),axis=0)
    row_map=tuple((event,context) for event in range(len(cache.features)) for context in (0,1))
    xw,tw,gw=words(rows),words(theta),words(grad)
    weights=tuple(Fraction(1,len(row_map)) for _ in row_map)
    bindings={"label":label,"anchor":cache.anchor.seal,"cache":cache.seal,
        "generation":value.generation.seal,"evaluation":value.seal,"head":value.generation.head.seal,
        "mode":cache.mode,"row_map_event_then_context":row_map,"x_words":xw,
        "theta_words":tw,"gradient_words":gw,"metric_weights":weights,
        "targets_enter_only_offline_objective_gradient":True}
    digest=hashlib.sha256(encoded(bindings)).hexdigest()
    req=HeadRequest(label+"/"+digest,xw,weights,tw,gw)
    # Only the reporting boundary is normalized; HeadRequest retains Fraction.
    return req,plain({**bindings,"request_identity":req.identity})


def solve_and_consume(value,gradient,label,log):
    req,bindings=request(value,gradient,label)
    log.begin(label)
    try:
        log.save("ACTUAL_REQUEST.json",{"request":req,"bindings":bindings})
        before=dict(log.work.counts)
        direction=solve_head(req,log.work)
        log.requests+=1
        log.save("PRODUCER_RETURN.json",direction)
        result=proposals(req,direction,log.work)
        log.consumers+=1
        log.save("CONSUMER_RETURN.json",result)
        current,again=request(value,gradient,label)
        log.emit("actual_binding_rechecked_before_use",same_request=current==req,
            same_bindings=again==bindings,before=before,after=dict(log.work.counts))
        if current!=req or again!=bindings:
            raise ValueError("The physical/evaluation/gradient binding changed during the exact solve")
        if (result["status"]!="proposed" or len(result["proposals"])!=3
                or tuple(x["alpha"] for x in result["proposals"])!=ALPHAS):
            raise ValueError("Nonrepresentable direction or incomplete fixed proposals; retain and stop")
        return result,bindings
    finally:
        log.end()


def actual_head(value,proposal,work):
    # This is the recorded proposal word conversion, not a second optimizer.
    candidate=proposal["candidate_words"]
    converted=[]
    for row in candidate:
        current=[]
        for word in row:
            work.tick("float_parses")
            current.append(float.fromhex(word))
        converted.append(current)
    matrix=np.array(converted,dtype=np.float64)
    if matrix.shape!=(9,42) or words(matrix)!=candidate:
        raise ValueError("The new physical decoder words differ from the checked consumer words")
    old=value.generation.head
    result=head(old.anchor,old.kind,matrix[:8],matrix[8])
    if words(np.concatenate((result.weight,result.bias[None,:]),axis=0))!=candidate:
        raise ValueError("The admitted physical head changed the exact consumer words")
    return result
