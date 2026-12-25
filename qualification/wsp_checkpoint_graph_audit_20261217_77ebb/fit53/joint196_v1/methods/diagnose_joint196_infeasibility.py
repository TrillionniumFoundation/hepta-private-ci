"""Diagnose an already frozen conservative joint196 infeasibility result.
No candidate generation, no fresh world/seed, no test partition access.
"""
from pathlib import Path
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[key]="1"
import copy,datetime,gzip,hashlib,json,sys,time,collections
from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog
from joint196_exact_compiler import norm_separation_certificate,decode_rows,dot,check_norm
ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/"private/source"
sys.path.insert(0,str(SOURCE/"vendor"))
from original import load_context
from fixed_value_core import prepare_law
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x") as f:json.dump(x,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
def key(x,mask):return np.asarray(x,dtype="<f8").tobytes(),tuple(mask)
def solve_exact(A,b):
    """One exact rational RREF solve; free variables are set to zero."""
    m=len(A);n=len(A[0]) if m else 0
    R=[[F(x) for x in row]+[F(y)] for row,y in zip(A,b)]
    row=0;pivots=[]
    for col in range(n):
        pivot=next((j for j in range(row,m) if R[j][col]),None)
        if pivot is None:continue
        R[row],R[pivot]=R[pivot],R[row]
        v=R[row][col];R[row]=[x/v for x in R[row]]
        for j in range(m):
            if j!=row and R[j][col]:
                t=R[j][col];R[j]=[x-t*y for x,y in zip(R[j],R[row])]
        pivots.append(col);row+=1
        if row==m:break
    if any(not any(r[:n]) and r[n] for r in R):return None,dict(rank=len(pivots),inconsistent=True)
    x=[F(0)]*n
    for i,j in enumerate(pivots):x[j]=R[i][n]
    assert all(sum((v*w for v,w in zip(r,x)),F(0))==F(y) for r,y in zip(A,b))
    return x,dict(rank=len(pivots),free=n-len(pivots),inconsistent=False)

def main():
    out=ROOT/"diagnostics_v1";out.mkdir(exist_ok=False)
    cpu=time.process_time();wall=time.perf_counter()
    protocol=json.loads((ROOT/"DIAGNOSTIC_FROZEN.json").read_text())
    freeze=json.loads((ROOT/"DIAGNOSTIC_CODE_FREEZE.json").read_text())
    assert sha(__file__)==freeze["source_sha256"]
    assert sha(ROOT/"DIAGNOSTIC_FROZEN.json")==freeze["protocol_sha256"]
    old_method=json.loads((ROOT/"METHOD_FROZEN.json").read_text())
    parent_path=SOURCE/"private/fit_53_A.json.gz"
    assert sha(parent_path)==old_method["parent_sha256"]
    parent=json.loads(gzip.decompress(parent_path.read_bytes()))
    pins=json.loads((SOURCE/"original_sources/ORIGINAL_SOURCE_PINS.json").read_text())
    pins={k:{q:v[q] for q in ("bytes","sha256")} for k,v in pins.items()}
    ctx,Actor,*_=load_context(np,SOURCE/"original_sources",pins,{})
    actor=Actor(parent)
    w1=actor.network["w1"].copy();w1[:,3]=0.
    theta0=np.c_[actor.network["w2"],actor.network["b2"]].ravel()
    oldgroups=json.loads((ROOT/"results/design33/REPRESENTATION_GROUPS.json").read_text())
    assert not oldgroups["conflicts"]
    states_meta={}
    for g in oldgroups["groups"]:
        for m in g["members"]:
            states_meta[m["world"],m["state"]]={**m,"old_group":g["group"]}
    rawgroups={};hgroups={};worlds=[];X=[];H=[];masks=[];metas=[]
    receipt=json.loads((ROOT/"results/design33/PRE_SOLVER_RECEIPT.json").read_text())
    for wi,r in enumerate(receipt["inputs"]):
        p=ROOT/"private/worlds"/f"{r['phase']}_{r['index']:02d}_inputs.json.gz"
        assert sha(p)==r["sha256"]
        d=json.loads(gzip.decompress(p.read_bytes()));worlds.append(d)
        for si,s in enumerate(d["states"]):
            mass,bank,pub=actor.represent(d["public"],s)
            x=np.r_[pub,mass,bank];h=np.r_[np.tanh(w1@x+actor.network["b1"]),1.]
            assert np.isfinite(x).all() and np.isfinite(h).all()
            mask=d["masks"][si];j=len(X)
            X.append(x);H.append(h);masks.append(mask)
            metas.append({**states_meta[wi,si],"phase":r["phase"],"world_index":r["index"],"tick":s["tick"]})
            rawgroups.setdefault(key(np.delete(x,3),mask),[]).append(j)
            hgroups.setdefault(key(h,mask),[]).append(j)
        print(json.dumps(dict(prepared=r["phase"],index=r["index"],states=len(d["states"]))),flush=True)
    X=np.asarray(X);H=np.asarray(H);masks=np.asarray(masks)
    assert len(X)==receipt["states"] and len(hgroups)==receipt["groups"]
    rebuilt=[set(metas[j]["old_group"] for j in ids) for ids in hgroups.values()]
    assert all(len(x)==1 for x in rebuilt) and len({next(iter(x)) for x in rebuilt})==len(rebuilt)
    np.savez_compressed(out/"DESIGN_REPRESENTATIONS.npz",raw85=X,hidden49=H,masks=masks)
    save(out/"STATE_METADATA.json",metas)
    rawmeta=[];raw_conf=[];hidden_compression=[];mandatory={}
    for gi,ids in enumerate(rawgroups.values()):
        safe=set.intersection(*(set(metas[j]["safe"]) for j in ids))
        record=dict(group=gi,member_indices=ids,safe_intersection=sorted(safe))
        rawmeta.append(record)
        if not safe:
            raw_conf.append({**record,"terminal_only":all(not masks[j,1:4].any() for j in ids)})
    for ids in hgroups.values():
        ks={key(np.delete(X[j],3),masks[j]) for j in ids}
        if len(ks)>1:hidden_compression.append(dict(member_indices=ids,raw_classes=len(ks)))
    for j,m in enumerate(metas):
        if masks[j,1:4].any():continue
        safe=m["safe"]
        if len(safe)==1 and safe[0] in (4,5):
            assert masks[j,0] and masks[j,4] and masks[j,5]
            s=1 if safe[0]==5 else -1
            k=(H[j].astype("<f8").tobytes(),s)
            mandatory.setdefault(k,dict(h=H[j],sign=s,members=[]))["members"].append(j)
    signed=np.array([v["sign"]*v["h"] for v in mandatory.values()])
    signmeta=[dict(sign=v["sign"],members=v["members"]) for v in mandatory.values()]
    np.save(out/"MANDATORY_TERMINAL_SIGNED_H.npy",signed)
    save(out/"RAW_GROUPS_PRIVATE.json",dict(groups=rawmeta,conflicts=raw_conf,hidden_compression=hidden_compression))
    save(out/"MANDATORY_TERMINAL_SIGN_METADATA.json",signmeta)
    collision=dict(states=len(X),worlds=len(worlds),raw84_mask_groups=len(rawgroups),hidden49_mask_groups=len(hgroups),
        raw_empty_safe_intersections=len(raw_conf),raw_terminal_empty_safe_intersections=sum(r["terminal_only"] for r in raw_conf),
        hidden_groups_merging_distinct_raw_inputs=len(hidden_compression),
        mandatory_terminal_unique_rows=len(signed),mandatory_terminal_states=sum(len(v["members"]) for v in mandatory.values()),
        terminal_required_sign_counts={str(s):sum(v["sign"]==s for v in mandatory.values()) for s in (-1,1)},
        scope="Empty nonterminal one-step safe intersections do not alone prove all value-preserving policies impossible.")
    save(out/"COLLISION_SUMMARY.json",collision)

    # Existing norm-certificate support attribution, no re-solving the head.
    lam=np.load(ROOT/"results/design33/INFEASIBILITY_MULTIPLIERS.npy")
    enc=json.loads(gzip.decompress((ROOT/"results/design33/COMPILED_CONSTRAINTS.json.gz").read_bytes()))
    assert len(enc)==len(lam)
    supported=[(i,decode_rows([r])[0],F(float(lam[i]))) for i,r in enumerate(enc) if lam[i]>0]
    cats=collections.defaultdict(list)
    for i,r,y in supported:cats[r["kind"]].append((i,r,y))
    attr={}
    for category,items in cats.items():
        sub=[r for i,r,y in items];ys=[y for i,r,y in items]
        certificate=norm_separation_certificate(sub,theta0,F(4),ys)
        attr[category]=dict(support=len(items),lambda_mass=float(sum(ys,F(0))),lambda_mass_exact=str(sum(ys,F(0))),
            L=float(F(certificate["L_exact"])),L_exact=certificate["L_exact"],isolated_category_norm_certificate=certificate)
    conservative=lambda r:("lipschitz" in r["kind"] or r["kind"] in ("terminal_interval_upper","terminal_vs_continuation","terminal_vs_stop","terminal_vs_opposite"))
    exact_items=[x for x in supported if not conservative(x[1])]
    conseq=norm_separation_certificate([r for i,r,y in exact_items],theta0,F(4),[y for i,r,y in exact_items])
    support_records=[dict(index=i,kind=r["kind"],tag=r["tag"],selected=r["selected"],competitor=r.get("competitor"),
        multiplier_exact=str(y),center_shortfall_exact=str(r["rhs"]-dot(r["coeff"],theta0)),conservative=conservative(r)) for i,r,y in supported]
    save(out/"CERTIFICATE_SUPPORT_PRIVATE.json",support_records)
    attribution=dict(total_constraints=len(enc),positive_multiplier_support=len(supported),categories=attr,
        non_envelope_subset_original_weights_certificate=conseq,
        warning="A failed subset certificate is not feasibility. Positive lambda support does not alone establish unique causal responsibility; rows may cancel across categories.")
    save(out/"CERTIFICATE_ATTRIBUTION.json",attribution)
    del enc

    # Fixed margin within unchanged radius via a BOX relaxation of the BALL.
    margin=F(1,1<<20);b0=theta0[-49:]
    start=time.process_time()
    fixed=linprog(np.r_[np.zeros(49),1.],A_ub=np.c_[-signed,-np.ones(len(signed))],
        b_ub=-np.full(len(signed),float(margin)),
        bounds=[(float(x-4),float(x+4)) for x in b0]+[(0,None)],method="highs")
    fixedrec=dict(success=bool(fixed.success),status=int(fixed.status),message=fixed.message,
        cpu_seconds=time.process_time()-start,phase1_slack=float(fixed.fun) if fixed.fun is not None else None,
        scope="Only mandatory terminal necessary signs; coordinate box is an outer approximation to the unchanged radius4 ball.")
    if fixed.x is not None:
        np.savez_compressed(out/"TERMINAL_FIXED_MARGIN_LP.npz",belief=fixed.x[:49],slack=fixed.x[49],
            marginals=fixed.ineqlin.marginals,center=b0)
        exact_slack=[sum((F(float(a))*F(float(b)) for a,b in zip(row,fixed.x[:49])),F(0))-margin for row in signed]
        norm=check_norm(fixed.x[:49],b0,F(4))
        fixedrec.update(exact_minimum_slack=str(min(exact_slack)),exact_margin_passed=min(exact_slack)>=0,
            exact_norm=norm,certified_ball_feasible=min(exact_slack)>=0 and norm["passed"])
        if fixed.fun>1e-9:
            rows=[dict(coeff={i:F(float(x)) for i,x in enumerate(row) if x},rhs=margin) for row in signed]
            fc=norm_separation_certificate(rows,b0,F(4),np.maximum(0.,-fixed.ineqlin.marginals))
            fixedrec["exact_ball_separation"]=fc
    save(out/"TERMINAL_FIXED_MARGIN_RESULT.json",fixedrec)

    # Scale-invariant strict separation. t is free so dual lambda must sum to1.
    start=time.process_time()
    strict=linprog(np.r_[np.zeros(49),-1.],A_ub=np.c_[-signed,np.ones(len(signed))],
        b_ub=np.zeros(len(signed)),bounds=[(-1,1)]*49+[(None,None)],method="highs")
    sr=dict(success=bool(strict.success),status=int(strict.status),message=strict.message,
        cpu_seconds=time.process_time()-start,normalized_maximum_margin=float(strict.x[49]) if strict.x is not None else None,
        scope="No radius or uniform positive margin restriction: strict real-affine separability of frozen binary64 hidden features. Does not itself qualify a deployable candidate.")
    if strict.x is not None:
        np.savez_compressed(out/"TERMINAL_STRICT_SEPARATION_LP.npz",belief=strict.x[:49],t=strict.x[49],
            marginals=strict.ineqlin.marginals)
        vals=[sum((F(float(a))*F(float(b)) for a,b in zip(row,strict.x[:49])),F(0)) for row in signed]
        sr["exact_witness_minimum"]=str(min(vals));sr["certified_strict_separator"]=min(vals)>0
        ls=np.maximum(0.,-strict.ineqlin.marginals);indices=np.flatnonzero(ls>0).tolist()
        sr["floating_dual_positive_support"]=len(indices)
        if not sr["certified_strict_separator"] and indices:
            matrix=[[F(float(signed[j,i])) for j in indices] for i in range(49)]+[[F(1)]*len(indices)]
            target=[F(0)]*49+[F(1)]
            rstart=time.process_time();solution,info=solve_exact(matrix,target)
            sr["rational_reconstruction_cpu_seconds"]=time.process_time()-rstart
            sr["rational_reconstruction"]=info
            ok=solution is not None and all(x>=0 for x in solution) and sum(solution,F(0))==1
            sr["certified_no_strict_linear_separator"]=ok
            if solution is not None:
                # Exact row balance follows solve_exact; check independently again.
                balance=[sum((F(float(signed[j,i]))*v for j,v in zip(indices,solution)),F(0)) for i in range(49)]
                assert balance==[F(0)]*49
                save(out/"EXACT_GORDAN_CERTIFICATE.json",dict(indices=indices,multipliers=[str(v) for v in solution],
                    lambda_nonnegative=all(x>=0 for x in solution),sum_exact=str(sum(solution,F(0))),
                    balance_exact=[str(x) for x in balance],certified=ok,
                    hidden_matrix_sha256=sha(out/"MANDATORY_TERMINAL_SIGNED_H.npy")))
    save(out/"TERMINAL_STRICT_SEPARATION_RESULT.json",sr)

    # Old-world quotient kernel from archived original input words (not Mac recomputation).
    data=worlds[0];arr=np.load(ROOT/"private/mac_qualification/private/old_raw_collision/RAW_INPUTS_AND_HIDDEN.npz")
    raw=arr["raw85"];oldrawgroups={}
    for i,x in enumerate(raw):oldrawgroups.setdefault(key(np.delete(x,3),data["masks"][i]),[]).append(i)
    ids=list(oldrawgroups.values());classmap={j:g for g,ss in enumerate(ids) for j in ss};qresults={};differences=[]
    for name,rawlaw in data["raw_laws"].items():
        law=prepare_law(rawlaw,data["states"],data["masks"],{})
        nreward=nprob=nfee=nformula=0;maxp=maxf=F(0);pairs=0;legalrows=0
        for gi,members in enumerate(ids):
            first=members[0]
            for j in members[1:]:
                pairs+=1
                for a,legal in enumerate(data["masks"][j]):
                    if not legal:continue
                    legalrows+=1
                    if a in (0,4,5):
                        if law["rewards"][j][a]!=law["rewards"][first][a]:
                            nreward+=1;differences.append(dict(law=name,group=gi,a=a,pair=[first,j],type="terminal_reward",
                                delta=str(law["rewards"][j][a]-law["rewards"][first][a])))
                        continue
                    def aggregate(si):
                        dist=collections.defaultdict(F);fee=F(0)
                        for p,ch,c in law["edges"][si][a]:dist[classmap[ch]]+=p;fee+=p*c
                        tick=data["states"][si]["tick"];pub=data["public"]
                        formula=F(float(pub["latency_price"]))*F(float(pub["duration"][tick]))
                        if a==2:formula+=F(float(pub["read_price"][tick]))
                        if a==3:formula+=F(float(pub["repair_price"]))
                        return dict(dist),fee,formula
                    dp,fp,cp=aggregate(first);dq,fq,cq=aggregate(j)
                    pd=max((abs(dp.get(k,F(0))-dq.get(k,F(0))) for k in set(dp)|set(dq)),default=F(0))
                    fd=abs(fp-fq)
                    if pd:nprob+=1;maxp=max(maxp,pd)
                    if fd:nfee+=1;maxf=max(maxf,fd)
                    if cp!=cq:nformula+=1
                    if pd or fd or cp!=cq:
                        differences.append(dict(law=name,group=gi,a=a,pair=[first,j],type="continuation",
                            probability_max_difference=str(pd),stored_expected_fee_difference=str(fq-fp),
                            exact_direct_formula_difference=str(cq-cp)))
        qresults[name]=dict(compared_member_pairs=pairs,compared_legal_action_rows=legalrows,
            unequal_terminal_rewards=nreward,unequal_aggregate_successor_class_probabilities=nprob,
            unequal_stored_expected_fees=nfee,unequal_direct_exact_formula_fees=nformula,
            maximum_probability_difference_exact=str(maxp),maximum_probability_difference=float(maxp),
            maximum_stored_fee_difference_exact=str(maxf),maximum_stored_fee_difference=float(maxf),
            exact_direct_formula_quotient_kernel_pass=nreward==nprob==nformula==0,
            original_binary64_stored_fee_kernel_exact_pass=nreward==nprob==nfee==0)
    quotient=dict(states=len(raw),raw84_mask_groups=len(ids),laws=qresults,
        source_tick_inference="Only these finite old-world quotient rows are audited; parent-policy Q differences alone do not show missing state information.",
        fees="Original graph computes float(after.charges-before.charges). Direct exact formula is Fraction(latency_price)*Fraction(duration[tick])+appropriate READ/REPAIR price, avoiding cumulative-charge subtraction.",
        original_raw_words_sha256=sha(ROOT/"private/mac_qualification/private/old_raw_collision/RAW_INPUTS_AND_HIDDEN.npz"))
    save(out/"OLD_QUOTIENT_KERNEL_SUMMARY.json",quotient);save(out/"OLD_QUOTIENT_KERNEL_DIFFERENCES_PRIVATE.json",differences)
    final=dict(schema="joint196-diagnostics-result-v1",collision=collision,terminal_fixed_margin=fixedrec,
        terminal_strict_separation=sr,certificate_positive_support=len(supported),
        old_quotient=quotient,source_sha256=sha(__file__),protocol_sha256=sha(ROOT/"DIAGNOSTIC_FROZEN.json"),
        representation_calls=len(X),candidate_forward_calls=0,new_seed_draws=0,new_worlds=0,test_worlds_read=0,
        total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall)
    save(out/"RESULT.json",final)
    print(json.dumps(final,sort_keys=True),flush=True)
if __name__=="__main__":main()

