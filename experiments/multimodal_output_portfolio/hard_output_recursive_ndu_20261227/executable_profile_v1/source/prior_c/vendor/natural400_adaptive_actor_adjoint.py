"""Physical/input/head VJP for explicitly supplied proposal cotangents.

This is not a derivative of argmax, round, serialized bytes or hard quality.
"""
import numpy as np
import qvi_batch as q
import natural400_adaptive_actor_core as core
import initial_walsh_field as initial
import natural400_heads as heads
import natural400_input as inp
import learned_mass_readout as readout
from natural400_common import checked,stable_tanh_derivative,finite_all
NAMES=("boundary","active","age","escape")

def proposal_pullback(tree,head_bars,actor_logit_bars,signal_probability_bars,state_bars):
    tree.validate();owner=tree.owner;n=len(tree.packets);paths=set(tree.nodes)
    if any(type(x) is not dict or set(x)!=paths for x in
           (head_bars,actor_logit_bars,signal_probability_bars,state_bars)):
        raise ValueError("Explicit complete cotangent maps for every retained node")
    result={name:np.zeros_like(getattr(owner,name)) for name in core.SHAPES}
    result["head_weights"]=tuple(np.zeros_like(a) for a in owner.head_owner.weights)
    result["head_biases"]=tuple(np.zeros_like(a) for a in owner.head_owner.biases)
    result["readout_weights"]={k:np.zeros_like(getattr(owner.readout_weights,k)) for k in readout.SHAPES}
    carry={};xbar=np.zeros((n,5),dtype="<f8")
    for path,node in tree.nodes.items():
        incoming=state_bars[path]
        if type(incoming) is not dict or set(incoming)!=set(NAMES):
            raise ValueError("All four explicit state cotangent arrays")
        arrays=[]
        for name,template in zip(NAMES,node.state.arrays()):
            arrays.append(checked(incoming[name],template.shape,name+" cotangent").copy())
        carry[path]=q.State(*arrays)
        rawbar=checked(actor_logit_bars[path],(n,3),"actor-logit cotangent")
        if (tree.static or len(path)==2) and np.any(rawbar!=0):
            raise ValueError("Forced emit has zero actor-logit derivative")
        hp=heads.pullback(owner.head_owner,node.head_tape,head_bars[path])
        for total,bar in zip(result["head_weights"],hp["weights"]):total+=bar
        for total,bar in zip(result["head_biases"],hp["biases"]):total+=bar
        result["actor_w"]+=node.actor_features.T@rawbar
        result["actor_b"]+=rawbar.sum(axis=0)
        # This parameter derivative is retained even at actor_mass==0.
        result["actor_mass"]+=node.readout_tape.output[:,8:].T@rawbar
        visible_bar=rawbar@owner.actor_w.T
        expected=set() if tree.static or len(path)==2 else {1,2}
        probs=signal_probability_bars[path]
        if type(probs) is not dict or set(probs)!=expected:
            raise ValueError("Exact internal-innovation branch cotangents")
        for action in sorted(expected):
            bar=checked(probs[action],(n,),"innovation-probability cotangent")
            visible_bar+=tree.kernel.pullback(node.signals[action],bar)
        feature_bar=hp["features"].copy()
        feature_bar[:,:8]+=visible_bar[:,:8]
        # Kernel features remain15-dimensional. Only the routing residual
        # contributes this extra learned-mass cotangent, exactly once.
        if np.any(owner.actor_mass!=0):
            feature_bar[:,8:]+=rawbar@owner.actor_mass.T
        xbar+=visible_bar[:,8:13]
        rb=readout.pullback(node.readout_tape,feature_bar)
        for name,a in zip(NAMES,carry[path].arrays()):a+=rb["state"][name]
        for name in readout.SHAPES:result["readout_weights"][name]+=rb["weights"][name]
    edges=0
    for path in sorted(tree.nodes,key=len,reverse=True):
        if not path:continue
        parent,(action,sign)=path[:-1],path[-1]
        trace=tree.nodes[parent].segments[action,sign]
        body,held,previous=q.pullback(trace,np.zeros((core.TICKS+1,n,8),dtype="<f8"),
                                     terminal=carry[path])
        result["body"]+=body;held_bar=held.sum(axis=0);xbar+=held_bar
        slope=core.OFFSET*stable_tanh_derivative(owner.driver_raw[action-1]+sign*core.DELTA)
        result["driver_raw"][action-1]+=held_bar.sum(axis=0)*slope
        for dest,bar in zip(carry[parent].arrays(),previous.arrays()):dest+=bar
        edges+=1
    # Every edge and every node-local state seed has reached this one root.
    first=initial.pullback(tree.initial_tape,carry[()])
    result["body"]+=first["body"];result["adapter"]+=first["adapter"]
    result["initial_weights"]=first["initial_weights"]
    upstream=inp.pullback(tree.input_tape,xbar+first["encoded"])
    result["input_weights"]={k:upstream[k] for k in inp.SHAPES}
    # Distinct direct3076 and old five-coordinate bridge paths are added once.
    upstream["embedding"]+=first["embedding"]
    upstream["missing"]+=first["missing"]
    finite_all(tuple(result[k] for k in core.SHAPES)+
               result["head_weights"]+result["head_biases"]+
               tuple(result["input_weights"].values())+
               tuple(result["initial_weights"].values())+
               tuple(result["readout_weights"].values())+
               (upstream["embedding"],upstream["missing"]))
    return result,{"embedding":upstream["embedding"],"missing":upstream["missing"]},{
        "complete_edge_reverse_sweeps":edges,"initial_reverse_sweeps":1,
        "walsh_initial_reverse_sweeps":1,"legacy_initial_reverse_sweeps":int(tree.initial_tape.owner.mode=="legacy_exact"),
        "input_bridge_reverse_sweeps":1,"direct_embedding_missing_added_once":True,
        "learned_readout_reverse_examples":n*len(tree.nodes),
        "learned_readout_parameter_blocks":2,
        "actor_mass_parameter_blocks":1,
        "actor_mass_cotangent_added_once":True,
        "full_state_carry":True,"foundation_encoder_updated":False,
        "hard_codec_derivative_claimed":False,
        "scope":"Explicit retained-tree VJP; objective semantics belong to supplied cotangents"}
