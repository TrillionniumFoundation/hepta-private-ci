"""Bounded private Laya weight proposals with original-parent norm rollback."""
import copy
import math
import time
import numpy as np
import torch
from tensor_words import same_bits
from original.model import tensor_hash
from original.resident_row_accounting import batches, row_id
from original.resident_price_input import RAW
from original_loss import supervised_loss
from cached_features import scorer
from direct_math import label_design, trust_region_ridge, remaining_last_row_radius

ARMS=("KEEP","DIRECT_LAST_ROW","GD_PROXY_64","ADAMW_LAST_ROW_64",
      "ADAMW_PRICE_64","GAUGE_ADAMW_LAST_ROW_64")
STEPS=64

def trainable_parameters(cell,last_only):
    wanted=("model.scorer.3.A","model.scorer.3.B") if last_only else (
        "model.scorer.1.A","model.scorer.1.B","model.scorer.3.A","model.scorer.3.B")
    named=dict(cell.named_parameters())
    if any(n not in named or not named[n].requires_grad for n in wanted):
        raise ValueError("original PRICE parameter identity")
    return {n:named[n] for n in wanted}

def unchanged_action(before,after):
    names=[n for n in before if ".act_head." in n]
    if len(names)!=2 or any(not same_bits(before[n],after[n]) for n in names):
        raise ValueError("ACT adapter changed in PRICE-only study")

def effective_last(cell):
    return cell.adapters["scorer.3"].full_effective_weight().detach().cpu().double().numpy()[0]

def proxy_problem(cell,cache,profile,rows):
    with torch.no_grad():
        features=np.stack([cache.get(profile,[row],False)["g"][0].double().numpy() for row in rows])
    parent=cell.parent_effective["scorer.3"].detach().cpu().double().numpy()[0]
    labels=np.array([row["target_class"] for row in rows],dtype=np.int64)
    design,residual=label_design(features,labels,parent)
    radius,receipt=remaining_last_row_radius(cell.norm_report())
    return design,residual,parent,radius,receipt

def emit_last(cell,desired):
    layer=cell.adapters["scorer.3"]
    b=float(layer.B.detach().reshape(-1)[0])
    if tuple(layer.A.shape)!=(1,768) or tuple(layer.B.shape)!=(1,1) or not math.isfinite(b) or b==0:
        raise ValueError("nonzero original rank-one output factor required")
    base=layer.base.weight.detach().cpu().double().numpy()[0]
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        emitted=np.asarray((desired-base)/b,dtype=np.float32)
    if not np.isfinite(emitted).all():raise ArithmeticError("unrepresentable F32 last-row factors")
    with torch.no_grad():layer.A.copy_(torch.from_numpy(emitted.reshape(1,768)))
    # The original factored forward is retained; never replace it by merged BA.
    return cell.norm_report()

def direct(cell,cache,profile,rows,record,work):
    before=time.monotonic();cpu=time.process_time()
    d,r,parent,radius,radius_receipt=proxy_problem(cell,cache,profile,rows)
    work["direct_svd_attempts"]+=1
    delta,proof=trust_region_ridge(d,r,radius)
    work["direct_svd_completed"]+=proof["svd_calls"]
    norm=emit_last(cell,parent+delta)
    actual=effective_last(cell)-parent
    residual=d@actual-r
    if not np.isfinite(residual).all():raise ArithmeticError("emitted proxy residual nonfinite")
    record.update(method="ONE_SVD_RIDGE_TRUST_REGION",proof=proof,radius=radius_receipt,
        emitted_norm=norm,emitted_proxy_objective=float((residual@residual+1e-6*(actual@actual))/2),
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-before)
    if norm["within_profile"] is not True:raise ArithmeticError("original F32 parent norm gate")
    return record

def proxy_gradient(cell,cache,profile,rows,record,work):
    """Same quadratic/ball as DIRECT; 64 projected full-batch gradient steps.

    This control differentiates the linear proxy only. It is not counted as a
    neural backward pass and starts at zero displacement from the old last row.
    """
    before=time.monotonic();cpu=time.process_time()
    d,r,parent,radius,radius_receipt=proxy_problem(cell,cache,profile,rows)
    # Frobenius squared is an upper bound for ||D||_2^2, requiring no extra SVD.
    lipschitz=float((d*d).sum()+1e-6)
    if not math.isfinite(lipschitz) or lipschitz<=0:raise ArithmeticError("proxy Lipschitz bound")
    dt=torch.from_numpy(d);rt=torch.from_numpy(r)
    delta=torch.zeros(768,dtype=torch.float64,requires_grad=True)
    curve=[]
    for step in range(STEPS):
        error=dt@delta-rt
        loss=(error.square().sum()+1e-6*delta.square().sum())/2
        grad,=torch.autograd.grad(loss,delta)
        if not torch.isfinite(grad).all():raise ArithmeticError("proxy gradient nonfinite")
        with torch.no_grad():
            proposed=delta-grad/lipschitz
            norm=float(torch.linalg.vector_norm(proposed))
            if norm>radius:proposed*=radius/norm
            delta.copy_(proposed)
        work["proxy_gradient_steps"]+=1
        curve.append({"step":step+1,"pre_step_objective":float(loss.detach())})
    norm=emit_last(cell,parent+delta.detach().numpy())
    actual=effective_last(cell)-parent;residual=d@actual-r
    record.update(method="MATCHED_QUADRATIC_PROJECTED_GRADIENT_64",radius=radius_receipt,
        lipschitz_upper_bound=lipschitz,initial_last_row="ORIGINAL_PARENT_EFFECTIVE_ROW",
        curve=curve,emitted_norm=norm,
        emitted_proxy_objective=float((residual@residual+1e-6*(actual@actual))/2),
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-before,
        neural_backward_calls=0,proxy_gradient_steps=STEPS)
    if norm["within_profile"] is not True:raise ArithmeticError("original F32 parent norm gate")
    return record

def gauge(cell,cache,profiles,rows):
    """One label-free power-of-two gauge, accepted only after exact replay."""
    layer=cell.adapters["scorer.3"]
    a_norm=float(torch.linalg.vector_norm(layer.A.detach().double()))
    b_norm=float(torch.linalg.vector_norm(layer.B.detach().double()))
    if not a_norm>0 or not b_norm>0:raise ArithmeticError("nonzero gauge factors")
    exponent=round(.5*math.log2(b_norm/a_norm))
    if not -32<=exponent<=32:raise ArithmeticError("bounded gauge exponent")
    before_effective=layer.full_effective_weight().detach().clone()
    before_norm=copy.deepcopy(cell.norm_report())
    before={p:cache.price_and_action(p,rows) for p in profiles}
    with torch.no_grad():
        layer.A.mul_(2.**exponent);layer.B.mul_(2.**(-exponent))
    if not torch.isfinite(layer.A).all() or not torch.isfinite(layer.B).all():
        raise ArithmeticError("gauge factors nonfinite")
    if not same_bits(before_effective,layer.full_effective_weight().detach()) or cell.norm_report()!=before_norm:
        raise ArithmeticError("gauge changed emitted effective weight or norm")
    for profile in profiles:
        after=cache.price_and_action(profile,rows)
        if any(not same_bits(a,b) for a,b in zip(before[profile],after)):
            raise ArithmeticError("gauge changed original factored PRICE or RAW ACT")
    return {"power_of_two_exponent":exponent,"before_A_norm":a_norm,"before_B_norm":b_norm,
            "forward_equivalence":"EXACT_F32_ON_ALL32_TRAIN_AND_BOTH_RENDERERS",
            "global_function_equivalence_claimed":False}

def train(cell,cache,profile,rows,last_only,record,work,journal,failed_state):
    before=time.monotonic();cpu=time.process_time()
    chosen=trainable_parameters(cell,last_only)
    optimizer=torch.optim.AdamW(list(chosen.values()),lr=.0001,weight_decay=0.)
    pairs=batches(rows)
    if len(pairs)!=16 or any(len(pair)!=2 for pair in pairs):raise ValueError("original16 two-row batches")
    steps=[]
    for epoch in range(4):
        for index,pair in enumerate(pairs):
            start=time.monotonic();cpu_start=time.process_time()
            saved=cell.trainable_state();opt=copy.deepcopy(optimizer.state_dict())
            for p in cell.parameters():p.grad=None
            cell.train(True)
            with torch.enable_grad():
                entry=cache.get(profile,pair,True)
                logits=scorer(cell,entry)
                labels=torch.tensor([r["target_class"] for r in pair],dtype=torch.long)
                mask=torch.tensor([r["teacher_probs"] is not None for r in pair],dtype=torch.bool)
                teachers=torch.tensor([r["teacher_probs"] or [0.]*7 for r in pair],dtype=torch.float32)
                loss=supervised_loss(logits,labels,teachers,mask)
                work["neural_backward_attempts"]+=1
                gradients=torch.autograd.grad(loss,tuple(chosen.values()))
                work["neural_backward_completed"]+=1
            if any(not torch.isfinite(g).all() for g in gradients):
                raise ArithmeticError("nonfinite PRICE gradient")
            for p,g in zip(chosen.values(),gradients):p.grad=g
            gradient_norm=float(torch.nn.utils.clip_grad_norm_(list(chosen.values()),1.,error_if_nonfinite=True))
            gradient_hash={n:tensor_hash(p.grad) for n,p in chosen.items()}
            work["optimizer_steps_attempted"]+=1
            try:
                optimizer.step()
            except BaseException as exc:
                failed_state(cell.trainable_state(),{"profile":profile,"epoch":epoch+1,
                    "batch":index+1,"reason":"OPTIMIZER_STEP_EXCEPTION","type":type(exc).__name__})
                cell.restore_trainable(saved);optimizer.load_state_dict(opt)
                if any(not same_bits(v,cell.trainable_state()[n]) for n,v in saved.items()) or not same_optimizer_state(opt,optimizer.state_dict()):
                    raise ArithmeticError("failed optimizer call rollback failed") from exc
                work["optimizer_exception_rollbacks"]+=1
                journal({"event":"OPTIMIZER_STEP_EXCEPTION_ROLLED_BACK","profile":profile,
                    "epoch":epoch+1,"batch":index+1,"type":type(exc).__name__,
                    "cpu_seconds":time.process_time()-cpu_start,"wall_seconds":time.monotonic()-start})
                raise
            work["optimizer_steps_completed"]+=1
            norm=cell.norm_report();applied=norm["within_profile"] is True
            if not applied:
                failed_state(cell.trainable_state(),{"profile":profile,"epoch":epoch+1,
                    "batch":index+1,"reason":"ORIGINAL_PARENT_NORM_GATE","norm":norm})
                cell.restore_trainable(saved);optimizer.load_state_dict(opt)
                if any(not same_bits(v,cell.trainable_state()[n]) for n,v in saved.items()):
                    raise ArithmeticError("adapter rollback failed")
                # Tensor-bearing optimizer state is checked recursively by the caller's helper.
                if not same_optimizer_state(opt,optimizer.state_dict()):
                    raise ArithmeticError("optimizer rollback failed")
                work["optimizer_steps_rolled_back"]+=1
            else:work["optimizer_steps_applied"]+=1
            unchanged_action(saved,cell.trainable_state())
            if any(p.grad is not None for p in cell.parameters() if not p.requires_grad):
                raise ArithmeticError("frozen parameter received gradient")
            row={"event":"ADAMW_STEP","profile":profile,"last_only":last_only,"step":len(steps)+1,
                 "epoch":epoch+1,"batch":index+1,"row_ids":[row_id(r) for r in pair],
                 "applied":applied,"loss_before_update":float(loss.detach()),
                 "gradient_norm_before_clip":gradient_norm,"gradient_hashes":gradient_hash,
                 "teacher_rows":int(mask.sum()),"norm":norm,
                 "cpu_seconds":time.process_time()-cpu_start,"wall_seconds":time.monotonic()-start}
            steps.append(row);journal(row)
    for p in cell.parameters():p.grad=None
    record.update(method="ADAMW_ORIGINAL_PRICE_LOSS_64",steps=steps,
        applied_steps=sum(x["applied"] for x in steps),rolled_back_steps=sum(not x["applied"] for x in steps),
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-before,
        optimizer_state_reset_each_arm=True,optimizer_state_reset_between_epochs=False)
    return record

def same_optimizer_state(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,torch.Tensor):return same_bits(a,b)
    if isinstance(a,dict):return a.keys()==b.keys() and all(same_optimizer_state(a[k],b[k]) for k in a)
    if isinstance(a,(tuple,list)):return len(a)==len(b) and all(same_optimizer_state(x,y) for x,y in zip(a,b))
    return a==b
