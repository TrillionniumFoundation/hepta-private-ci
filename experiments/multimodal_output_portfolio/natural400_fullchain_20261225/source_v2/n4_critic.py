"""A fixed linear probe of the continuous tree outputs, not an NDU objective."""
import math
import numpy as np
import natural400_heads as heads
from n4_fixtures import sine

STATE_NAMES=("boundary","active","age","escape")

def coefficient(shape,phase,frequency,scale):
    value=sine(shape,phase,frequency)
    denominator=np.sum(np.abs(value))
    if not np.isfinite(denominator) or denominator<=0:
        raise ValueError("Fixed nonconstant critic must have positive finite L1 norm")
    return value*(scale/denominator)

def build(tree):
    paths=sorted(tree.nodes,key=lambda x:(len(x),x))
    if len(paths)!=21:raise ValueError("The critic is fixed for the complete dynamic tree")
    head_bars,actor_bars,signal_bars,state_bars={},{},{},{}
    for i,path in enumerate(paths):
        node=tree.nodes[path];node_weight=(i+1)/231
        head_bars[path]=tuple(coefficient(a.shape,2.03+.11*m+.017*i,
            .0071+.0009*m,node_weight/8) for m,a in enumerate(node.head_tape.outputs))
        # A forced terminal's stored zero logits are not a differentiable actor call.
        actor_bars[path]=(coefficient(node.actor_logits.shape,2.71+.023*i,.37,node_weight/8)
                          if len(path)<2 else np.zeros_like(node.actor_logits))
        signal_bars[path]={a:coefficient(step.probability_plus.shape,2.83+.13*a+.019*i,
            .53,node_weight/16) for a,step in sorted(node.signals.items())}
        state_bars[path]={name:coefficient(a.shape,3.07+.17*j+.029*i,
            .031+.007*j,node_weight/16) for j,(name,a) in enumerate(zip(STATE_NAMES,node.state.arrays()))}
    return {"head":head_bars,"actor":actor_bars,"signal":signal_bars,"state":state_bars,
        "definition":"Fixed linear outputs; L1 block scaling; no path mass, targets, CE or hard quality",
        "path_order":paths,"actor_forced_terminal_bars_are_zero":True}

def evaluate(tree,bars,meter):
    tree.validate()
    if tuple(sorted(tree.nodes,key=lambda x:(len(x),x)))!=tuple(bars["path_order"]):
        raise ValueError("Fixed critic tree membership differs")
    rows=[]
    def term(path,name,value,bar):
        if value.shape!=bar.shape:raise ValueError("Critic block shape changed")
        meter.arithmetic("critic_dot_attempted")
        result=float(np.sum(value*bar))
        meter.arithmetic("critic_dot_completed")
        rows.append({"path":[list(e) for e in path],"block":name,"value":result})
        if not math.isfinite(result):raise FloatingPointError("Nonfinite critic block")
    for path in bars["path_order"]:
        node=tree.nodes[path]
        for m,output in enumerate(node.head_tape.outputs):
            term(path,"head_"+str(m),output,bars["head"][path][m])
        term(path,"actor_logits",node.actor_logits,bars["actor"][path])
        for a,step in sorted(node.signals.items()):
            term(path,"innovation_"+str(a),step.probability_plus,bars["signal"][path][a])
        for name,value in zip(STATE_NAMES,node.state.arrays()):
            term(path,name,value,bars["state"][path][name])
    meter.arithmetic("critic_fsum_attempted")
    total=math.fsum(row["value"] for row in rows)
    meter.arithmetic("critic_fsum_completed")
    return {"value":total,"components":rows,"dot_blocks":len(rows),
        "fixed_linear_critic":True,"new_objective_or_codec_evaluation":False}
