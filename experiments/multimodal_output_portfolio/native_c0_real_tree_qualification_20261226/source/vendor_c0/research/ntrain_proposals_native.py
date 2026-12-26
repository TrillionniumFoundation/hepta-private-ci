"""One finite antithetic score-bar proposal, explicitly biased after nonlinear backup."""
from fractions import Fraction
import numpy as np
import natural400_terminal as terminal
import natural400_objective_native as objective
import natural400_adjoint as adjoint
from natural400_common import owned
from ntrain_pool_native import pool, select_tilt
from ntrain_parameters import flatten_gradient, pool_gradients, direction
from ntrain_generation import ids, latest

SEED=2026122601
SIGMAS=(.125,.5,.5,.5)

def draw_noise(m,packets):
    if type(packets) is not tuple or len(packets)!=8:
        raise ValueError("Exactly eight original train packets")
    generator=np.random.Generator(np.random.PCG64(SEED))
    before=generator.bit_generator.state
    m.keep("rng_initial_state",before)
    rows=[]
    for packet in packets:
        arrays=[]
        for mode in range(4):
            returned=m.call("gaussian_block",generator.standard_normal,terminal._active_shape(packet,mode))
            arrays.append(owned(returned))
        rows.append(tuple(arrays))
    rows=tuple(rows)
    if any(not np.isfinite(x).all() for row in rows for x in row):
        raise FloatingPointError("Nonfinite fixed Gaussian draw; no resampling")
    result={"rows":rows,"before":before,"after":generator.bit_generator.state,
        "engine":"PCG64","seed":SEED,"scales":SIGMAS,
        "normal_array_calls":32,"scalar_normal_draws":sum(x.size for row in rows for x in row),
        "shared_across_21_nodes_of_same_observation":True,"independent_rows":True}
    m.keep("all_gaussian_blocks_returned",result)
    return result

def run(m,generated,observations,targets,adapter,which):
    if (type(generated) is not tuple or len(generated)!=4
        or which != "recursive_ndu"):
        raise ValueError("Complete incumbent dynamic forest and declared proposal role")
    objective._admit_adapter(adapter,allow_native=True)
    m.phase="proposal";m.case="fixed_noise"
    noise=draw_noise(m,observations.packets)
    all_pairs=[];emissions=[];retained=[]
    for batch_index,batch in enumerate(generated):
        if batch.tree.static:raise ValueError("This proposal uses the unchanged dynamic incumbent")
        pairs={};returned={}
        for path in sorted(batch.tree.nodes,key=lambda p:(len(p),p)):
            pair_rows=[];emit_rows=[]
            outputs=batch.tree.nodes[path].head_tape.outputs
            for row,position in enumerate(batch.positions):
                m.case="pair_b"+str(batch_index)+"_d"+str(len(path))+"_r"+str(row)
                packet=batch.tree.packets[row]
                pair=terminal.make_proposal_pair(packet,tuple(a[row] for a in outputs),
                                                 noise["rows"][position],SIGMAS)
                pr=latest(m,"proposal_pair")
                plus=terminal.compose_proposal(packet,pair,1);ar=latest(m,"proposal_compose")
                minus=terminal.compose_proposal(packet,pair,-1);br=latest(m,"proposal_compose")
                retained.append({"batch":batch_index,"path":path,"row":row,"position":position,
                                 "pair":pr,"plus":ar,"minus":br,"pair_identity":pair["identity"]})
                pair_rows.append(pair);emit_rows.append((plus,minus))
            pairs[path]=tuple(pair_rows);returned[path]=tuple(emit_rows)
        all_pairs.append(pairs);emissions.append(returned)
    pair_count=sum(len(rows) for paths in all_pairs for rows in paths.values())
    emission_count=sum(2*len(rows) for paths in emissions for rows in paths.values())
    # All target-free proposed emissions are durable before the first score.
    m.keep("all_eight_proposal_generations",{"retained_actual_returns":tuple(retained),
        "pair_count":pair_count,"emission_count":emission_count,
        "mean_tree_identities":tuple(b.tree.identity for b in generated),
        "noise":noise,"score_calls_so_far_in_this_proposal":0})
    if pair_count!=168 or emission_count!=336:
        raise AssertionError("Complete fixed proposal matrix differs")
    objectives=[]
    for batch_index,batch in enumerate(generated):
        samples={}
        for path in sorted(batch.tree.nodes,key=lambda p:(len(p),p)):
            rows=[]
            for row,position in enumerate(batch.positions):
                packet=batch.tree.packets[row];pair=all_pairs[batch_index][path][row]
                plus,minus=emissions[batch_index][path][row]
                m.case="score_b"+str(batch_index)+"_d"+str(len(path))+"_r"+str(row)
                a=terminal.score_leaf(packet,plus,targets[position],mode="dynamic",depth=len(path))
                b=terminal.score_leaf(packet,minus,targets[position],mode="dynamic",depth=len(path))
                bar=terminal.proposal_output_bars(packet,pair,(a,),(b,),(Fraction(1),))
                rows.append(({"pair":pair,"bars":bar},))
            samples[path]=tuple(rows)
        obj=objective.evaluate_proposal(batch.tree,samples,adapter,retain_c0=m.c0_retainer(),native_profile=True)
        objectives.append(obj)
    objectives=tuple(objectives)
    pooled=m.call("pool_proposal",pool,objectives,scope=objective.PROPOSAL,
                  expected_packets=ids(observations))
    weights=select_tilt(pooled,objectives,which)
    gradients=[];reviews=[];input_bars=[]
    for number,(batch,obj) in enumerate(zip(generated,objectives)):
        m.case="reverse_batch"+str(number)
        bars=objective.cotangents(batch.tree,obj,which=which,retain_c0=m.c0_retainer())
        gradient,inputs,review=adjoint.proposal_pullback(batch.tree,bars["head_bars"],
            bars["actor_logit_bars"],bars["signal_probability_bars"],bars["state_bars"])
        if review["complete_edge_reverse_sweeps"]!=20 or review["initial_reverse_sweeps"]!=1:
            raise ValueError("Complete body/carry and exactly one initial reverse")
        flat=m.call("flatten_complete_gradient",flatten_gradient,gradient)
        gradients.append(flat);reviews.append(review);input_bars.append(inputs)
    total=m.call("pool_complete_gradient",pool_gradients,tuple(gradients),weights)
    proposal=m.call("block_normalized_proposal",direction,total)
    upstream={name:owned(np.concatenate([float(w)*bars[name] for w,bars in
               zip(weights,input_bars)],axis=0)) for name in ("embedding","missing")}
    if any(not np.isfinite(value).all() for value in upstream.values()):
        raise FloatingPointError("Nonfinite pooled upstream input cotangents")
    result={"native_regression_profile":True,
        "upstream_embedding_missing_bars":upstream,"foundation_encoder_updated":False,
        "local_upstream_bars":tuple(input_bars),"pooled_proposal":pooled,"which":which,"outer_tilt":weights,
        "local_objective_identities":tuple(o.identity for o in objectives),
        "complete_gradient_estimate":total,"proposal":proposal,"reverse_reviews":tuple(reviews),
        "K":1,"actual_pairs":pair_count,"actual_antithetic_emissions":emission_count,
        "normal_noise":noise,"score_bar_is_hard_pathwise_derivative":False,
        "unbiased_full_objective_gradient_claimed":False,
        "exact_gradient_of_saved_fixed_epsilon_scalar_claimed":False,
        "scope":"Biased plug-in score-bar estimate; only later actual hard gates accept weights"}
    m.keep("complete_proposal_direction_returned",result)
    return result
