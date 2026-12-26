"""Continuous independent G/M objective checks; no hard-codec finite differences."""
from dataclasses import replace
import math
import numpy as np
import qvi_batch as q
import natural400_core as core
import natural400_objective as obj
from natural400_kernel import FrozenInnovationKernel,INTERIOR
import n4_fixtures as f
from nobj_matrix import A_CASES,H
from nobj_support import InjectedRetentionStop,dot_maps,physical,words_equal

OBJECTIVES=("recursive_ndu","external_ce")
def run(m,fixture,adapter):
    m.phase="A";m.case="base"
    owner=f.owner(fixture["parameters"])
    base=core.forward(owner,fixture["embedding"],fixture["packets"],fixture["kernel"])
    m.keep("continuous_base_tree",base)
    paths=tuple(sorted(base.nodes,key=lambda p:(len(p),p)))
    grid=np.arange(42,dtype="<f8").reshape(21,2)
    G={p:np.array(.55+.002*grid[j],dtype="<f8") for j,p in enumerate(paths)}
    M={p:np.array(.30+.003*grid[j],dtype="<f8") for j,p in enumerate(paths)}
    dg=f.direction((21,2),2.03,.31);dm=f.direction((21,2),2.11,.43)
    dG={p:dg[j].copy() for j,p in enumerate(paths)}
    dM={p:dm[j].copy() for j,p in enumerate(paths)}
    kernel_direction=f.direction((15,2),2.29,.23)
    preference_direction=f.direction((2,8),2.37,.29)
    m.keep("continuous_inputs",{"G":G,"M":M,"dG":dG,"dM":dM,
       "kernel_weight_direction":kernel_direction,"preference_boundary_direction":preference_direction})
    ret=m.c0_retainer()
    baseline=obj.evaluate_independent_inputs(base,G,M,adapter,retain_c0=ret)
    m.keep("continuous_base_objective",baseline)
    bars={which:obj.cotangents(base,baseline,which=which,retain_c0=ret) for which in OBJECTIVES}
    gradients={which:physical(base,bars[which]) for which in OBJECTIVES}
    for which in OBJECTIVES:m.keep("complete_"+which+"_vjp",gradients[which])
    comparisons=[]
    for which_map,direction,case in (("G",dG,A_CASES[0]),("M",dM,A_CASES[1])):
        m.case=case;returns=[]
        for sign in (1,-1):
            varied={p:((G if which_map=="G" else M)[p]+sign*H*direction[p]) for p in paths}
            value=obj.evaluate_independent_inputs(base,varied if which_map=="G" else G,
                varied if which_map=="M" else M,adapter,retain_c0=ret)
            m.keep("independent_"+which_map+("_plus" if sign==1 else "_minus"),value)
            returns.append(value)
        rows=[];ok=True
        for which in OBJECTIVES:
            key="terminal_quality_bars" if which_map=="G" else "terminal_external_moment_bars"
            analytic=dot_maps(bars[which][key],direction)
            row,passed=m.fd(which_map+"_"+which,getattr(returns[0],which),getattr(returns[1],which),analytic)
            rows.append(row);ok=ok and passed
        comparisons.extend(rows);m.finish_case("A",case,{"comparisons":rows},ok)
    variations={}
    for name,case in (("actor_w",A_CASES[2]),("kernel_w",A_CASES[3]),("body",A_CASES[4])):
        m.case=case;returns=[]
        for sign in (1,-1):
            if name=="kernel_w":
                kernel=m.call("kernel_owner",FrozenInnovationKernel,
                    fixture["kernel"].weight+sign*H*kernel_direction,fixture["kernel"].bias)
                changed=owner
            else:
                changed=f.perturbed(fixture,name,sign*H,owner);kernel=fixture["kernel"]
            tree=core.forward(changed,fixture["embedding"],fixture["packets"],kernel)
            m.keep(name+("_plus_tree" if sign==1 else "_minus_tree"),tree)
            variations[name,sign]=tree
            value=obj.evaluate_independent_inputs(tree,G,M,adapter,retain_c0=ret)
            m.keep(name+("_plus_objective" if sign==1 else "_minus_objective"),value)
            returns.append(value)
        rows=[];ok=True
        for which in OBJECTIVES:
            if name=="body":
                analytic=float(np.sum(gradients[which][0]["body"]*fixture["directions"]["body"]))
            elif name=="actor_w":
                analytic=math.fsum(float(np.sum(bars[which]["actor_logit_bars"][p]*
                    (base.nodes[p].actor_features@fixture["directions"]["actor_w"]))) for p in paths)
            else:
                analytic=math.fsum(float(np.sum(bars[which]["signal_probability_bars"][p][a]*
                    INTERIOR*q.sigmoid_derivative(base.nodes[p].signals[a].raw)*
                    (base.nodes[p].actor_features@kernel_direction[:,a-1])))
                    for p in paths if len(p)<2 for a in (1,2))
            row,passed=m.fd(name+"_"+which,getattr(returns[0],which),getattr(returns[1],which),analytic)
            rows.append(row);ok=ok and passed
        comparisons.extend(rows);m.finish_case("A",case,{"comparisons":rows},ok)
    m.case=A_CASES[5]
    parent=();action=1
    children=np.stack([baseline.values[((action,sign),)] for sign in (-1,1)],axis=1)
    credit=-bars["recursive_ndu"]["fee_bars"]["continue"][parent][action]
    local=np.array(bars["recursive_ndu"]["c0_reverse_records"][parent,action]["full_state"],dtype="<f8")
    actual=[]
    for sign in (1,-1):
        state=base.nodes[parent].state.copy()
        state.boundary+=sign*H*preference_direction
        step=adapter.forward(state,children.tolist(),
            base.nodes[parent].signals[action].probability_plus.tolist(),
            bounds=adapter.driver.ContinuationBox(-.35,1.),
            current_fees=[core.REFINE_UNITS*core.PRICE]*2)
        actual.append(math.fsum(float(a)*float(b) for a,b in zip(credit,step.values)))
    analytic=float(np.sum(local[:,:8]*preference_direction))
    row,ok=m.fd("isolated_preference",actual[0],actual[1],analytic)
    comparisons.append(row)
    m.finish_case("A",A_CASES[5],{"comparison":row,"fixed_incoming_credit":credit,
        "state_partial_only_not_a_modified_tree":True},ok)
    forced=all(np.all(bars[w]["actor_logit_bars"][p]==0)
        and bars[w]["signal_probability_bars"][p]=={} for w in OBJECTIVES for p in paths if len(p)==2)
    heads_zero=all(np.all(a==0) for w in OBJECTIVES for p in paths for a in bars[w]["head_bars"][p])
    independent_zeros=all(np.all(bars["external_ce"]["terminal_quality_bars"][p]==0)
        and np.all(bars["recursive_ndu"]["terminal_external_moment_bars"][p]==0) for p in paths)
    m.finish_case("A",A_CASES[6],{"forced_emit_zero_bars":forced,"independent_head_bars_zero":heads_zero,
        "cross_objective_independent_leaf_bars_zero":independent_zeros},forced and heads_zero and independent_zeros)
    layout=all(np.array(row["full_state"]).shape==(2,400)
        and np.all(np.array(row["full_state"])[:,8:]==0)
        for row in bars["recursive_ndu"]["c0_reverse_records"].values())
    external_zero=all(np.all(a==0) for d in bars["external_ce"]["state_bars"].values() for a in d.values())
    m.finish_case("A",A_CASES[7],{"C0_local_boundary_only":layout,"external_local_state_zero":external_zero},
                  layout and external_zero)
    masses=baseline.physical_path_mass.sum(axis=1)
    ledger=baseline.metrics
    m.finish_case("A",A_CASES[8],{"metrics":ledger,"physical_mass":masses},
        ledger["base_init_units"]==7 and ledger["emit_units"]==9 and ledger["refine_units"]==18
        and ledger["maximum_path_units"]==52 and np.max(np.abs(masses-1))<=2e-13)
    reverse_ok=all(g[2]["complete_edge_reverse_sweeps"]==20
        and g[2]["initial_reverse_sweeps"]==1 and g[2]["full_state_carry"] is True for g in gradients.values())
    m.finish_case("A",A_CASES[9],{"reverse_ledgers":{k:v[2] for k,v in gradients.items()},
        "body_direction_contains_physics_and_local_preference":True},reverse_ok)
    bad=dict(G);bad[paths[0]]=bad[paths[0]].copy();bad[paths[0]][0]=np.nan
    m.refuse("A",A_CASES[10],lambda:obj.evaluate_independent_inputs(base,bad,M,adapter,retain_c0=ret))
    bad_m=dict(M);bad_m[paths[0]]=bad_m[paths[0]].copy();bad_m[paths[0]][0]=0.
    m.refuse("A",A_CASES[11],lambda:obj.evaluate_independent_inputs(base,G,bad_m,adapter,retain_c0=ret))
    missing=dict(G);missing.pop(paths[-1])
    m.refuse("A",A_CASES[12],lambda:obj.evaluate_independent_inputs(base,missing,M,adapter,retain_c0=ret))
    m.refuse("A",A_CASES[13],lambda:obj.cotangents(variations["actor_w",1],baseline,
        which="recursive_ndu",retain_c0=ret))
    changed=replace(baseline,recursive_ndu=baseline.recursive_ndu+.01)
    m.refuse("A",A_CASES[14],lambda:obj.cotangents(base,changed,which="recursive_ndu",retain_c0=ret))
    m.refuse("A",A_CASES[15],lambda:obj.cotangents(base,baseline,which="not_an_objective",retain_c0=ret))
    params=dict(fixture["parameters"]);params["body"]=params["body"].copy();params["body"][:20]=0.
    collision_owner=f.owner(params,owner,("body",))
    collision=core.forward(collision_owner,fixture["embedding"],fixture["packets"],fixture["kernel"])
    m.keep("legal_collision_tree",collision)
    identical=all(all(words_equal(left,right) for left,right in zip(
        collision.nodes[p+((action,-1),)].state.arrays(),collision.nodes[p+((action,1),)].state.arrays()))
        for p in paths if len(p)<2 for action in (1,2))
    m.snapshot("collision_state_word_check",{"all_siblings_identical":identical})
    if not identical:raise AssertionError("Legal input-drive-zero fixture did not yield identical state words")
    m.refuse("A",A_CASES[16],lambda:obj.evaluate_independent_inputs(collision,G,M,adapter,retain_c0=ret),
        phrase="Identical public state")
    m.refuse("A",A_CASES[17],lambda:obj.evaluate_independent_inputs(base,G,M,adapter,
        retain_c0=m.c0_retainer(fail="request")),expected=InjectedRetentionStop)
    m.refuse("A",A_CASES[18],lambda:obj.evaluate_independent_inputs(base,G,M,adapter,
        retain_c0=m.c0_retainer(fail="returned")),expected=InjectedRetentionStop)
    static=core.forward(owner,fixture["embedding"],fixture["packets"],fixture["kernel"],static=True)
    m.keep("shared_synthetic_static_tree",static)
    return {"owner":owner,"base":base,"static":static,"baseline":baseline,"bars":bars,
        "comparisons":comparisons,"gradients":gradients}
