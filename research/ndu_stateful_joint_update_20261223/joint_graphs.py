"""Same-generated-graph native CE reference and complete tensor evidence."""
import math
import torch
from joint_recording import need,save_bundle,put_json
from stateful_phase_media import checked
from stateful_recursive import child_key

def native_shadow(tree,scored):
    """Only this fixed terminal profile: c=0, gamma=beta=kappa=1."""
    policy={key:torch.log_softmax(logits,dim=0) for key,logits in tree.policy_logits}
    logs=[]
    for leaf in tree.terminals:
        path=leaf.path
        if leaf.depth==0:
            mass=policy["root"][4]
        else:
            a,sign=path[:2];key=child_key(a,sign)
            mass=policy["root"][a]-math.log(2)
            mass=mass+policy[key][4 if leaf.depth==1 else path[2]]
            if leaf.depth==2:mass=mass-math.log(2)
        logs.append(mass)
    log_mass=torch.stack(logs)
    reward=torch.stack(scored.terminal_rewards)
    root=-torch.logsumexp(log_mass-reward,dim=0)
    values=[root]
    for key,_ in tree.states[1:]:
        conditional=[]
        for i,leaf in enumerate(tree.terminals):
            if leaf.depth and child_key(*leaf.path[:2])==key:
                action=4 if leaf.depth==1 else leaf.path[2]
                lm=policy[key][action]-(math.log(2) if leaf.depth==2 else 0.)
                conditional.append(lm-reward[i])
        need(len(conditional)==9,"Complete child terminal partition")
        values.append(-torch.logsumexp(torch.stack(conditional),dim=0))
    return {"root":root,"node_values":torch.stack(values),"log_mass":log_mass,
       "physical_mass":torch.exp(log_mass),
       "terminal_risk_mass":torch.softmax(log_mass-reward,dim=0)}

def graph_descriptor(tree,scored=None):
    value={"schema":"stateful-generated-soft-graph-v1",
       "states":[{"key":key,"remaining":s.remaining,"macro_steps":s.physical_macro_steps}
                 for key,s in tree.states],
       "payload_modes":[o.mode for o in tree.outputs],
       "terminals":[{"cache":list(t.payload_indices),"depth":t.depth,"path":list(t.path)}
                    for t in tree.terminals],
       "edges":[list(edge) for edge in tree.edge_destinations],
       "soft_feedback_not_serialized_codec":True,
       "raw_head_source":"Every actual output Tensor returned by generate_two_step",
       "readout_source":"Derived from that retained actual F64 physical state",
       "physics_ctx_trace_serialized":False}
    if scored is not None:
        value["recursive_slots"]=[{"node":s.node,"action":s.action,"edge":s.edge,"field":s.field}
                                  for s in scored.layout.slots]
    return value

def state_arrays(tree):
    result=[]
    for key,state in tree.states:
        result.extend(((key+"/physical",state.physical),
            (key+"/readout32",((state.physical.reshape(16)+.2)/.1).to(torch.float32))))
    result.extend((key+"/floor_logit",v) for key,v in tree.policy_logits)
    for i,step in enumerate(tree.steps):
        result.extend(((f"step_{i}/features",step.features),
                       (f"step_{i}/held",step.held_input),
                       (f"step_{i}/observed_feedback",step.state.observations[-1].feedback)))
    return tuple(result)

def save_generated(store,prefix,tree):
    put_json(store,prefix+"/graph.json",graph_descriptor(tree))
    save_bundle(store,prefix+"/raw_heads",tuple((f"payload_{i:02d}",o.raw)
                                                   for i,o in enumerate(tree.outputs)))
    save_bundle(store,prefix+"/state_arrays",state_arrays(tree))

def save_scored(store,prefix,tree,scored,proxy,shadow):
    need(len(proxy)==76,"All head scores retained")
    put_json(store,prefix+"/scored_graph.json",graph_descriptor(tree,scored))
    arrays=[("loss",torch.stack([x.loss for x in proxy])),
            ("q",torch.stack([x.q for x in proxy])),
            ("corrected",torch.stack([x.corrected for x in proxy])),
            ("terminal_utilities",torch.stack(scored.terminal_utilities)),
            ("terminal_charges",torch.tensor(scored.terminal_charges,dtype=torch.float64)),
            ("terminal_rewards",torch.stack(scored.terminal_rewards)),
            ("recursive_parameters",scored.parameters),("recursive_root_value",scored.value)]
    arrays.extend((key,value) for key,value in shadow.items())
    save_bundle(store,prefix+"/scored_arrays",tuple(arrays))

def tracked_tensors(tree,scored,proxy):
    heads=tuple((f"payload_{i:02d}",o.raw) for i,o in enumerate(tree.outputs))
    other=[]
    other.extend((key+"/physical",s.physical) for key,s in tree.states)
    other.extend((key+"/floor_logit",v) for key,v in tree.policy_logits)
    for i,step in enumerate(tree.steps):
        other.extend(((f"step_{i}/features",step.features),(f"step_{i}/held",step.held_input)))
    for i,p in enumerate(proxy):
        other.extend(((f"payload_{i:02d}/loss",p.loss),(f"payload_{i:02d}/q",p.q),
                      (f"payload_{i:02d}/corrected",p.corrected)))
    other.extend((f"terminal_{i:02d}/utility",v) for i,v in enumerate(scored.terminal_utilities))
    other.extend((f"terminal_{i:02d}/reward",v) for i,v in enumerate(scored.terminal_rewards))
    other.extend((("recursive_parameters",scored.parameters),("recursive_root_value",scored.value)))
    all_tensors=heads+tuple(other)
    need(len({id(v) for _,v in all_tensors})==len(all_tensors),"Distinct tracked tensor objects")
    need(all(v.requires_grad for _,v in all_tensors),"Every retained VJP input is differentiable")
    return heads,tuple(other)

def save_intermediate_gradients(store,prefix,groups,gradients):
    heads,other=groups
    need(len(gradients)==len(heads)+len(other),"Complete intermediate gradient list")
    save_bundle(store,prefix+"/grad_raw_heads",
                tuple((name,g) for (name,_),g in zip(heads,gradients[:len(heads)])))
    rest=tuple((name,g) for (name,_),g in zip(other,gradients[len(heads):]))
    save_bundle(store,prefix+"/grad_intermediates",rest)
    # The actual differentiable feedback flowed through features[21:37].
    # Saved observation clones are provenance values, not new VJP inputs.
    partial=tuple((name.replace("/features","/feedback_partial"),g[21:37])
                  for name,g in rest if name.endswith("/features"))
    save_bundle(store,prefix+"/grad_feedback_partials",partial)

def objective_summary(values,native):
    a=torch.stack(values);b=torch.stack(native)
    checked(a,(8,),torch.float64,"Eight conditional NDU values")
    checked(b,(8,),torch.float64,"Eight native conditional CE values")
    delta=(a-b).abs();bound=2e-11+2e-10*torch.maximum(a.abs(),b.abs())
    mean=a.mean()
    pooled=-torch.logsumexp(-a,dim=0)+math.log(8)
    return {"schema":"stateful-conditional-objectives-v1",
        "conditional_recursive":[float(x) for x in a],
        "conditional_native":[float(x) for x in b],
        "training_J_mean_conditional":float(mean),
        "native_mean_conditional":float(b.mean()),
        "pooled_diagnostic_CE":float(pooled),
        "pooled_minus_mean":float(pooled-mean),
        "value_comparison_passed":bool((delta<=bound).all()),
        "maximum_value_absolute_error":float(delta.max()),
        "value_bound":"2e-11 + 2e-10 * max(abs(a),abs(b))",
        "optimized_aggregation":"mean of eight conditional CE values",
        "pooled_is_readonly_diagnostic":True,
        "jensen_scope":"pooled <= mean in the ideal compatible kappa=1 terminal model"}
