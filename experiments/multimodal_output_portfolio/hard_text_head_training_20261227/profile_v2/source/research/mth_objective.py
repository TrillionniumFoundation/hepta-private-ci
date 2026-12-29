"""New hard-endpoint objective, separate from the frozen fixture-only entry.

There is no derivative through argmax/codec here. Every changed continuation
is freshly linearized in the native population-law worker, then sent through
the original cubic. No old primal, closed-step derivative or handle is reused.
"""
from fractions import Fraction as F
import math
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_terminal as terminal
from natural400_common import owned
from natural400_objective_adaptive_actor_native import _ce, _context, _same_state_rows, _step_record
from native_c0_client import fword
from native_weighted_adapter import admit
from actor72_support import digest
from mth_contract import PATHS, PROFILE
from mth_proposals import fixed_nontext_identity


def admit_hard_scores(tree, owner, emitted, scored, generation_identity):
    tree.validate(); owner.validate()
    if fixed_nontext_identity(owner) != fixed_nontext_identity(tree.owner):
        raise ValueError("Only head weights may change in the cached-control objective")
    paths = ((),) if tree.static else PATHS
    if generation_identity is None:
        expected = {"core_tree_identity":tree.identity,"owner_identity":tree.owner.identity,
            "input_identity":tree.input_tape.identity,
            "nodes":tuple((p,tree.nodes[p].identity) for p in paths)}
        if owner.identity != tree.owner.identity or scored.get("tree_binding") != expected:
            raise ValueError("Original actually scored tree binding")
    else:
        expected = {"profile":PROFILE+":actual-head-scores","generation_identity":generation_identity,
            "owner_identity":owner.identity,"control_tree_identity":tree.identity,
            "input_identity":tree.input_tape.identity}
        if scored.get("endpoint_binding") != expected:
            raise ValueError("New actual hard endpoint and full score return binding")
    if (scored["c0_backup_performed"] is not False or scored["physical_path_probabilities_applied"] is not False
            or any(set(scored[k]) != set(paths) for k in
                ("exact_hard_scores","gross_quality_f64","singleton_target_external_moments"))
            or set(emitted) != set(paths)):
        raise ValueError("All and only unaggregated actual hard terminal returns")
    gross, moments = {}, {}
    target_ids = [None,None]
    for p in paths:
        gs, ms = [], []
        for i, packet in enumerate(tree.packets):
            r = scored["exact_hard_scores"][p][i]
            m = scored["singleton_target_external_moments"][p][i]
            e = emitted[p][i]
            qq = r["quality"]["per_modality"]
            if (type(qq) is not tuple or len(qq) != 4
                    or any(type(x) is not F or not 0 <= x <= 1 for x in qq)):
                raise ValueError("Original complete exact modality scores")
            joint = sum(qq,F())/8 + min(qq)/2
            tariff = terminal.fees(packet,mode="static" if tree.static else "dynamic",depth=len(p))
            if (e["target_accesses"] != 0 or e["complete_heads_consumed"] != 4
                    or e.get("proposal_identity") is not None
                    or r["emission_identity"] != terminal._emission_id(packet,e)
                    or r["observation_identity"] != packet.identity
                    or r["quality"]["joint"] != joint or r["gross_quality"] != joint
                    or r["fees"] != tariff or r["external_net_reward"] != joint-tariff["external_total_fee"]
                    or r["hard_codec_gradient_claimed"] is not False
                    or r["proposal_identity"] is not None
                    or float(joint).hex() != float(scored["gross_quality_f64"][p][i]).hex()):
                raise ValueError("Hard bytes, exact joint quality and once-only path fee")
            if target_ids[i] is None: target_ids[i] = r["target_identity"]
            elif target_ids[i] != r["target_identity"]: raise ValueError("Fixed target law changed")
            value = m["external_moment_f64"]
            if (m["probabilities_exact"] != (F(1),) or m["eta_exact"] != F(4)
                    or m["gross_quality_mean_exact"] != joint
                    or m["moment_is_outward_interval"] is not False
                    or type(value) is not float or not math.isfinite(value) or value <= 0
                    or m["exponential_terms_f64"] != (value,)
                    or m["weighted_terms_f64"] != (value,)):
                raise ValueError("Actual singleton hard moment, not old continuous fixture M")
            gs.append(float(joint)); ms.append(value)
        gross[p] = owned(np.asarray(gs,dtype="<f8")); moments[p] = owned(np.asarray(ms,dtype="<f8"))
    return gross,moments,tuple(target_ids)


def _whole_box_gate(scalar):
    q,p = F.from_float(scalar.complement), F.from_float(scalar.probability_plus)
    dx = F.from_float(scalar.increments[1])-F.from_float(scalar.increments[0])
    amplitude = F.from_float(scalar.coefficients[2])
    left = min(q,p)/(q+p)*dx*dx
    right = 2*amplitude*F(27,20)
    return {"raw_mass":q+p,"normalized_min_mass":min(q,p)/(q+p),
            "delta_x":dx,"left":left,"right":right,"strictly_positive_margin":left-right,
            "whole_box_child_monotonic_sufficient":q>0 and p>0 and dx!=0 and left>right,
            "common_box_exact":(F(-7,20),F(1)),
            "not_a_global_IEEE_or_generation_certificate":True}


def evaluate_hard(tree, owner, emitted, scored, generation_identity, adapter, meter):
    """Actual endpoint values for the fixed research fee/preference contract."""
    gross,moments,target_ids = admit_hard_scores(tree,owner,emitted,scored,generation_identity)
    admit(adapter,core.q,live=True)
    paths = ((),) if tree.static else PATHS
    objective_binding = digest({"profile":PROFILE+":actual-objective-input",
        "control_tree":tree.identity,"owner":owner.identity,"generation":generation_identity,
        "hard_scores":scored,"target_ids":target_ids,"extra_fee":tree.qualification_initial_fee})
    bounds = adapter.driver.ContinuationBox(-.35,1.0)
    values,actions,posteriors,steps,box_gates = {},{},{},{},{}
    for p in reversed(paths):
        node = tree.nodes[p]
        av = np.zeros((2,3),dtype="<f8")
        av[:,0] = gross[p]-9*core.PRICE
        if not tree.static and len(p)<2:
            for action in (1,2):
                minus,plus = p+((action,-1),),p+((action,1),)
                children = np.stack((values[minus],values[plus]),axis=1)
                same = _same_state_rows(tree.nodes[minus].state,tree.nodes[plus].state)
                if np.any(same & (children[:,0] != children[:,1])):
                    raise ValueError("Equal complete public states cannot have incompatible continuation")
                probs = node.signals[action].probability_plus
                conditioning = {"tree_identity":objective_binding,"owner_identity":owner.identity,
                    "input_identity":tree.input_tape.identity,"node_identity":node.identity,
                    "kernel_source_id":tree.kernel.source_id,"path":p,"action":action,
                    "probability_words":tuple(fword(float(x)) for x in probs)}
                request = {"original_control_tree":tree.identity,"objective_binding":objective_binding,
                    "state":node.state,"children":children,"probabilities":probs,
                    "conditioning":conditioning,"current_fees":(18*core.PRICE,)*2,
                    "native_binding":dict(adapter.native_binding),"old_handle_reused":False}
                def fresh(req):
                    s = adapter.forward(req["state"],req["children"].tolist(),req["probabilities"].tolist(),
                        bounds=bounds,current_fees=list(req["current_fees"]),conditioning=req["conditioning"])
                    # Return a complete serializable Step; no live adapter/Popen.
                    return _step_record(s)
                returned = meter.call("fresh_c0_forward",fresh,request)
                av[:,action] = returned["values"]
                steps[p,action] = returned
                # Reuse only the just-returned scalar fields for a pure exact
                # algebraic domain diagnostic, never an old native factor.
                from types import SimpleNamespace
                box_gates[p,action] = tuple(_whole_box_gate(SimpleNamespace(**s)) for s in returned["scalar_steps"])
        values[p],posteriors[p] = meter.call("action_ce",_ce,node.log_policy,av)
        actions[p] = owned(av)
    base_units = 6 if tree.static else 7
    initial = owned(np.asarray([float(base_units*terminal.UNIT_PRICE
        + terminal.fees(packet,mode="static" if tree.static else "dynamic")["setup_fee"]
        + terminal.fees(packet,mode="static" if tree.static else "dynamic")["copy_fee"])
        for packet in tree.packets],dtype="<f8"))
    # Preserve the original combined root-fee arithmetic graph exactly.
    fixed = owned(initial+tree.qualification_initial_fee)
    contexts = owned(values[()]-fixed)
    ndu,ndu_context_posterior = meter.call("context_ce",_context,contexts)
    logmass = np.stack([tree.nodes[p].log_reach+tree.nodes[p].log_policy[:,0] for p in paths],axis=1)
    matrix = np.stack([moments[p] for p in paths],axis=1)
    # These are freshly scored moments for new owners and authenticated saved
    # actual moments for the original owner. They are never the FD fixture M.
    logmatrix = meter.call("moment_log",np.log,matrix)
    external_context,physical_posterior = meter.call("path_ce",_ce,logmass,-logmatrix/4)
    external_context = owned(external_context-tree.qualification_initial_fee)
    external_ce,external_context_posterior = meter.call("context_ce",_context,external_context)
    mass = owned(meter.call("path_mass",np.exp,logmass))
    result = {"profile":PROFILE+":hard-objective-return","objective_binding":objective_binding,
        "original_control_tree":tree.identity,"owner_identity":owner.identity,
        "generation_identity":generation_identity,"static":tree.static,"target_identities":target_ids,
        "gross_exact":{p:tuple(r["gross_quality"] for r in scored["exact_hard_scores"][p]) for p in paths},
        "gross_f64":gross,"actual_hard_moments":moments,"values":values,"action_values":actions,
        "action_posteriors":posteriors,"fresh_native_steps":steps,"whole_box_diagnostics":box_gates,
        "base_setup_copy_fee":initial,"extra_root_fee":tree.qualification_initial_fee,
        "row_fixed_fee":fixed,"context_values":contexts,"recursive_ndu":ndu,
        "ndu_context_posterior":ndu_context_posterior,"external_ce":external_ce,
        "external_context":external_context,"external_context_posterior":external_context_posterior,
        "physical_path_posterior":physical_posterior,
        "global_external_posterior":owned(external_context_posterior[:,None]*physical_posterior),
        "saved_log_path_mass":owned(logmass),"path_mass_f64":mass,
        "path_mass_residual":owned(mass.sum(axis=1)-1),
        "emit_fee_f64":9*core.PRICE,"refine_fee_f64":18*core.PRICE,
        "new_native_forward_scalars":2*len(steps),"old_factors_reused":0,
        "hard_decoder_derivative":False,"Gaussian_or_continuous_leaf_fixture":False,
        "outward_interval_or_real_gain_certificate":False,"hardware_tariff_calibrated":False}
    meter.keep("complete_hard_objective",result)
    return result
