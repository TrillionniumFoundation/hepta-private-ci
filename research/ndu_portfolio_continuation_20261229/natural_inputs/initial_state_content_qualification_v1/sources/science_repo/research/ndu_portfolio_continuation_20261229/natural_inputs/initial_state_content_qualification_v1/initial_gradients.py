"""First-order initializer and terminal-chain diagnostics; no adaptive directions."""
import math
import sys
import torch
from initial_common import (CHAIN_ATOL, CHAIN_RTOL, MODES, STEPS, DIRECTION_SEEDS,
    difference_check, equal_readout, exact_state, flags, forward_value,
    readout_copy, restore, snapshot)


def norm_summary(value):
    if value is None:
        return dict(present=False,finite=False,max_abs=None,l2=None,nonzero=None)
    tensor = value.detach()
    finite = bool(torch.isfinite(tensor).all())
    maximum = float(tensor.abs().max()) if finite and tensor.numel() else (0. if finite else None)
    norm = (maximum*math.sqrt(float((tensor/maximum).square().sum()))
            if maximum is not None and maximum>0 else maximum)
    if norm is not None and not math.isfinite(norm):
        norm = None
    return dict(present=True,finite=finite,shape=list(tensor.shape),dtype=str(tensor.dtype),
                max_abs=maximum,l2=norm,nonzero=bool((tensor!=0).any()) if finite else None)


def parameter_group(name):
    if name=="head.weight":
        return "initial_matrix"
    if name=="head.bias":
        return "initial_bias"
    if name.startswith("model.stem.input_projection."):
        return "input_encoder"
    return "output_decoder" if name.startswith("model.decoder.") else "hcsn_body"


def active_parameters(adapter):
    pairs = [("model."+name,p) for name,p in adapter.model.named_parameters() if p.requires_grad]
    pairs += [("head."+name,p) for name,p in adapter.conditioner.head.named_parameters()]
    return sorted(pairs)


def parameter_report(parameters, gradients):
    tensors = {name:norm_summary(value) for (name,_),value in zip(parameters,gradients)}
    grouped = {}
    for key in ("initial_matrix","initial_bias","input_encoder","hcsn_body","output_decoder"):
        rows = [row for name,row in tensors.items() if parameter_group(name)==key]
        finite = all(row["present"] and row["finite"] and row["l2"] is not None for row in rows)
        grouped[key] = dict(tensor_count=len(rows),present_finite=finite,
            max_abs=max(row["max_abs"] for row in rows) if finite else None,
            l2=math.hypot(*(row["l2"] for row in rows)) if finite else None,
            nonzero=any(row["nonzero"] for row in rows) if finite else None)
    return dict(tensors=tensors,groups=grouped,all_present_finite=all(v["present_finite"] for v in grouped.values()))


def save_parameter_parts(evidence, prefix, parameters, values):
    mapping = dict(zip((name for name,_ in parameters),values))
    evidence.save_tensors(prefix+".head.pt",{k:v for k,v in mapping.items() if k.startswith("head.")})
    evidence.save_tensors(prefix+".model.pt",{k:v for k,v in mapping.items() if k.startswith("model.")})


def compare_chain(parameters, first, second):
    rows,groups = [],{}
    for (name,_),a,b in zip(parameters,first,second):
        finite = a is not None and b is not None and bool(torch.isfinite(a).all() and torch.isfinite(b).all())
        delta = norm_summary(a-b) if finite else norm_summary(None)
        rows.append(dict(name=name,passed=finite and torch.allclose(a,b,atol=CHAIN_ATOL,rtol=CHAIN_RTOL),difference=delta))
    for key in ("initial_matrix","initial_bias","input_encoder","hcsn_body","output_decoder"):
        subset = [r for r in rows if parameter_group(r["name"])==key]
        finite = all(r["difference"]["finite"] and r["difference"]["l2"] is not None for r in subset)
        groups[key] = dict(tensor_count=len(subset),finite=finite,
            max_abs_diff=max(r["difference"]["max_abs"] for r in subset) if finite else None,
            l2_diff=math.hypot(*(r["difference"]["l2"] for r in subset)) if finite else None)
    return dict(passed=all(r["passed"] for r in rows),atol=CHAIN_ATOL,rtol=CHAIN_RTOL,tensors=rows,groups=groups)


def graph_paths(source, output, capture, y):
    initial = output["initial"]
    paths = [("input",source),("reconstruction",output["reconstruction"]),("latent",output["latent"]),
             ("generation_encoded",capture["projection_outputs"][-1])]
    paths += [("initial_"+name,initial[name]) for name in ("embedding","ordered_context","logits","flat_state")]
    paths += [(f"initial_state_{i}_{j}",initial["state"][i][j]) for i in range(2) for j in range(2)]
    paths += [("final_state_"+str(i),value) for i,value in enumerate(output["states"])]
    paths += [("continuation",y)]
    return paths

def base_gradients(adapter, kind, source, lengths, u, output, y, local, capture, evidence, prefix, record):
    parameters = active_parameters(adapter)
    paths = graph_paths(source,output,capture,y)
    evidence.emit(prefix+".implicit_backward.enter")
    record["backwards"]["implicit_attempts"] += 1
    ad = torch.autograd.grad(u,[v for _,v in parameters+paths],retain_graph=True,allow_unused=True)
    record["backwards"]["implicit_completed"] += 1
    ad_parameters,ad_paths = ad[:len(parameters)],ad[len(parameters):]
    save_parameter_parts(evidence,prefix+".AD",parameters,ad_parameters)
    evidence.save_tensors(prefix+".AD.paths.pt",dict(zip((k for k,_ in paths),ad_paths)))
    record["terminal_parameter_gradients"] = parameter_report(parameters,ad_parameters)
    record["terminal_path_gradients"] = {k:norm_summary(v) for (k,_),v in zip(paths,ad_paths)}
    p = torch.full_like(y,.25)
    mean = torch.sum(p*y.detach())
    variance = torch.sum(p*(y.detach()-mean).square())
    alpha = p*(1-.1*(y.detach()-mean)/torch.sqrt(1+variance))/(1.02+.005*torch.tanh(u.detach()))
    evidence.emit(prefix+".explicit_chain_backward.enter")
    record["backwards"]["chain_attempts"] += 1
    chain = torch.autograd.grad(torch.sum(alpha.detach()*y),[v for _,v in parameters],retain_graph=True,allow_unused=True)
    record["backwards"]["chain_completed"] += 1
    save_parameter_parts(evidence,prefix+".CHAIN",parameters,chain)
    record["chain"] = compare_chain(parameters,ad_parameters,chain)
    record["continuation_formula"] = dict(expected=alpha.tolist(),actual=ad_paths[-1].tolist() if ad_paths[-1] is not None else None,
        passed=ad_paths[-1] is not None and torch.allclose(ad_paths[-1],alpha,atol=CHAIN_ATOL,rtol=CHAIN_RTOL))
    initial = output["initial"]
    local_paths = [("input",source)]+[(k,initial[k]) for k in ("embedding","ordered_context","logits","flat_state")]
    local_targets = [("head.weight",adapter.conditioner.head.weight),("head.bias",adapter.conditioner.head.bias)]+local_paths
    evidence.emit(prefix+".local_backward.enter")
    record["backwards"]["local_attempts"] += 1
    local_values = torch.autograd.grad(local,[v for _,v in local_targets],allow_unused=True)
    record["backwards"]["local_completed"] += 1
    evidence.save_tensors(prefix+".LOCAL.head.pt",dict(zip((k for k,_ in local_targets[:2]),local_values[:2])))
    evidence.save_tensors(prefix+".LOCAL.paths.pt",dict(zip((k for k,_ in local_paths),local_values[2:])))
    record["local_gradients"] = {k:norm_summary(v) for (k,_),v in zip(local_targets,local_values)}
    record["inactive_grad_buffers_empty"] = all(p.grad is None for p in adapter.model.parameters() if not p.requires_grad)
    if kind=="speech" and ad_paths[0] is not None and ad_paths[1] is not None:
        mask = torch.arange(4096)[None,:] < lengths[:,None]
        record["padding_input_output_derivatives_zero"] = bool((ad_paths[0][~mask]==0).all() and (ad_paths[1][~mask]==0).all())
        record["local_padding_input_derivatives_zero"] = local_values[2] is not None and bool((local_values[2][~mask]==0).all())
    valid = record["terminal_parameter_gradients"]["all_present_finite"] and all(
        row["present"] and row["finite"] for row in record["terminal_path_gradients"].values())
    valid = valid and all(row["present"] and row["finite"] for row in record["local_gradients"].values())
    record["gradient_presence_finite"] = valid
    evidence.write_json(prefix+".BASE_GRADIENTS.json",record)
    evidence.emit(prefix+".base_gradients_retained")
    if not valid:
        raise AssertionError("missing/nonfinite actual initial-state graph gradients")
    return dict(zip((name for name,_ in parameters),ad_parameters)),dict(zip((name for name,_ in local_targets),local_values))

def run_mode(adapter, kind, source, target, lengths, directions, evidence, mode):
    prefix = kind+"."+mode
    model_state,head_state = snapshot(adapter.model),snapshot(adapter.conditioner)
    model_flags,head_flags = flags(adapter.model),flags(adapter.conditioner)
    record = dict(kind=kind,mode=mode,status="STARTED",directions=[],interventions=[],
        backwards={key:0 for key in ("implicit_attempts","implicit_completed","chain_attempts",
            "chain_completed","local_attempts","local_completed")},optimizer_updates=0,
        weak_terminal_directions_are_not_promoted_to_pass=True)
    evidence.live[prefix] = record
    try:
        u,output,y,local,capture = forward_value(adapter,kind,source,target,lengths,evidence,mode+".base")
        baseline = readout_copy(u,output,y,local)
        terminal_grad,local_grad = base_gradients(
            adapter,kind,source,lengths,u,output,y,local,capture,evidence,prefix,record)
        record["base"] = dict(utility=float(u.detach()),continuation=y.detach().tolist(),
                             local_initial_readout=float(local.detach()))
        for group_index,name in enumerate(("weight","bias")):
            direction = directions[name]
            ad_terminal = float((terminal_grad["head."+name]*direction).sum())
            ad_local = float((local_grad["head."+name]*direction).sum())
            item = dict(parameter="head."+name,direction_norm=float(torch.linalg.vector_norm(direction)),
                seed=DIRECTION_SEEDS[kind] if name=="weight" else None,
                deterministic_bias_direction="ones/sqrt128" if name=="bias" else None,
                autodiff_terminal=ad_terminal,autodiff_local=ad_local,steps=[])
            record["directions"].append(item)
            if not math.isfinite(item["direction_norm"]) or abs(item["direction_norm"]-1)>1e-12:
                raise AssertionError("frozen direction norm")
            parameter = getattr(adapter.conditioner.head,name)
            for step_index,step in enumerate(STEPS):
                sides,readouts = {},{}
                for sign,suffix in ((1,"plus"),(-1,"minus")):
                    label = mode+f".fd_{group_index}_{step_index}_{suffix}"
                    try:
                        with torch.no_grad():
                            parameter.copy_(head_state["head."+name]+sign*step*direction)
                            du,dout,dy,di,_ = forward_value(adapter,kind,source,target,lengths,evidence,label)
                        sides[suffix] = dict(utility=float(du),initial=float(di))
                        readouts[suffix] = readout_copy(du,dout,dy,di)
                    finally:
                        previous = sys.exc_info()[1]
                        try:
                            restore(adapter.conditioner,head_state)
                        except BaseException as error:
                            evidence.retention_errors.append(dict(stage=prefix+".fd_restore",
                                type=type(error).__name__,error=str(error)[:512]))
                            if previous is None:
                                raise
                terminal = difference_check(ad_terminal,sides["plus"]["utility"],sides["minus"]["utility"],step,terminal=True)
                initial = difference_check(ad_local,sides["plus"]["initial"],sides["minus"]["initial"],step,terminal=False)
                effects = {key:norm_summary(readouts["plus"][key]-readouts["minus"][key])
                           for key in ("reconstruction","latent","initial_flat")}
                pair = dict(step=step,terminal=terminal,initial=initial,actual_tensor_perturbations=effects)
                item["steps"].append(pair)
                evidence.emit(prefix+".fd_pair_retained",dict(parameter="head."+name,**pair))
        if kind=="image":
            variants = [("row_reverse",torch.flip(source.detach(),dims=[1]))]
        else:
            mask = torch.arange(4096)[None,:] < lengths[:,None]
            variants = [("valid_sign_flip",torch.where(mask,-source.detach(),source.detach())),
                        ("padding_only",torch.where(mask,source.detach(),torch.full_like(source,.25)))]
        for name,modified in variants:
            with torch.no_grad():
                du,dout,dy,di,_ = forward_value(adapter,kind,modified,target,lengths,evidence,mode+"."+name)
            observed = readout_copy(du,dout,dy,di)
            row = dict(name=name,initial_difference=norm_summary(observed["initial_flat"]-baseline["initial_flat"]),
                reconstruction_difference=norm_summary(observed["reconstruction"]-baseline["reconstruction"]),
                latent_difference=norm_summary(observed["latent"]-baseline["latent"]),
                utility_difference=float(du)-float(baseline["utility"]))
            if name=="padding_only":
                row["passed"] = equal_readout(observed,baseline,include_initial=True)
                row["criterion"] = "all readout/initial/scalar bytes identical"
            else:
                row["passed"] = row["initial_difference"]["finite"] and row["initial_difference"]["nonzero"]
                row["criterion"] = "initializer responds; terminal response may be weak or zero"
            record["interventions"].append(row)
        with torch.no_grad():
            restored_u,restored_output,restored_y,restored_i,_ = forward_value(
                adapter,kind,source,target,lengths,evidence,mode+".restored")
        record["restored_forward_bitwise"] = equal_readout(
            readout_copy(restored_u,restored_output,restored_y,restored_i),baseline,include_initial=True)
        record["local_direction_checks"] = [step["initial"] for item in record["directions"] for step in item["steps"]]
        record["terminal_direction_checks"] = [step["terminal"] for item in record["directions"] for step in item["steps"]]
        record["local_initializer_passed"] = all(r["passed"] for r in record["local_direction_checks"])
        record["terminal_resolution_passed"] = all(r["passed"] for r in record["terminal_direction_checks"])
        record["chain_passed"] = record["chain"]["passed"] and record["continuation_formula"]["passed"]
        record["interface_and_graph_passed"] = (record["gradient_presence_finite"] and record["inactive_grad_buffers_empty"]
            and record.get("padding_input_output_derivatives_zero",True)
            and record.get("local_padding_input_derivatives_zero",True)
            and all(r["passed"] for r in record["interventions"]) and record["restored_forward_bitwise"])
        record["passed"] = all(record[k] for k in ("local_initializer_passed","terminal_resolution_passed",
                                                  "chain_passed","interface_and_graph_passed"))
        record["status"] = "COMPLETED"
    finally:
        original_error = sys.exc_info()[1]
        try:
            restore(adapter.model,model_state)
            restore(adapter.conditioner,head_state)
            record["model_restored_exact"] = exact_state(adapter.model,model_state)
            record["head_restored_exact"] = exact_state(adapter.conditioner,head_state)
            record["flags_restored"] = model_flags==flags(adapter.model) and head_flags==flags(adapter.conditioner)
            evidence.save_tensors(prefix+".RESTORED_HEAD.pt",adapter.conditioner.state_dict())
            if not record["model_restored_exact"] or not record["head_restored_exact"] or not record["flags_restored"]:
                raise AssertionError("exact original model/head restoration")
        except BaseException as error:
            record["passed"],record["status"] = False,"RESTORE_FAILED"
            evidence.retention_errors.append(dict(stage=prefix+".finally",type=type(error).__name__,error=str(error)[:512]))
            if original_error is None:
                raise
    evidence.write_json(prefix+".QUALIFICATION.json",record)
    evidence.emit(prefix+".complete",dict(passed=record["passed"],terminal_resolution_passed=record["terminal_resolution_passed"]))
    return record
