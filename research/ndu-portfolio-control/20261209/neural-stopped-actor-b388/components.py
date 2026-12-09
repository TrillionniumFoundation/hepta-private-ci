"""Exact rational adapter components; no Torch, model calls or random draws."""

from fractions import Fraction as F
from itertools import product

from common import require,write
from plan import cases,innovation_admission,old_particle,protocol,seed_for
from scalar_tree import addresses,bias_bounds,child_anchor,clusters,first_leaf,proper_risk_terms,terminal_weights,value
from stopped.stopped_tree import ComponentModel,ZERO,dual,enumerate_worlds,node_value,terminals,vector_add,vector_scale


POINTS=((F(1,3),F(1,4),F(3,4)),(F(2,3),F(2,5),F(1,5)),(F(1,2),)*3)


def convert(old):
    node={"address":list(old.address),"depth":len(old.address),"children":[convert(child) for child in old.children],
          "status":"complete_active_prefix" if old.children else "delivered",
          "preference":{"income":str(old.income),"beta":str(old.beta)}}
    if old.children:node["preference_known_before_child_actions"]=True
    return node


def mapped_component(point,p):
    model=ComponentModel(point);worlds=enumerate_worlds(model)
    expected=dual(0);raw=centered=ZERO
    law=[F(),F()];wrong=[F(),F()]
    baseline_exclusions=0
    for world in worlds:
        node=convert(world.tree);leaves={leaf.address:leaf.inverse for leaf in terminals(world.tree)}
        labels={leaf.address:leaf.terminal_label for leaf in terminals(world.tree)}
        observed=value(node,leaves)
        require(observed==node_value(world.tree),"New retained-node harmonic interpreter differs from original exact world")
        weights=terminal_weights(node)
        require(set(weights)==set(leaves) and sum(weights.values())==1,"New stopped path law lost a leaf/mass")
        expected+=world.probability*observed
        gradients=[ZERO,ZERO]
        for event in world.actor_events:
            anchor=child_anchor(len(event.address),p)
            baseline=value(node,leaves,replacement=(event.address,anchor))
            require(baseline==node_value(world.tree,(event.address,anchor)),"Whole affected child replacement moved a successor preference outside its scope")
            remaining={address:v for address,v in leaves.items() if address[:len(event.address)]!=event.address}
            require(value(node,remaining,replacement=(event.address,anchor))==baseline,"Baseline reads its own affected descendant outputs")
            baseline_exclusions+=1
            gradients[0]=vector_add(gradients[0],vector_scale(event.score,observed))
            gradients[1]=vector_add(gradients[1],vector_scale(event.score,observed-baseline))
        raw=vector_add(raw,vector_scale(gradients[0],world.probability.value))
        centered=vector_add(centered,vector_scale(gradients[1],world.probability.value))
        for address,mass in weights.items():law[labels[address]]+=world.probability.value*mass
        for label in labels.values():wrong[label]+=world.probability.value/len(labels)
        require(len(addresses(node))==len(set(addresses(node))),"Actual topology duplicated an address")
        require(first_leaf(node) in leaves,"Fixed first-child output path incomplete")
    population,population_law,_=model.population()
    require(len(worlds)==1156 and raw==centered==expected.derivative,"New dict-tree interpretation changed exact actor derivative")
    require(tuple(law)==tuple(x.value for x in population_law) and tuple(wrong)!=tuple(law),"The stopped flat-leaf length-bias counterexample disappeared")
    require(expected.derivative!=population.derivative,"Finite-tree derivative was incorrectly collapsed into population derivative")
    return {"policy":list(map(str,point)),"complete_exact_worlds":len(worlds),
            "finite_J_gradient":list(map(str,expected.derivative)),"whole_actor_score_gradient":list(map(str,raw)),
            "whole_child_centered_gradient":list(map(str,centered)),"population_W_gradient":list(map(str,population.derivative)),
            "terminal_law":list(map(str,law)),"wrong_flat_leaf_law":list(map(str,wrong)),
            "affected_subtree_leaf_reads_removed_and_rechecked":baseline_exclusions}


def complete_cluster_component():
    # Random complete cluster measures, not four fake IID terminal leaves.
    measures=({"a":F(1)},{"a":F(1,2),"b":F(1,2)},{"b":F(1)})
    probabilities=(F(1,5),F(3,10),F(1,2));target=[("a",F(2,5)),("b",F(3,5))]
    expectation=F();minimum=F(10);qq_missing=F()
    for choices in product(range(3),repeat=4):
        mass=F(1)
        for choice in choices:mass*=probabilities[choice]
        terms=proper_risk_terms([measures[i] for i in choices],target)
        observed=sum(coefficient*int(left==right) for _,left,right,coefficient in terms)
        noqq=sum(coefficient*int(left==right) for kind,left,right,coefficient in terms if kind!="QQ")
        expectation+=mass*observed;qq_missing+=mass*noqq;minimum=min(minimum,observed)
        require(F(-1,4)<=observed<=2,"U4 complete normalized-cluster bound failed")
    mean={label:sum(probabilities[i]*measures[i].get(label,F()) for i in range(3)) for label in ("a","b")}
    truth=sum((mean[label]-weight)**2 for label,weight in target)
    require(expectation==truth and qq_missing!=truth,"The implemented complete U4 coefficient family changed its population risk")
    return {"complete_cluster_worlds":81,"full_QQ_risk":str(expectation),"incorrect_omitted_QQ":str(qq_missing),
            "minimum_observed_U4":str(minimum),"all_four_clusters_normalized":True}


def stopped_semantics():
    leaf={"address":[0],"depth":1,"status":"delivered","children":[],"preference":{"income":"0","beta":"1"}}
    node={"address":[],"depth":0,"status":"complete_active_prefix","children":[leaf],
          "preference":{"income":"1/16","beta":"1"},"preference_known_before_child_actions":True}
    require(value(node,{(0,):F(3,4)})==F(48,67),"Immediate STOP received a future preference clock")
    wrong={**leaf,"preference":{"income":"1/16","beta":"1"}}
    try:value(wrong,{(0,):F(3,4)})
    except ValueError:pass
    else:raise AssertionError("Nonidentity absorbed STOP escaped the semantic gate")
    first={**node,"children":[{**leaf,"address":[i]} for i in range(4)]}
    require(len(clusters(first))==4 and list(terminal_weights(first).values())==[F(1,4)]*4,"Immediate STOP four-cluster law differs")
    return {"identity_STOP_negative_control_detected":True,"immediate_STOP_preferences_applied":1,
            "four_different_first_cluster_guards":[list(first_leaf(child)) for child in first["children"]]}


def run(destination):
    p=protocol();registered=cases();coords=innovation_admission()
    require(len(registered)==29 and sum(r["role"]=="PRIMARY" for r in registered)==24
            and sum(r["fixed_actions"] is not None for r in registered)==2,"Frozen controls/primary population changed")
    for row in registered[:3]:
        old=old_particle(row["mask"])
        require(all(seed_for(row,"actor",(0,)*depth)==old["actor_seeds"][depth-1]
                    and seed_for(row,"core",(0,)*depth)==old["core_seeds"][depth-1]
                    and seed_for(row,"emission",(0,)*depth)==old["emission_seed"] for depth in (1,2,3)),
                "Original whole-path parity coordinate/depth changed")
    require(p["primary_complete_actor_gradient_vectors"]==24*2==48
            and p["all_encoder_executions"]==29+3==32
            and p["minimum_complete_outputs_including_references"]==24*4+16+4+6==122
            and p["maximum_complete_outputs_including_references"]==24*16+16+4+6==410
            and p["minimum_stochastic_actor_draws"]==24*4+6==102
            and p["maximum_stochastic_actor_draws"]==24*(4+8+16)+6*3==690,
            "Gradient/control/output/actor denominator changed")
    require(p["maximum_core_transitions_including_references"]==24*28+28+6*3==718
            and p["maximum_actual_fork_execution_tariff_credits"]==32*10+718*40+410*55==51590
            and p["minimum_actual_fork_execution_tariff_credits"]==24*230+2010+230+6*65==8150,
            "The actual fork cost was confused with per-path service")
    rows=[mapped_component(point,p) for point in POINTS]
    bounds=bias_bounds(p["income"],p["beta"],p["primary_branching"])
    require(list(map(F,bounds["active_lower"]))==[F(16,35),F(8,17),F(16,33)]
            and list(map(F,bounds["active_upper"]))==[F(16,17)]*3
            and F(bounds["root_bias_bound"])>0,"Stopped active and terminal envelopes were conflated")
    result={"status":"passed","mapped_original_exact_worlds":sum(r["complete_exact_worlds"] for r in rows),
            "mapped_profiles":rows,"four_cluster_proper_risk":complete_cluster_component(),
            "stopped_identity_controls":stopped_semantics(),"uniform_stopped_Jensen_bounds":bounds,
            "innovation_admission":coords,"registered_candidate_trees":29,"primary_gradient_vectors":48,
            "forced_controls_used_as_actor_gradient_samples":False,"actual_neural_calls":0,
            "actual_random_draws":0,"actual_autograd_calls":0,"optimizer_updates":0,
            "new_neural_path_interface_qualified":False}
    write(destination,result)
    return result


if __name__=="__main__":
    import sys
    from pathlib import Path
    run(Path(sys.argv[1]))
