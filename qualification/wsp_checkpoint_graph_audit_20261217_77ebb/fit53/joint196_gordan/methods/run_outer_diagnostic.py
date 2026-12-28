"""All chosen-terminal sign necessities, then a frozen-action outer relaxation.
Uses cached design representations only. Never builds/evaluates a new model.
"""
from pathlib import Path
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
import datetime,gzip,hashlib,json,sys,time
from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog
from joint196_exact_compiler import encode_rows,check_linear,check_norm,norm_separation_certificate
from joint196_outer_compiler import outer_cell
from diagnose_joint196_infeasibility import solve_exact

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d,zipped=False):
    b=(json.dumps(d,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    p.parent.mkdir(parents=True,exist_ok=True)
    if zipped:
        with p.open("xb") as f:
            with gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0) as z:z.write(b)
    else:
        with p.open("xb") as f:f.write(b)
def main():
    out=ROOT/"outer_diagnostic_v1";out.mkdir(exist_ok=False)
    cpu=time.process_time();wall=time.perf_counter()
    p=json.loads((ROOT/"OUTER_DIAGNOSTIC_FROZEN.json").read_text())
    assert sha(__file__)==p["runner_sha256"]
    for name,pin in p["code_pins"].items():assert sha(ROOT/"src"/name)==pin
    for name,pin in p["input_pins"].items():assert sha(ROOT/name)==pin
    save(out/"STARTED.json",dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        protocol_sha256=sha(ROOT/"OUTER_DIAGNOSTIC_FROZEN.json"),test_worlds_read=0,new_seed_draws=0,candidate_forward_calls=0))
    d=ROOT/"diagnostics_v1"
    with np.load(d/"DESIGN_REPRESENTATIONS.npz") as arrays:H=arrays["hidden49"].copy();masks=arrays["masks"].copy()
    meta=json.loads((d/"STATE_METADATA.json").read_text())
    groups=json.loads((ROOT/"results/design33/REPRESENTATION_GROUPS.json").read_text())["groups"]
    first={};indices={}
    for i,m in enumerate(meta):first.setdefault(m["old_group"],i);indices.setdefault(m["old_group"],[]).append(i)
    parent=json.loads(gzip.decompress((ROOT/"private/source/private/fit_53_A.json.gz").read_bytes()))
    center=np.c_[parent["network"]["w2"],parent["network"]["b2"]].ravel()
    radius=F(p["radius"]);margin=F(p["strict_score_margin"])
    signrows=[];sign_groups=[];target=[]
    for g in groups:
        gi=g["group"];i=first[gi];h=H[i];legal=masks[i].tolist()
        assert all(np.array_equal(H[j].view(np.uint64),h.view(np.uint64)) and np.array_equal(masks[j],masks[i]) for j in indices[gi])
        target.append(dict(group=gi,h=h,legal=legal,action=g["chosen"]))
        if g["chosen"] in (4,5):
            sign=-1 if g["chosen"]==4 else 1
            signrows.append(sign*h);sign_groups.append(dict(group=gi,sign=sign,members=indices[gi]))
    A=np.asarray(signrows);np.save(out/"ALL_CHOSEN_TERMINAL_SIGNED_H.npy",A)
    save(out/"ALL_CHOSEN_TERMINAL_GROUPS_PRIVATE.json",sign_groups)
    started=time.process_time()
    opt=linprog(np.r_[np.zeros(49),-1.],A_ub=np.c_[-A,np.ones(len(A))],b_ub=np.zeros(len(A)),
                bounds=[(-1,1)]*49+[(None,None)],method="highs")
    rec=dict(success=bool(opt.success),status=int(opt.status),message=opt.message,
             cpu_seconds=time.process_time()-started,rows=len(A),target_logit_margin_exact=str(2*margin),
             normalized_maximum_margin=float(opt.x[49]) if opt.x is not None else None)
    permits_outer=False;certificate=None
    if opt.x is not None:
        np.savez_compressed(out/"ALL_CHOSEN_TERMINAL_SIGN_LP.npz",belief=opt.x[:49],t=opt.x[49],
                            marginals=opt.ineqlin.marginals)
        vals=[sum((F(float(a))*F(float(b)) for a,b in zip(row,opt.x[:49])),F(0)) for row in A]
        low=min(vals);rec["exact_minimum_logit"]=str(low);rec["certified_strict_separator"]=low>0
        if low>0:
            factor=4*margin/low
            candidate=np.array([float(factor*F(float(x))) for x in opt.x[:49]])
            exactvals=[sum((F(float(a))*F(float(b)) for a,b in zip(row,candidate)),F(0)) for row in A]
            nc=check_norm(candidate,center[-49:],radius)
            permits_outer=min(exactvals)>=2*margin and nc["passed"]
            rec.update(rescaled_exact_minimum=str(min(exactvals)),rescaled_exact_norm=nc,
                       certified_fixed_margin_inside_ball=permits_outer)
            np.save(out/"NECESSARY_SIGN_WITNESS_ONLY.npy",candidate)
        else:
            lam=np.maximum(0.,-opt.ineqlin.marginals);support=np.flatnonzero(lam>0).tolist()
            matrix=[[F(float(A[j,i])) for j in support] for i in range(49)]+[[F(1)]*len(support)]
            if support:
                t0=time.process_time();answer,info=solve_exact(matrix,[F(0)]*49+[F(1)])
                rec.update(exact_reconstruction=info,exact_reconstruction_cpu_seconds=time.process_time()-t0)
                good=answer is not None and all(x>=0 for x in answer)
                if answer is not None:
                    balance=[sum((F(float(A[j,i]))*v for j,v in zip(support,answer)),F(0)) for i in range(49)]
                    assert balance==[F(0)]*49 and sum(answer,F(0))==1
                    certificate=dict(certified_no_strict_separator=good,indices=support,multipliers=[str(x) for x in answer],
                                     exact_balance=[str(x) for x in balance],exact_sum=str(sum(answer,F(0))),
                                     matrix_sha256=sha(out/"ALL_CHOSEN_TERMINAL_SIGNED_H.npy"))
                    save(out/"EXACT_GORDAN_CERTIFICATE_PRIVATE.json",certificate)
                rec["certified_no_strict_separator"]=good
            if not rec.get("certified_no_strict_separator",False):
                rec["scope"]="Numerical zero/failed exact reconstruction remains inconclusive."
    save(out/"ALL_CHOSEN_TERMINAL_SIGN_RESULT.json",rec)
    if not permits_outer:
        # A bounded fixed-margin necessary LP may certify the declared cell even if strict separation is unresolved.
        rows=[dict(coeff={i:F(float(x)) for i,x in enumerate(row) if x},rhs=2*margin) for row in A]
        fixed=linprog(np.r_[np.zeros(49),1.],A_ub=np.c_[-A,-np.ones(len(A))],
            b_ub=-np.full(len(A),float(2*margin)),
            bounds=[(float(x-radius),float(x+radius)) for x in center[-49:]]+[(0,None)],method="highs")
        fixedrec=dict(success=bool(fixed.success),status=int(fixed.status),message=fixed.message,
                      phase1_slack=float(fixed.fun) if fixed.fun is not None else None)
        if fixed.x is not None:
            np.savez_compressed(out/"FIXED_MARGIN_SIGN_PHASE1.npz",theta=fixed.x[:49],slack=fixed.x[49],
                                marginals=fixed.ineqlin.marginals)
            fixedrec["exact_point_constraints"]=check_linear(fixed.x[:49],rows)
            fixedrec["exact_point_norm"]=check_norm(fixed.x[:49],center[-49:],radius)
            permits_outer=fixedrec["exact_point_constraints"]["passed"] and fixedrec["exact_point_norm"]["passed"]
            fixedrec["certified_point_inside_ball"]=permits_outer
            fixedrec["exact_norm_separation"]=norm_separation_certificate(rows,center[-49:],radius,
                                              np.maximum(0.,-fixed.ineqlin.marginals))
        save(out/"FIXED_MARGIN_SIGN_RESULT.json",fixedrec)
        if not permits_outer:
            save(out/"RESULT.json",dict(status="chosen_terminal_sign_obstruction_or_inconclusive",signs=rec,fixed_margin=fixedrec,
                outer_executed=False,scope="Only this chosen-action cell. Alternative actions in existing safe sets are not excluded.",
                candidate_forward_calls=0,test_worlds_read=0,new_seed_draws=0,
                total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall))
            print(json.dumps(dict(outer_executed=False,signs=rec,fixed_margin=fixedrec)),flush=True);return

    constraints=[];metadata=[]
    for t in target:
        rows,md=outer_cell(t["h"],t["action"],t["legal"],center,radius,margin,tag=t["group"])
        constraints+=rows;metadata.append(dict(group=t["group"],**md))
    save(out/"COMPILED_OUTER_CONSTRAINTS.json.gz",encode_rows(constraints),True)
    save(out/"OUTER_CONSTANTS_PRIVATE.json.gz",metadata,True)
    C=np.zeros((len(constraints),196));rhs=[]
    for i,r in enumerate(constraints):
        for j,v in r["coeff"].items():C[i,j]=float(v)
        rhs.append(float(r["rhs"]))
    rhs=np.asarray(rhs)
    save(out/"OUTER_PRE_SOLVER_RECEIPT.json",dict(groups=len(target),states=len(H),constraints=len(constraints),
         radius_exact=str(radius),strict_score_margin_exact=str(margin),code_pins=p["code_pins"],
         scope="Necessary outer relaxation valid only together with the original radius ball; no arbitrary terminal U."))
    started=time.process_time()
    lp=linprog(np.r_[np.zeros(196),1.],A_ub=np.c_[-C,-np.ones(len(C))],b_ub=-rhs,
                bounds=[(float(x-radius),float(x+radius)) for x in center]+[(0,None)],method="highs")
    result=dict(success=bool(lp.success),status=int(lp.status),message=lp.message,
        phase1_slack=float(lp.fun) if lp.fun is not None else None,cpu_seconds=time.process_time()-started)
    if lp.x is not None:
        np.savez_compressed(out/"OUTER_PHASE1_OUTPUT.npz",theta=lp.x[:196],slack=lp.x[196],
                            marginals=lp.ineqlin.marginals,center=center)
        lam=np.maximum(0.,-lp.ineqlin.marginals)
        np.save(out/"OUTER_MULTIPLIERS.npy",lam)
        certificate=norm_separation_certificate(constraints,center,radius,lam)
        result["exact_norm_separation"]=certificate
        result["exact_outer_point_constraints"]=check_linear(lp.x[:196],constraints)
        result["exact_outer_point_norm"]=check_norm(lp.x[:196],center,radius)
        result["certified_outer_ball_point"]=result["exact_outer_point_constraints"]["passed"] and result["exact_outer_point_norm"]["passed"]
    save(out/"OUTER_SOLVER_RESULT.json",result)
    save(out/"RESULT.json",dict(status="outer_diagnostic_complete",signs=rec,outer=result,outer_executed=True,
        scope="A valid exact outer norm separation excludes this declared chosen-action/margin cell in the ball. Outer feasibility does not prove nonlinear feasibility or existence of a safe policy.",
        candidate_forward_calls=0,test_worlds_read=0,new_seed_draws=0,new_worlds=0,
        total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall))
    print(json.dumps(dict(outer=result,total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall)),flush=True)
if __name__=="__main__":main()

