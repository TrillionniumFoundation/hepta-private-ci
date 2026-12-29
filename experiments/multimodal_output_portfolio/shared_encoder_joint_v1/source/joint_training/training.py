"""Fixed 2-seed, 4-arm, 4-step experiment. No value calculation at import."""
from copy import deepcopy
import math
import struct
import torch
from .config import (ARMS, SEEDS, UPDATES, LEARNING_RATE, GRADIENT_NORM_CAP,
                     FD_STEP, FD_ABSOLUTE_TOLERANCE, FD_RELATIVE_TOLERANCE)
from .model_io import EncoderHooks, checkpoint, forward_batch
from .network import (SharedEncoder, assign_values, directions, gradient_values,
                      parameters, raw_parameters, values)


def mean_of(tensor):
    returned = tensor.detach().tolist()
    return math.fsum(returned)/len(returned)


def snapshot(model, contexts, seed, arm, label, ledger, augment):
    answer = {}
    for split in ("train","eval"):
        selected = [row for row in contexts if row["split"]==split]
        with torch.no_grad():
            result,driver = forward_batch(model,selected,
                "s%d:%s:%s:%s"%(seed,arm,label,split),arm,ledger,augment)
        baseline = driver.zero_service()
        answer[split] = {"mean":mean_of(result),"rows":driver.rows,
                         "zero_service_mean":math.fsum(r["value"] for r in baseline)/2,
                         "zero_service_rows":baseline}
    ledger.note("snapshot",seed=seed,arm=arm,label=label,snapshot=answer)
    return answer


def finite_difference(model, train, seed, original, ledger, augment, result):
    base_raw = struct.pack("<80d",*original)
    for name,direction in directions().items():
        points = {}
        result[name] = {"direction":direction,"h":FD_STEP,"points":points,"complete":False}
        for label,multiplier in (("minus_h",-1.0),("plus_h",1.0),
                                 ("minus_half",-0.5),("plus_half",0.5)):
            step = FD_STEP*multiplier
            proposal = [x+step*d for x,d in zip(original,direction)]
            ledger.note("fd_parameter_assignment_begin",seed=seed,direction=name,
                        point=label,step=step,parameter_values=proposal)
            primary = None
            try:
                assign_values(model,proposal)
                ledger.bump("fd_parameter_writes")
                with torch.no_grad():
                    output,driver = forward_batch(model,train,
                        "s%d:fd:%s:%s"%(seed,name,label),"joint",ledger,augment)
                points[label] = {"mean":mean_of(output),"rows":driver.rows,"step":step}
                ledger.bump("fd_endpoint_batches")
                ledger.note("fd_endpoint",seed=seed,direction=name,point=label,
                            endpoint=points[label])
            except BaseException as error:
                primary = error
                raise
            finally:
                try:
                    assign_values(model,original)
                    ledger.bump("fd_restores")
                    restored = raw_parameters(model)==base_raw
                    ledger.check("s%d:fd:%s:%s:restore"%(seed,name,label),restored)
                    if not restored:
                        raise ArithmeticError("FD restoration changed original parameter bytes")
                except BaseException as cleanup:
                    if primary is None:
                        raise
                    ledger.cleanup_error(cleanup,"fd_restore:"+name+":"+label)
        full = (points["plus_h"]["mean"]-points["minus_h"]["mean"])/(2*FD_STEP)
        half = (points["plus_half"]["mean"]-points["minus_half"]["mean"])/FD_STEP
        result[name].update(central_h=full,central_half=half,richardson=2*half-full,complete=True,
                            scope="fixed reoptimized true value; observed numeric diagnostic")
    return result


def step(model, train, seed, arm, index, initial_snapshot, fd, ledger, augment):
    before = values(model)
    before_raw = struct.pack("<80d",*before)
    model.zero_grad(set_to_none=True)
    ledger.note("training_step_begin",seed=seed,arm=arm,step=index,
                parameter_values=before,parameter_sha256=ledger.hash_bytes(before_raw))
    objective,driver = forward_batch(model,train,
        "s%d:%s:step%d"%(seed,arm,index),arm,ledger,augment)
    if index==0:
        keys = ("context_id","value","z","alpha")
        actual = [{k:row[k] for k in keys} for row in driver.rows]
        expected = [{k:row[k] for k in keys} for row in initial_snapshot["train"]["rows"]]
        ledger.check("s%d:%s:initial_train_forward_equal"%(seed,arm),actual==expected,
                     initial=expected,arm_first_forward=actual)
    loss = -objective.mean()
    ledger.begin("training_backward",seed=seed,arm=arm,step=index,
                 objective_values=objective.detach().tolist(),loss=float(loss.detach()),
                 parameter_values=before)
    ledger.bump("backward_attempts")
    loss.backward()
    ledger.bump("backward_returns")
    raw_gradient,presence = gradient_values(model)
    ledger.active["returned_parameter_gradient"] = raw_gradient
    ledger.active["gradient_presence"] = presence
    ledger.check("s%d:%s:step%d:gradient_presence"%(seed,arm,index),
                 len(presence)==6 and all(r["present"] for r in presence),presence=presence)
    if arm in ("z_path_only","alpha_path_only"):
        start,stop = (52,80) if arm=="z_path_only" else (24,52)
        ledger.check("s%d:%s:step%d:masked_head_gradient_zero"%(seed,arm,index),
                     all(x==0.0 for x in raw_gradient[start:stop]),
                     masked_gradient=raw_gradient[start:stop])
    directional = {}
    if index==0:
        for name,direction in directions().items():
            analytic = -math.fsum(g*d for g,d in zip(raw_gradient,direction))
            reference = fd[name]["richardson"]
            threshold = FD_ABSOLUTE_TOLERANCE+FD_RELATIVE_TOLERANCE*abs(analytic)
            row = {"analytic_value_direction":analytic,"reoptimized_fd":reference,
                   "analytic_minus_fd":analytic-reference,"threshold":threshold,
                   "arm_is_complete_gradient":arm=="joint"}
            directional[name] = row
            if arm=="joint":
                ledger.bump("joint_fd_checks")
                ledger.check("s%d:joint:%s:fd"%(seed,name),
                             abs(analytic-reference)<=threshold,**row)
            else:
                ledger.note("initial_gradient_path_comparison",seed=seed,arm=arm,direction=name,comparison=row)
    norm = math.sqrt(math.fsum(g*g for g in raw_gradient))
    if not math.isfinite(norm):
        raise ArithmeticError("nonfinite optimizer gradient norm")
    factor = min(1.0,GRADIENT_NORM_CAP/norm) if norm>0 else 1.0
    ledger.finish(gradient=raw_gradient,presence=presence,norm=norm,clip_factor=factor,
                  initial_directional_diagnostics=directional)
    ledger.begin("sgd_update",seed=seed,arm=arm,step=index,
                 parameters_before=before,unclipped_loss_gradient=raw_gradient,
                 clip_factor=factor,learning_rate=LEARNING_RATE)
    with torch.no_grad():
        for _,parameter in parameters(model):
            parameter.grad.mul_(factor)
            ledger.optimizer_counts["gradient_tensor_scales"] += 1
        clipped,presence_after = gradient_values(model)
        ledger.active["actual_clipped_loss_gradient"] = clipped
        ledger.active["completed_parameter_update_prefix"] = []
        for name,parameter in parameters(model):
            ledger.active["current_parameter_update"] = name
            masked = ((arm=="z_path_only" and name.startswith("alpha_head."))
                      or (arm=="alpha_path_only" and name.startswith("z_head.")))
            if masked:
                # Preserve even signed-zero words under the predeclared zero-gradient path.
                ledger.optimizer_counts["masked_tensor_updates_skipped"] += 1
            else:
                parameter.add_(parameter.grad,alpha=-LEARNING_RATE)
                ledger.optimizer_counts["parameter_tensor_adds"] += 1
                ledger.optimizer_counts["parameter_coordinate_adds"] += parameter.numel()
            ledger.active["completed_parameter_update_prefix"].append(
                {"name":name,"masked_zero_update_skipped":masked,
                 "returned_values":parameter.detach().reshape(-1).tolist()})
    ledger.bump("training_updates")
    after = values(model)
    ledger.active["returned_parameters_after"] = after
    record = {"seed":seed,"arm":arm,"step":index,
              "train_mean_before_update":mean_of(objective),"rows":driver.rows,
              "parameters_before":before,"parameters_after":after,
              "unclipped_loss_gradient":raw_gradient,"clipped_loss_gradient":clipped,
              "gradient_presence":presence,"unclipped_gradient_norm":norm,"clip_factor":factor,
              "initial_directional_diagnostics":directional}
    ledger.finish(record=record)
    return record


def experiment(document, input_identity, ledger, augment):
    contexts = document["contexts"]
    train = [row for row in contexts if row["split"]=="train"]
    outcomes = []
    ledger.experiment_prefix = outcomes
    for seed in SEEDS:
        result = {"seed":seed,"initial_checkpoint":None,"initial":None,
                  "initial_fd":{},"arms":[]}
        outcomes.append(result)
        ledger.begin("network_initialization",seed=seed)
        torch.manual_seed(seed)
        ledger.bump("network_initializations")
        initial_model = SharedEncoder()
        original = values(initial_model)
        original_raw = struct.pack("<80d",*original)
        if list(initial_model.buffers()):
            raise ValueError("the fixed encoder must have no hidden persistent buffers")
        ledger.finish(parameter_values=original,parameter_sha256=ledger.hash_bytes(original_raw))
        initial_checkpoint = checkpoint(initial_model,seed,"shared-initial",0,ledger,input_identity)
        result["initial_checkpoint"] = initial_checkpoint
        with EncoderHooks(initial_model,ledger):
            initial = snapshot(initial_model,contexts,seed,"joint","shared-initial",ledger,augment)
            result["initial"] = initial
            fd = finite_difference(initial_model,train,seed,original,ledger,augment,result["initial_fd"])
        for arm in ARMS:
            ledger.begin("arm_clone",seed=seed,arm=arm)
            ledger.bump("arm_clones")
            model = deepcopy(initial_model)
            clone_bytes = raw_parameters(model)
            ledger.check("s%d:%s:clone_identical"%(seed,arm),clone_bytes==original_raw)
            if clone_bytes!=original_raw:
                raise ArithmeticError("arm clone failed original-byte fairness")
            ledger.finish(parameter_sha256=ledger.hash_bytes(clone_bytes))
            current = {"arm":arm,"steps":[],"final_checkpoint":None,"final":None}
            result["arms"].append(current)
            with EncoderHooks(model,ledger):
                for index in range(UPDATES):
                    current["steps"].append(step(model,train,seed,arm,index,initial,fd,ledger,augment))
                if arm in ("z_path_only","alpha_path_only"):
                    start,stop = (52,80) if arm=="z_path_only" else (24,52)
                    final_raw = raw_parameters(model)
                    ledger.check("s%d:%s:masked_head_parameter_bytes_unchanged"%(seed,arm),
                                 final_raw[8*start:8*stop]==original_raw[8*start:8*stop])
                current["final_checkpoint"] = checkpoint(model,seed,arm+"-final",UPDATES,ledger,input_identity)
                current["final"] = snapshot(model,contexts,seed,arm,"final",ledger,augment)
            current["signed_gain"] = {
                split:current["final"][split]["mean"]-initial[split]["mean"] for split in ("train","eval")}
            current["signed_zero_service_gain"] = {
                split:current["final"][split]["zero_service_mean"]-initial[split]["zero_service_mean"]
                for split in ("train","eval")}
            current["parameter_values_final"] = values(model)
            ledger.note("arm_complete",seed=seed,arm=arm,
                        signed_gain=current["signed_gain"],signed_zero_service_gain=current["signed_zero_service_gain"])
        by_arm = {row["arm"]:row for row in result["arms"]}
        result["joint_minus_other_final"] = {
            arm:{split:by_arm["joint"]["final"][split]["mean"]-by_arm[arm]["final"][split]["mean"]
                 for split in ("train","eval")} for arm in ARMS if arm!="joint"}
        ledger.note("seed_complete",seed=seed,comparisons=result["joint_minus_other_final"])
    return outcomes
