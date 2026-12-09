"""Two first-order actor scores of the finite actual stopped-tree NDU value."""

from fractions import Fraction as F

import torch

from common import require,sha,write
from scalar_tree import addresses,child_anchor,value


LABELS=("raw_whole_stopped_tree_score","whole_affected_subtree_baseline")


def constant(value):
    return torch.tensor(float(value),dtype=torch.float64)


def build(root,leaves,factors,protocol):
    require(factors and len({row["address"] for row in factors})==len(factors),"Primary actual actor factors must be complete and unique")
    owned=set(addresses(root))
    require(all(row["family"]=="actor" and row["address"] in owned and row["address"] for row in factors),
            "An actor factor is bound to the wrong actual child subtree")
    native={leaf["address"]:constant(sum(map(F,leaf["node"]["inverse_interval"]))/2) for leaf in leaves}
    primal=value(root,native,constant)
    baselines={row["address"]:value(root,native,constant,
               (row["address"],constant(child_anchor(len(row["address"]),protocol)))) for row in factors}
    forms,coefficients={},{}
    for label in LABELS:
        terms=[];coefficients[label]=[]
        for row in factors:
            factor=row["log_factor"]
            require(factor.ndim==0 and factor.requires_grad and bool(torch.isfinite(factor)),"Missing actual chosen-action score")
            coefficient=primal if label==LABELS[0] else primal-baselines[row["address"]]
            coefficients[label].append(coefficient.detach())
            terms.append(coefficient.detach()*(factor-factor.detach()))
        forms[label]=primal+torch.stack(terms).sum()
    require(all(float(form.detach()).hex()==float(primal.detach()).hex() and bool(torch.isfinite(form))
                for form in forms.values()),"A score correction changed the finite stopped-tree primal")
    receipt={"finite_tree_inverse_hex":float(primal.detach()).hex(),"actual_unique_actor_factors":len(factors),
        "factor_rows":[{"address":list(row["address"]),"selected_index":row["selected_index"],
            "raw_coefficient":float(coefficients[LABELS[0]][i]),"centered_coefficient":float(coefficients[LABELS[1]][i]),
            "whole_root_outside_affected_subtree_baseline":float(baselines[row["address"]]),
            "complete_child_replacement_anchor":str(child_anchor(len(row["address"]),protocol)),
            "selected_actor_score_hex":float(row["log_factor"].detach()).hex()}
            for i,row in enumerate(factors)],
        "target":"finite J_(4,2,2) with stopped topology","population_W_gradient_claimed":False,
        "unique_stochastic_STOP_scores_included":True,"forced_controls_used_as_actor_samples":False,
        "future_or_private_target_inputs_to_actor":False,"Gaussian_media_CV_for_actor_claimed":False,
        "generator_parameters_differentiated_or_updated":False,"hard_actions_differentiated_pathwise":False,
        "ideal_law_first_order_and_integrability_assumptions":True}
    return forms,coefficients,receipt


def differentiate(forms,coefficients,factors,model,directory,operations,case_id):
    import numpy as np
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
    enabled=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    named=[(n,p) for n,p in enabled if n.startswith("actor.")]
    require(len(enabled)==59 and len(named)==4 and sum(p.numel() for _,p in named)==388103,
            "The original forward-enabled population or four requested actor blocks differs")
    logits=[row["logits"] for row in factors]
    gradients,stored,rows={}, {},[]
    for number,label in enumerate(LABELS):
        operations.record("autograd","attempt",(case_id,label))
        all_values=torch.autograd.grad(forms[label],[p for _,p in named]+logits,
            allow_unused=False,retain_graph=number==0)
        operations.record("autograd","returned",(case_id,label))
        values,partials=all_values[:4],all_values[4:]
        require(len(partials)==len(factors),"Missing actual actor-logit partials")
        discrepancy=[]
        for partial_index,(coefficient,row,actual) in enumerate(zip(coefficients[label],factors,partials,strict=True)):
            expected=-row["probabilities"].detach().clone()
            expected[0,row["selected_index"]]+=1
            expected*=coefficient
            require(bool(torch.isfinite(actual).all()) and actual.shape==expected.shape,"Invalid complete actor-logit derivative")
            delta=float((actual-expected).abs().max())
            require(delta<=1e-10,"Actor score omitted, repeated, detached or bound to the wrong child")
            discrepancy.append(delta)
            stored[f"estimator{number}_actor_logits_{partial_index:03d}"]=actual.detach().numpy()
        blocks=[]
        for i,((name,parameter),gradient) in enumerate(zip(named,values,strict=True)):
            require(gradient.shape==parameter.shape and gradient.dtype==torch.float64
                    and bool(torch.isfinite(gradient).all()),"A full original actor block has a nonfinite derivative")
            stored[f"estimator{number}_parameter{i:02d}"]=gradient.detach().numpy()
            blocks.append({"parameter":name,"shape":list(parameter.shape),"unused":False,
                "squared_norm":float(gradient.square().sum())})
        gradients[label]={name:gradient.detach() for (name,_),gradient in zip(named,values,strict=True)}
        rows.append({"estimator":label,"parameter_order":[n for n,_ in named],"blocks":blocks,
            "tensor_tree_sha256":tensor_digest(gradients[label]),"direct_actor_logit_partial_count":len(partials),
            "maximum_direct_partial_abs_discrepancy":max(discrepancy)})
    require(all(parameter.grad is None for parameter in model.parameters()),"Qualification accumulated an optimizer gradient")
    with (directory/"RAW_ACTOR_GRADIENTS.npz").open("xb") as handle:np.savez_compressed(handle,**stored)
    receipt={"actual_autograd_calls":2,"complete_actor_gradient_vectors":2,"optimized_parameter_blocks":0,
        "requested_actor_parameter_blocks":4,"requested_actor_parameter_scalars":388103,
        "forward_requires_grad_parameter_blocks":59,"all_estimators":rows,
        "all_raw_vectors_sha256":sha(directory/"RAW_ACTOR_GRADIENTS.npz"),"gradient_clipping_calls":0,"optimizer_updates":0}
    write(directory/"GRADIENTS.json",receipt)
    return gradients,receipt
