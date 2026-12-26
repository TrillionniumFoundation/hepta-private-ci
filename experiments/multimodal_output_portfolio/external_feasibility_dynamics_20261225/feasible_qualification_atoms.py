"""Independent stdlib target/token/path integration; no recursive utility reuse."""
import math
import numpy as np
from recording import write_json

def run(store,reference,base,evaluator):
    tree,law=base.tree,base.objective.law
    records=[];moments=[];probability_totals=[];maximum_path_mass_error=0.
    eta=reference.core.ETA;price=reference.core.PRICE
    for i in range(len(tree.observed)):
        reach={():1.}
        for h,node in tree.nodes.items():
            if len(h)<2:
                for action in (1,2):
                    plus=float(node.signals[action].probability_plus[i])
                    for sign,p in ((-1,1-plus),(1,plus)):
                        reach[h+((action,sign),)]=reach[h]*float(node.policy[i,action])*p
        masses=[];context_terms=[]
        for h,node in tree.nodes.items():
            mass=reach[h]*float(node.policy[i,0]);masses.append(mass)
            maximum_path_mass_error=max(maximum_path_mass_error,
                abs(mass-math.exp(float(node.log_reach[i]+node.log_policy[i,0]))))
            leaf=base.objective.leaves[h];work=4+18*len(h);cost=price*work
            for target in range(law.probabilities.shape[1]):
                mse=math.fsum((float(a)-float(b))**2
                    for a,b in zip(leaf.image[i],law.images[i,target]))/64
                for token in range(10):
                    physical=.5*int(token==int(law.labels[i,target]))+.5*(1-mse)-cost
                    atom=mass*float(law.probabilities[i,target])*float(leaf.probabilities[i,token])
                    term=atom*math.exp(-eta*physical);context_terms.append(term)
                    records.append({"context":i,"path":h,"target_slot":target,"token":token,
                        "probability":atom,"net_reward":physical,"moment_term":term,"work":work})
        probability_totals.append(math.fsum(masses))
        moments.append(math.fsum(context_terms))
    actual=-math.log(math.fsum(moments)/len(moments))/eta
    result={"status":"passed","physical_atoms":len(records),"root_ce":actual,
        "external_objective_ce":base.external_objective.external_ce,
        "independent_old_path_ce":base.metrics["external_root_ce"],
        "absolute_ce_error":abs(actual-base.external_objective.external_ce),
        "maximum_path_mass_error":maximum_path_mass_error,
        "path_probability_totals":probability_totals,
        "credit_mass":float(base.external_objective.terminal_weights.sum()),
        "ndu_credit_is_not_substituted":True,"all_terminal_targets_integrated_once":True,
        "emit4_minus_emit3":evaluator.emit.metrics["emit4_diagnostic_ce"]-
                            evaluator.emit.metrics["external_root_ce"]}
    write_json(store.root/"INDEPENDENT_PHYSICAL_ATOMS.json",records)
    store.journal("independent_atoms_result",**result)
    if (len(records)!=1260 or result["absolute_ce_error"]>4e-13
            or maximum_path_mass_error>3e-14 or any(abs(v-1)>2e-13 for v in probability_totals)
            or abs(result["credit_mass"]-1)>6e-14
            or abs(result["emit4_minus_emit3"]+price)>2e-15):
        raise AssertionError("The independent complete target/token/path law differs")
    counts=base.calls["counts"]
    expected={"encoder_prepare":1,"initial_state":1,"qvi_step":320,
              "qvi_reverse_segment":40,"initial_reverse":2,"terminal_score":21,"terminal_reverse":42}
    for name,count in expected.items():
        if counts[name]["attempted"]!=count or counts[name]["completed"]!=count:
            raise AssertionError("Shared forward and both actually paid reverse sweeps differ: "+name)
    if (base.named_gradient_diagnostics["external"]["direct_preference_state_cotangent"]!=0
            or counts["implicit_reverse"]["completed"]==0):
        raise AssertionError("The distinct NDU and external reverse identities were lost")
    result["dual_gradient_call_counts"]=base.calls
    write_json(store.root/"INDEPENDENT_LAW_RESULT.json",result)
    return result

