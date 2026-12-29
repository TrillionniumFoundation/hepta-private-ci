"""Fixed continuous all-node cotangents; no tariff, C0, objective or hard score."""
import math
import numpy as np
from ift_parameters import sine
STATE_NAMES=("boundary","active","age","escape")

def coefficient(shape,phase,frequency,scale):
    value=sine(shape,phase,frequency);denominator=float(np.sum(np.abs(value)))
    if not math.isfinite(denominator) or denominator<=0:
        raise ValueError("Positive finite fixed critic L1 norm")
    return value*(scale/denominator)

def build(tree):
    tree.validate()
    paths=sorted(tree.nodes,key=lambda x:(len(x),x))
    expected=1 if tree.static else 21
    if len(paths)!=expected:raise ValueError("Complete fixed static/dynamic tree")
    denominator=expected*(expected+1)/2
    hb,ab,kb,sb={},{},{},{}
    for i,path in enumerate(paths):
        node=tree.nodes[path];weight=(i+1)/denominator
        hb[path]=tuple(coefficient(a.shape,2.03+.11*m+.017*i,.0071+.0009*m,weight/8)
                       for m,a in enumerate(node.head_tape.outputs))
        forced=tree.static or len(path)==2
        ab[path]=(np.zeros_like(node.actor_logits) if forced else
                  coefficient(node.actor_logits.shape,2.71+.023*i,.37,weight/8))
        kb[path]={a:coefficient(step.probability_plus.shape,2.83+.13*a+.019*i,.53,weight/16)
                  for a,step in sorted(node.signals.items())}
        sb[path]={name:coefficient(a.shape,3.07+.17*j+.029*i,.031+.007*j,weight/16)
                  for j,(name,a) in enumerate(zip(STATE_NAMES,node.state.arrays()))}
    return {"head":hb,"actor":ab,"signal":kb,"state":sb,"path_order":paths,
            "static":tree.static,"forced_actor_bars_are_zero":True,
            "definition":"Fixed linear probe; independent nonconstant block weights; no path probability, C0, tariff or target",
            "expected_dot_blocks":9 if tree.static else 199}

def evaluate(tree,bars,meter):
    tree.validate()
    if (tree.static!=bars["static"] or
        tuple(sorted(tree.nodes,key=lambda x:(len(x),x)))!=tuple(bars["path_order"])):
        raise ValueError("One fixed critic topology")
    rows=[];total=None;failure=None
    def term(path,name,value,bar):
        if value.shape!=bar.shape:raise ValueError("Fixed block shape")
        meter.arithmetic("critic_dot_attempted")
        result=float(np.sum(value*bar))
        meter.arithmetic("critic_dot_completed")
        rows.append({"path":[list(e) for e in path],"block":name,"value":result})
        if not math.isfinite(result):raise FloatingPointError("Nonfinite returned critic term")
    try:
        for path in bars["path_order"]:
            node=tree.nodes[path]
            for m,value in enumerate(node.head_tape.outputs):
                term(path,"head_"+str(m),value,bars["head"][path][m])
            term(path,"actor_logits",node.actor_logits,bars["actor"][path])
            for action,step in sorted(node.signals.items()):
                term(path,"innovation_"+str(action),step.probability_plus,bars["signal"][path][action])
            for name,value in zip(STATE_NAMES,node.state.arrays()):
                term(path,name,value,bars["state"][path][name])
        meter.arithmetic("critic_fsum_attempted")
        total=math.fsum(row["value"] for row in rows)
        meter.arithmetic("critic_fsum_completed")
        if not math.isfinite(total):raise FloatingPointError("Nonfinite returned critic sum")
    except BaseException as error:
        failure=error
    finally:
        # No cooperative deadline check before preserving already returned scalars.
        meter.snapshot("critic_scalar_prefix",{"case":meter.case,"components":rows,"value":total,
            "error":None if failure is None else {"type":type(failure).__name__,"message":str(failure)},
            "expected_dot_blocks":bars["expected_dot_blocks"]})
    if failure is not None:raise failure
    if len(rows)!=bars["expected_dot_blocks"]:raise AssertionError("Complete critic blocks")
    return {"value":total,"components":rows,"dot_blocks":len(rows),
            "fixed_linear_critic":True,"new_NDU_CE_or_codec_evaluation":False}
