"""One finite-design safe-set Q147 repair with fixed certified Belief.
No new world or seed. Full original Actor, all legal original graph actions.
"""
from pathlib import Path
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
import copy,datetime,gzip,hashlib,json,sys,time,io
from fractions import Fraction as F
import numpy as np
from scipy.optimize import linprog,minimize,LinearConstraint
from joint196_exact_compiler import encode_rows,check_linear,check_norm
from joint196_outer_compiler import sqrt_upper
from safeset_q147_compiler import compile_safe_witness,norm_separation_squared
ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/"private/source"
sys.path.insert(0,str(SOURCE/"vendor"))
from original import load_context
from fixed_value_core import prepare_law,evaluate
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def save(p,x,zipped=False):
    p.parent.mkdir(parents=True,exist_ok=True);b=canonical(x)+b"\n"
    if zipped:
        with p.open("xb") as f:
            with gzip.GzipFile(filename="",fileobj=f,mode="wb",mtime=0) as z:z.write(b)
    else:
        with p.open("xb") as f:f.write(b)
def action_q(law,values,i,a):
    if a in (0,4,5):return law["rewards"][i][a]
    return sum((p*(values[ch]-fee) for p,ch,fee in law["edges"][i][a]),F(0))
def head(m):return np.c_[m["network"]["w2"],m["network"]["b2"]].ravel()
def main():
    cpu=time.process_time();wall=time.perf_counter()
    out=ROOT/"safeset_q147_v1";out.mkdir(exist_ok=False)
    protocol=json.loads((ROOT/"SAFESET_Q147_PROTOCOL_FROZEN.json").read_text())
    assert sha(__file__)==protocol["runner_sha256"]
    for path,pin in protocol["input_and_code_pins"].items():assert sha(ROOT/path)==pin
    save(out/"STARTED.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),protocol_sha256=sha(ROOT/"SAFESET_Q147_PROTOCOL_FROZEN.json"),
         candidate_forward_calls=0,new_seed_draws=0,new_worlds=0,test_worlds_read=0))
    parent_path=SOURCE/"private/fit_53_A.json.gz";parent=json.loads(gzip.decompress(parent_path.read_bytes()))
    theta0=head(parent);q0=theta0[:147];b0=theta0[147:]
    b=np.load(io.BytesIO((ROOT/"singleton_safe_signs_v1/SIGN_WITNESS_ONLY.npy").read_bytes()),allow_pickle=False)
    delta_b2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(b,b0)),F(0))
    r2=F(protocol["head_radius"])**2-delta_b2
    assert r2>0
    hybrid=copy.deepcopy(parent);w1=np.asarray(hybrid["network"]["w1"],float);w1[:,3]=0.
    hybrid["network"]["w1"]=w1.tolist();hybrid["network"]["w2"][3]=b[:48].tolist();hybrid["network"]["b2"][3]=float(b[48])
    save(out/"FIXED_BELIEF_HYBRID_BEFORE_FORWARD.json.gz",hybrid,True)
    save(out/"FIXED_BELIEF_FREEZE_RECEIPT.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
         gzip_sha256=sha(out/"FIXED_BELIEF_HYBRID_BEFORE_FORWARD.json.gz"),belief_witness_sha256=sha(ROOT/"singleton_safe_signs_v1/SIGN_WITNESS_ONLY.npy"),
         belief_delta_squared_exact=str(delta_b2),remaining_q_squared_radius_exact=str(r2),
         parent_sha256=sha(parent_path),fixed_w1_charge_column_exact_zero=True,
         scope="Calibration carrier with unchanged parent Q. Not admitted as a safe model."))
    pins=json.loads((SOURCE/"original_sources/ORIGINAL_SOURCE_PINS.json").read_text())
    pins={k:{q:v[q] for q in ("bytes","sha256")} for k,v in pins.items()}
    ctx,Actor,*_=load_context(np,SOURCE/"original_sources",pins,{})
    original=Actor(parent);carrier=Actor(hybrid)
    cached=np.load(io.BytesIO((ROOT/"diagnostics_v1/DESIGN_REPRESENTATIONS.npz").read_bytes()),allow_pickle=False)
    H=cached["hidden49"];cached_masks=cached["masks"]
    meta=json.loads((ROOT/"diagnostics_v1/STATE_METADATA.json").read_text())
    groups=json.loads((ROOT/"results/design33/REPRESENTATION_GROUPS.json").read_text())["groups"]
    receipt=json.loads((ROOT/"results/design33/PRE_SOLVER_RECEIPT.json").read_text())
    count={};worlds=[];all_hybrid_q=[];all_parent_q=[];all_parent_a=[];all_safe=[];all_masks=[];offset=0
    parent_calls=carrier_calls=representation_calls=0
    for wi,entry in enumerate(receipt["inputs"]):
        path=ROOT/"private/worlds"/f"{entry['phase']}_{entry['index']:02d}_inputs.json.gz";assert sha(path)==entry["sha256"]
        d=json.loads(gzip.decompress(path.read_bytes()));states=d["states"];masks=d["masks"]
        pp=[];hp=[]
        for si,state in enumerate(states):
            pr=original.predict(d["public"],state);parent_calls+=1;pp.append(pr)
            cr=carrier.predict(d["public"],state);carrier_calls+=1;hp.append(cr)
            mass,bank,pub=carrier.represent(d["public"],state);representation_calls+=1
            actual_h=np.r_[np.tanh(carrier.network["w1"]@np.r_[pub,mass,bank]+carrier.network["b1"]),1.]
            assert np.array_equal(actual_h.view(np.uint64),H[offset+si].view(np.uint64))
            assert np.array_equal(cached_masks[offset+si],masks[si])
        pq=np.asarray([p["q"] for p in pp]);hq=np.asarray([p["q"] for p in hp]);assert np.isfinite(pq).all() and np.isfinite(hq).all()
        pa=np.where(masks,pq,-np.inf).argmax(1).astype(int).tolist()
        for si,a in enumerate(pa):
            assert a==meta[offset+si]["parent_action"] and meta[offset+si]["world"]==wi and meta[offset+si]["state"]==si
        laws={};base={};Q={}
        for name,raw in d["raw_laws"].items():
            law=prepare_law(raw,states,masks,count);laws[name]=law
            values=evaluate(law,pa,count,10000,10000000);base[name]=values
            Q[name]=[[action_q(law,values,i,a) if masks[i][a] else None for a in range(6)] for i in range(len(states))]
        safe=[]
        for si in range(len(states)):
            ss={a for a in range(6) if masks[si][a]}
            for name in laws:ss&={a for a in ss if Q[name][si][a]>=base[name][si]}
            assert ss==set(meta[offset+si]["safe"]);safe.append(ss)
        worlds.append(dict(entry=entry,data=d,parent_q=pq,parent_actions=pa,hybrid_q=hq,laws=laws,base=base,safe=safe,offset=offset))
        all_hybrid_q.extend(hq);all_parent_q.extend(pq);all_parent_a.extend(pa);all_safe.extend(safe);all_masks.extend(masks)
        offset+=len(states)
        print(json.dumps(dict(prepared=entry["phase"],world=entry["index"],states=len(states))),flush=True)
    HQ=np.asarray(all_hybrid_q);PQ=np.asarray(all_parent_q);assert offset==len(H)
    np.savez_compressed(out/"FROZEN_FULL_CALIBRATION_FORWARD.npz",parent_q=PQ,hybrid_q=HQ,parent_actions=all_parent_a)
    group_members={}
    for i,m in enumerate(meta):group_members.setdefault(m["old_group"],[]).append(i)
    rows=[];choices=[];witness_by_state={};joint_safe_by_state={};constant_bad=[]
    for group in groups:
        gi=group["group"];ids=group_members[gi];first=ids[0]
        for j in ids:
            assert np.array_equal(HQ[j].view(np.uint64),HQ[first].view(np.uint64))
            assert np.array_equal(H[j].view(np.uint64),H[first].view(np.uint64))
        safe=set.intersection(*(all_safe[j] for j in ids));assert safe==set(group["joint_safe"])
        witness,new_rows=compile_safe_witness(H[first],safe,all_masks[first],HQ[first],
                                            strict_margin=F(protocol["strict_score_margin"]),tag=gi)
        rows+=new_rows
        choices.append(dict(group=gi,members=ids,safe=sorted(safe),witness=witness,hybrid_scores=HQ[first].tolist()))
        for j in ids:witness_by_state[j]=witness;joint_safe_by_state[j]=safe
    for i,row in enumerate(rows):
        if not row["coeff"] and row["rhs"]>0:constant_bad.append(dict(index=i,tag=row["tag"],witness=row["witness"],unsafe=row["unsafe"],rhs_exact=str(row["rhs"])))
    save(out/"SAFE_WITNESS_CHOICES_PRIVATE.json",choices)
    save(out/"COMPILED_SAFESET_CONSTRAINTS.json.gz",encode_rows(rows),True)
    save(out/"PRE_SOLVER_RECEIPT.json",dict(states=len(H),groups=len(groups),constraints=len(rows),
        variable_constraints=sum(bool(row["coeff"]) for row in rows),constant_failures=len(constant_bad),
        belief_delta_squared_exact=str(delta_b2),remaining_q_squared_radius_exact=str(r2),head_radius=protocol["head_radius"],
        baseline_forward_calls=parent_calls,fixed_belief_forward_calls=carrier_calls,separate_representation_calls=representation_calls,
        calibration_forward_sha256=sha(out/"FROZEN_FULL_CALIBRATION_FORWARD.npz")))
    def finish(status,details=None):
        result=dict(schema="safeset-q147-fixed-belief-result-v1",status=status,details=details,
            states=len(H),worlds=len(worlds),groups=len(groups),constraints=len(rows),
            baseline_forward_calls=parent_calls,fixed_belief_forward_calls=carrier_calls,separate_representation_calls=representation_calls,
            new_seed_draws=0,new_worlds=0,test_worlds_read=0,no_neural_backpropagation=True,
            source_parent_unchanged=sha(parent_path)==protocol["parent_sha256"],
            total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.perf_counter()-wall)
        save(out/"RESULT.json",result);print(json.dumps(result));return result
    if constant_bad:
        save(out/"CONSTANT_FAILURES_PRIVATE.json",constant_bad)
        finish("fixed_terminal_comparison_failed",dict(failures=len(constant_bad),scope="Frozen witness choice/Belief/margin only; another safe witness is not ruled out."));return
    variable=[row for row in rows if row["coeff"]];C=np.zeros((len(variable),147));rhs=[]
    robust=F(protocol["solver_robustness_margin"])
    for i,row in enumerate(variable):
        for j,v in row["coeff"].items():C[i,j]=float(v)
        value=row["rhs"]+robust;f=float(value)
        if F(f)<value:f=np.nextafter(f,np.inf)
        rhs.append(f)
    rhs=np.asarray(rhs)
    rad=sqrt_upper(r2)
    bounds=[]
    for x in q0:
        low=F(float(x))-rad;high=F(float(x))+rad;l=float(low);u=float(high)
        if F(l)>low:l=np.nextafter(l,-np.inf)
        if F(u)<high:u=np.nextafter(u,np.inf)
        bounds.append((l,u))
    start=time.process_time()
    lp=linprog(np.r_[np.zeros(147),1.],A_ub=np.c_[-C,-np.ones(len(C))],b_ub=-rhs,
               bounds=bounds+[(0,None)],method="highs")
    lr=dict(success=bool(lp.success),status=int(lp.status),message=lp.message,cpu_seconds=time.process_time()-start,
            phase1_slack=float(lp.fun) if lp.fun is not None else None)
    if lp.x is not None:
        np.savez_compressed(out/"PHASE1_OUTPUT.npz",theta=lp.x[:147],slack=lp.x[147],marginals=lp.ineqlin.marginals)
        if lp.fun>5e-8:
            lam=np.maximum(0.,-lp.ineqlin.marginals);np.save(out/"INFEASIBILITY_MULTIPLIERS.npy",lam)
            lr["exact_norm_certificate"]=norm_separation_squared(variable,q0,r2,lam)
    save(out/"PHASE1_SOLVER.json",lr)
    if not lp.success or lp.fun>5e-8:finish("phase1_infeasible_or_failed",lr);return
    start=time.process_time()
    opt=minimize(lambda x:.5*float((x-q0)@(x-q0)),lp.x[:147],jac=lambda x:x-q0,
                 constraints=[LinearConstraint(C,rhs,np.inf)],method="SLSQP",
                 options=dict(maxiter=200,ftol=1e-12,disp=False))
    q=opt.x;exact_constraints=check_linear(q,rows)
    qnorm2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(q,q0)),F(0))
    nr=dict(q_squared_exact=str(qnorm2),belief_squared_exact=str(delta_b2),joint_squared_exact=str(qnorm2+delta_b2),
            radius_squared_exact=str(F(protocol["head_radius"])**2),passed=qnorm2<=r2)
    qr=dict(success=bool(opt.success),status=int(opt.status),message=opt.message,iterations=int(opt.nit),
            objective=float(opt.fun),cpu_seconds=time.process_time()-start,numerical_minimum_tightened_slack=float(np.min(C@q-rhs)),
            exact_constraints=exact_constraints,exact_joint_norm=nr)
    np.savez_compressed(out/"QP_OUTPUT.npz",theta=q,center=q0,belief=b,parent_belief=b0)
    save(out/"QP_SOLVER.json",qr)
    if not opt.success or not exact_constraints["passed"] or not nr["passed"]:
        finish("qp_or_exact_primal_check_failed",qr);return
    candidate=copy.deepcopy(hybrid);qt=q.reshape(3,49)
    for j in range(3):candidate["network"]["w2"][j]=qt[j,:48].tolist();candidate["network"]["b2"][j]=float(qt[j,48])
    cp=out/"PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz";save(cp,candidate,True)
    save(out/"CANDIDATE_FREEZE_BEFORE_REPLAY.json",dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
         gzip_sha256=sha(cp),canonical_sha256=hashlib.sha256(canonical(candidate)).hexdigest(),
         parent_sha256=sha(parent_path),head_delta_squared_exact=str(qnorm2+delta_b2),
         belief_witness_sha256=sha(ROOT/"singleton_safe_signs_v1/SIGN_WITNESS_ONLY.npy"),
         scope="Design candidate only; no original32test/new holdout authorized."))
    actor=Actor(candidate);candidate_calls=0;summary=[];all_safe_ok=True;all_fixed=True
    for w in worlds:
        e=w["entry"];d=w["data"];offset=w["offset"]
        pred=[actor.predict(d["public"],s) for s in d["states"]];candidate_calls+=len(pred)
        cq=np.asarray([p["q"] for p in pred]);assert np.isfinite(cq).all()
        ca=np.where(d["masks"],cq,-np.inf).argmax(1).astype(int).tolist()
        flags=[a in joint_safe_by_state[offset+i] for i,a in enumerate(ca)]
        fixed=np.array_equal(cq[:,4:].view(np.uint64),w["hybrid_q"][:,4:].view(np.uint64))
        all_safe_ok &= all(flags);all_fixed &= fixed
        arrays=dict(parent_q=w["parent_q"],hybrid_q=w["hybrid_q"],candidate_q=cq,parent_actions=w["parent_actions"],
            candidate_actions=ca,witness_actions=[witness_by_state[offset+i] for i in range(len(ca))],actual_safe=flags)
        laws={};exact={}
        for name,law in w["laws"].items():
            v=evaluate(law,ca,count,10000,10000000);base=w["base"][name];delta=[x-y for x,y in zip(v,base)]
            laws[name]=dict(root_delta_exact=str(delta[d["root"]]),root_delta=float(delta[d["root"]]),
                negative_states=sum(x<0 for x in delta),positive_states=sum(x>0 for x in delta),
                minimum_delta=float(min(delta)),maximum_delta=float(max(delta)))
            arrays[name+"_parent_values"]=np.asarray(list(map(float,base)))
            arrays[name+"_candidate_values"]=np.asarray(list(map(float,v)))
            exact[name]=dict(parent_values=[str(x) for x in base],candidate_values=[str(x) for x in v],deltas=[str(x) for x in delta])
        stem=f"{e['phase']}_{e['index']:02d}"
        np.savez_compressed(out/(stem+"_full_replay.npz"),**arrays)
        save(out/(stem+"_exact_values.json.gz"),exact,True)
        summary.append(dict(phase=e["phase"],world=e["index"],states=len(ca),laws=laws,
            actual_actions_all_safe=all(flags),frozen_terminal_scores_bitwise_equal=fixed,
            changed_from_parent=int(np.count_nonzero(np.asarray(ca)!=w["parent_actions"])),
            actual_differs_from_witness=sum(a!=witness_by_state[offset+i] for i,a in enumerate(ca))))
    passed=all_safe_ok and all_fixed and all(v["negative_states"]==0 for w in summary for v in w["laws"].values())
    finish("design_safe_set_certificate_passed" if passed else "full_forward_or_value_gate_failed",
        dict(candidate_sha256=sha(cp),solver=qr,all_actual_actions_safe=all_safe_ok,
             all_terminal_scores_bitwise_fixed=all_fixed,candidate_forward_calls=candidate_calls,worlds=summary,
             head_delta_norm=float(qnorm2+delta_b2)**.5,value_counter=count,
             scope="Complete fixed design DAGs and both laws only. No generalization or live NDU claim."))
if __name__=="__main__":main()

