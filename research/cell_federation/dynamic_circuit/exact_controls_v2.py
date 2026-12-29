#!/usr/bin/env python3
"""Four finite exact-rational controls for the conditional circuit theorems."""
import argparse,hashlib,json,os,sys,time,traceback
from fractions import Fraction as Q
from pathlib import Path

def encode(x):
    if isinstance(x,Q): return {"numerator":x.numerator,"denominator":x.denominator}
    if isinstance(x,dict): return {str(k):encode(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [encode(v) for v in x]
    return x

def main():
    if sys.flags.optimize != 0:
        raise RuntimeError("Python assertion optimization must be disabled")
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    if not args.out.is_absolute(): raise ValueError("absolute fresh output root required")
    args.out.mkdir()
    started=time.monotonic_ns(); cpu=time.process_time_ns()
    source=Path(__file__).read_bytes()
    sequence=0; done=[]; transitions=blocks=switches=birth_checks=0
    journal=(args.out/"ORIGINAL.jsonl").open("xb")
    def event(kind,value):
        nonlocal sequence
        record={"sequence":sequence,"elapsed_wall_ns":time.monotonic_ns()-started,
                "kind":kind,"actual":encode(value)}
        journal.write((json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode())
        journal.flush();os.fsync(journal.fileno());sequence+=1
    def saved(name,value):
        with (args.out/name).open("x") as f:
            json.dump(encode(value),f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
    saved("START.json",{"source_sha256":hashlib.sha256(source).hexdigest(),
        "argv":sys.argv,"python":sys.version,"python_optimize":sys.flags.optimize,"pid":os.getpid(),"controls":["D01","D02","D03","D04"],
        "fixed_dynamic_transitions":32,"fixed_blocks":8,"fixed_switch_steps":8,
        "fixed_birth_grid_points":5,"model_calls":0,"rust_or_hia_calls":0,"production_adoptions":0,
        "scope":"exact rational finite controls of stated mathematical formulas; not a deployed adaptive model"})
    error=None
    try:
        k=Q(111,128); eps=Q(197,4*2**24); H=D=2; P=0; B=H+D; tau=Q(1,16)
        r0=eps/(1-k)
        delta=(tau-r0)/((B+P)/(1-k)+B/(1-k)**2)
        radius=lambda d:(eps+(B+P)*d)/(1-k)+B*d/(1-k)**2
        assert r0==Q(197,17*2**19) and delta==Q(9466603,38923141120)
        assert radius(delta)==tau and radius(delta+Q(1,10**12))>tau
        event("D01_exact_budget",{"fixed_tube":r0,"delta_max":delta,"radius_at_budget":radius(delta)})
        done.append("D01")
        k=Q(1,2); H=2; D=2; P=1; B=4; eps=Q(0); delta=Q(1,256)
        C=eps+(B+P)*delta; b=B*delta/(1-k); R=(C+b)/(1-k)
        assert R==Q(13,128)
        def context(s):
            q=Q(min(32,max(0,s)),128)
            return Q(1,4)+q,Q(3,4)-q
        def fixed(s):
            c0,c1=context(s)
            return (c0+k*c1)/(1+k),(c1+k*c0)/(1+k)
        def mapping(s,x):
            c0,c1=context(s)
            return k*x[1]+(1-k)*c0,k*x[0]+(1-k)*c1
        history={s:(Q(0),Q(0)) for s in range(-D,1)}
        envelope=lambda a:max(abs(history[s][i]-fixed(a)[i])
                             for s in range(a-D,a+1) for i in range(2))
        E0=prior=envelope(0)
        assert E0==Q(7,12)
        for t in range(32):
            i=t%2; sigma=t-1; taus=(t-2,t-1)
            stale=(history[taus[0]][0],history[taus[1]][1])
            assert 0<=t-sigma<=P and all(0<=t-s<=D for s in taus)
            assert mapping(sigma,fixed(sigma))==fixed(sigma)
            nxt=list(history[t]);nxt[i]=mapping(sigma,stale)[i]
            assert all(0<=z<=1 for z in nxt)
            history[t+1]=tuple(nxt);transitions+=1
            event("D02_transition",{"t":t,"coordinate":i,"parameter_version":sigma,
                "input_state_times":taus,"before":history[t],"after":history[t+1]})
            if (t+1)%B==0:
                a=t+1; current=envelope(a); bound=R+k*max(prior-R,Q(0))
                uniform=R+k**(a//B)*max(E0-R,Q(0))
                assert current<=bound and current<=uniform
                event("D02_block",{"endpoint":a,"envelope":current,
                    "previous_envelope":prior,"one_block_bound":bound,"initial_bound":uniform,"radius":R})
                prior=current;blocks+=1
        assert all({t%2,(t+1)%2}=={0,1} for t in range(31))
        done.append("D02")
        A0=((Q(0),Q(2)),(Q(0),Q(0)))
        A1=((Q(0),Q(0)),(Q(2),Q(0)))
        mul=lambda A,B:tuple(tuple(sum(A[i][j]*B[j][l] for j in range(2))
                                  for l in range(2)) for i in range(2))
        zero=((Q(0),Q(0)),(Q(0),Q(0)))
        assert mul(A0,A0)==zero and mul(A1,A1)==zero
        assert mul(A1,A0)==((Q(0),Q(0)),(Q(0),Q(4)))
        clip=lambda x:max(Q(-1),min(Q(1),x))
        def switched(which,x):
            return (clip(2*x[1]),Q(0)) if which==0 else (Q(0),clip(2*x[0]))
        x=(Q(0),Q(1,10));trajectory=[x]
        for t in range(8):
            x=switched(t%2,x);trajectory.append(x);switches+=1
            event("D03_switch",{"transition":t,"map":t%2,"state":x})
        assert trajectory[5]==trajectory[7]==(Q(1),Q(0))
        assert trajectory[6]==trajectory[8]==(Q(0),Q(1))
        for which in (0,1):
            assert switched(which,switched(which,(Q(1,3),Q(-2,5))))==(Q(0),Q(0))
        event("D03_matrix_identity",{"A0_squared":mul(A0,A0),"A1_squared":mul(A1,A1),
                                   "A1_A0":mul(A1,A0)})
        done.append("D03")
        A=((Q(1,4),Q(1,8)),(Q(1,8),Q(1,4)))
        w=(Q(1),Q(1));k=Q(3,4);incoming=(Q(1,4),Q(1,8));r=Q(1,4);u=Q(1)
        outgoing=(Q(1,4),Q(1,8));old_gain=tuple(sum(row) for row in A)
        slack=tuple(k-g for g in old_gain)
        L=sum(incoming)/(k-r)
        assert slack==(Q(3,8),Q(3,8)) and L==Q(3,4)
        for alpha in (Q(0),Q(1,4),Q(1,2),Q(3,4),Q(1)):
            gain=tuple(old_gain[i]+alpha*outgoing[i]*u for i in range(2))+(sum(incoming)+r*u,)
            assert all(g<=k for g in gain) and all(g<=1 for g in gain)
            event("D04_birth_gain",{"alpha":alpha,"weighted_row_gains":gain,"target":k})
            birth_checks+=1
        denied=(Q(3,5),Q(0)); U=min(slack[i]/denied[i] for i in range(2) if denied[i]>0)
        assert U==Q(5,8) and L>U
        positive_interval=lambda low,high: high>0 and low<=high
        assert not positive_interval(Q(0),Q(0))
        event("D04_denied_intervals",{"positive_incoming_lower":L,"outgoing_upper":U,
                                     "zero_incoming_zero_slack_admissible":False,
                                     "denial_does_not_claim_all_denied_matrices_unstable":True})
        done.append("D04")
        assert (transitions,blocks,switches,birth_checks)==(32,8,8,5)
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:event("failed",error)
        except BaseException as secondary:
            print("original control failed: "+repr(exc)+"; journal failure: "+repr(secondary),file=sys.stderr)
    finally:
        journal.close()
    raw=(args.out/"ORIGINAL.jsonl").read_bytes()
    result={"accepted":error is None,"completed_controls":done,"error":error,
        "dynamic_transitions":transitions,"dynamic_blocks":blocks,"switch_steps":switches,
        "birth_grid_points":birth_checks,"journal_records":sequence,"journal_bytes":len(raw),
        "journal_sha256":hashlib.sha256(raw).hexdigest(),
        "source_sha256":hashlib.sha256(source).hexdigest(),
        "own_arithmetic_and_evidence_wall_ns":time.monotonic_ns()-started,
        "own_process_cpu_ns":time.process_time_ns()-cpu,
        "cost_excludes_interpreter_start_and_exit":True,"final_receipt_io_excluded":True,
        "model_calls":0,"provider_calls":0,"rust_or_hia_calls":0,"production_adoptions":0}
    saved("FINISH.json",result)
    print(json.dumps(result,sort_keys=True))
    if error:raise SystemExit(1)
if __name__=="__main__":main()
