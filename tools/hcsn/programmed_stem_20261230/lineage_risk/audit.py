"""Offline falsification tests and exact finite-horizon count of null crossing paths."""
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys
sys.dont_write_bytecode=True
from lineage import (Contract, Lineage, Evidence, Receipt, STAKES, REFUSE,
                     ASSUMPTIONS, S, check)

SIM=Contract("controlled changes","trusted-oracle",mode="synthetic")


def trial(n=1,contract=SIM):
    x=Lineage("root",contract)
    for i in range(n):
        x.register(i,"root","w"+str(i+1))
    return x


def pair(x,g,index):
    case=f"{g}-{index}"
    x.issue(x.clock+1,g,case,"old","new")
    return case


def submit(x,case,labels=("new",)):
    t=x.issued[case]
    x.receive(Receipt(t.generation,x.clock+1,case,"r-"+case,
                      x.contract.validator,x.contract.mode,labels))


def fill(x,g,n,labels=("new",)):
    for i in range(n):
        submit(x,pair(x,g,i),labels)


def ready(x,g):
    return x.status(g)["may_record_promotion"]


def ascending():
    x=trial(2)
    fill(x,1,124)
    check(not ready(x,1),"early")
    stamp=x.anchor()
    submit(x,pair(x,1,124))
    check(ready(x,1) and not x.status(1)["may_qualify"],"simulation")
    x.promote(x.clock+1,1)
    check(x.working_head=="w1" and x.qualified_head=="root" and
          x.status(2)["stage"]=="superseded","parallel arbitration")
    g=x.register(x.clock+1,"w1","w3")
    fill(x,g,161)
    check(ready(x,g),"later budget")
    x.promote(x.clock+1,g)
    check(x.working_head=="w3","child")
    prior=x.allocated()
    y=Lineage.restore("root",SIM,x.dump(),x.anchor())
    check(y.working_head=="w3" and x.status(g)==y.status(g),"restore")
    try:
        Lineage.restore("root",SIM,x.dump(),stamp)
    except ValueError:
        pass
    else:
        raise AssertionError("accepted stale anchor")
    y.retract(y.clock+1,"1-0")
    check(y.working_head=="root" and y.status(g)["stage"]=="invalid_ancestor"
          and y.allocated()==prior,"rollback")
    next_g=y.register(y.clock+1,"root","retry")
    y.withdraw(y.clock+1,next_g)
    check(next_g==4 and y.allocated()==SIM.family*F(4,5),"budget reset")
    rebuilt=Lineage.restore("root",SIM,y.dump(),y.anchor())
    check(rebuilt.working_head=="root" and y.status(g)==rebuilt.status(g),"revocation replay")
    return dict(working_heads=["root","w1","w3",y.working_head],qualification_head=y.qualified_head,
                sibling=y.status(2)["stage"],generation_1=y.status(1)["stage"],
                generation_3=y.status(g)["stage"],events=len(y.events),
                generation_4_budget=str(y.branches[4].process.budget),
                consumed_after_withdrawal=str(y.allocated()),journal_replayed=True,
                stale_anchor_rejected=True)


def errors():
    x=trial(2)
    refused=[]
    def invalid(fn,label,*args):
        owner=getattr(fn,"__self__",x)
        stamp=owner.anchor()
        try:
            fn(*args)
        except ValueError:
            check(owner.anchor()==stamp,"mutation on invalid input")
            refused.append(label)
        else:
            raise AssertionError(label)
    invalid(x.promote,"no_evidence",2,1)
    invalid(x.issue,"stale_time",1,1,"c","old","new")
    invalid(x.issue,"unchanged",2,1,"c","old","old")
    invalid(x.issue,"withdrawal_not_draft",2,1,"c","old",REFUSE)
    x.issue(2,1,"c","old","new")
    invalid(x.issue,"duplicate_case",3,2,"c","old","new")
    r=Receipt(1,3,"c","r",SIM.validator,"synthetic",("new",))
    for label,args in [("wrong_branch",dict(generation=2)),("bad_class",dict(mode="fresh")),
                       ("early",dict(at=2)),("unissued",dict(case="z")),
                       ("wrong_source",dict(validator="self")),("missing_truth",dict(acceptable=()))]:
        invalid(x.receive,label,replace(r,**args))
    x.receive(r)
    invalid(x.receive,"duplicate_receipt_case",replace(r,at=4))
    x.issue(4,2,"other","old","new")
    invalid(x.receive,"duplicate_receipt_id",replace(r,generation=2,case="other",at=5))
    invalid(x.register,"wrong_parent",5,"other","z")
    invalid(x.register,"repeat_generation",5,"root","w1")
    x.retract(5,"c")
    invalid(x.retract,"repeat_revocation",6,"c")
    invalid(x.issue,"revoked_generation",6,1,"q","old","new")
    try:
        replace(SIM,mode="fresh")
    except ValueError:
        refused.append("missing_attestation")
    live=replace(SIM,mode="fresh",attested=ASSUMPTIONS)
    invalid(Lineage,"missing_verifier","root",live)
    y=Lineage("root",live,verify=lambda *_:False)
    y.register(0,"root","w")
    y.issue(1,1,"c","old","new")
    invalid(y.receive,"rejected_by_host",replace(r,mode="fresh"))
    check(len(refused)==20 and y.status(1)["prefix"]==0 and y.qualified_head=="root",
          "invalid event handling")
    return refused


def delayed():
    x=trial()
    bad=[pair(x,1,i) for i in range(10)]
    good=[pair(x,1,i) for i in range(10,170)]
    for k in good:
        submit(x,k)
    before=x.status(1)
    check(before["prefix"]==0 and before["buffered"]==160 and not ready(x,1),"leak")
    naive=trial()
    fill(naive,1,160)
    check(ready(naive,1),"naive witness")
    for k in bad:
        submit(x,k,("old",))
    after=x.status(1)
    check(after["prefix"]==170 and after["veto_at"] is not None and not ready(x,1),"veto")
    ordered=trial()
    for i in range(170):
        pair(ordered,1,i)
    for i in range(170):
        submit(ordered,f"1-{i}",("old",) if i<10 else ("new",))
    check(after==ordered.status(1),"arrival order")
    gap=trial()
    fill(gap,1,160)
    check(ready(gap,1),"full evidence")
    pair(gap,1,160)
    check(not ready(gap,1),"pending final receipt")
    return dict(early_prefix=before["prefix"],buffered_correct=before["buffered"],
                naive_filtered_path_would_pass=True,issued=after["issued"],losses=after["losses"],
                first_adverse_prefix=after["veto_at"],same_final_state_as_ordered=True,
                incomplete_tail_not_eligible=True)


def endpoints():
    reports={}
    for label,outcomes,minimum in (("all_both",("old","new"),F(0)),
                                   ("noninferior",("old","new"),F(-1,10)),
                                   ("neither_correct",("other",),F(-1,10))):
        x=trial(contract=replace(SIM,gain_floor=minimum))
        cases=[pair(x,1,i) for i in range(180)]
        for case in cases:
            submit(x,case,outcomes)
        status=x.status(1)
        reports[label]=dict(gain_floor=str(minimum),crossed=status["certificate"]["crossed"],
                            would_pass=ready(x,1),errors=status["child_errors"],
                            net_improvements=status["gains"]-status["losses"])
    check([r["would_pass"] for r in reports.values()]==[False,True,False],"joint test")
    known=trial(contract=replace(SIM,mode="known"))
    fill(known,1,200)
    check(not ready(known,1) and known.qualified_head=="root","known examples")
    reports["known_200_favorable_ineligible"]=True
    z=trial()
    for i in range(275):
        check(not ready(z,1),"premature paired acceptance")
        submit(z,pair(z,1,i),("old",) if i==1 else ("new",))
    check(ready(z,1),"mixed sample should meet the synthetic criterion")
    z.promote(z.clock+1,1)
    reports["one_loss_at_second_position"]=dict(
        first_synthetic_pass=275,correct_changes=274,errors=1,
        qualification_head=z.qualified_head)
    # A deployment-shift witness. This is outside the iid model.
    reports["identical_prefix_possible_future_error_rates"]=[0,1]
    return reports


def first_perfect(g):
    process=Evidence(SIM,g)
    for i in range(1,4097):
        if all(process.update(0,1)[:2]):
            return i
    raise AssertionError("power test too short")


def exact_crossing(g,N=256):
    # Null error = 1/20. For the safe-error test, with c in STAKES, the
    # success and failure factors have integer numerators over 152 and 8.
    # First crossing of the unrounded, uncapped process dominates ours.
    critical=Evidence(SIM,g).critical
    check(critical.denominator==1,"integer threshold for this profile")
    factors=[(int((1+c/19)*152),int((1-c)*8)) for c in STAKES]
    def crossed(n,e):
        total=sum(a**(n-e)*b**e for a,b in factors)
        return total>=int(critical)*len(factors)*152**(n-e)*8**e
    remaining=[1]
    for n in range(1,N+1):
        paths=[0]*(n+1)
        for j,count in enumerate(remaining):
            paths[j]+=19*count
            paths[j+1]+=count
        # Every component decreases as the error count increases.
        for j in range(n+1):
            if not crossed(n,j):
                break
            paths[j]=0
        remaining=paths
    hit=F(20**N-sum(remaining),20**N)
    check(0<=hit<=1/critical,"time-uniform error")
    return hit


def trials():
    h=F(19,20)**59
    naive=1-(1-h)**100
    upper=[exact_crossing(g) for g in range(1,9)]
    check(sum(upper)<=SIM.family/4,"spending")
    return dict(perfect_rows_needed={g:first_perfect(g) for g in (1,2,3,4,8,32,100)},
                fixed_59_zero_error_probability_at_null=float(h),
                independent_best_of_100_wrong_pass_probability=float(naive),
                unrounded_error_test_any_prefix_256=[float(v) for v in upper],
                sum_first_eight_upper_approx=float(sum(upper)),
                all_generations_error_endpoint_budget=str(SIM.family/4))


def arithmetic():
    exact=[[F(1)]*4 for _ in range(4)]
    state=Evidence(SIM,1)
    for i in range(256):
        old,new=((i%2,1) if i<192 else (1,i%3==0))
        state.update(old,int(new))
        for j,factors in enumerate(state.factors[old,int(new)]):
            for k,(n,d) in enumerate(factors):
                exact[j][k]*=F(n,d)
                check(0<=state.accounts[j][k]<=state.cap and
                      F(state.accounts[j][k],S)<=exact[j][k],"upward rounding")
    return dict(exact_account_bounds_checked=256*16,integer_grid_exponent=80)


def main():
    return dict(source={s:sha256((Path(__file__).parent/s).read_bytes()).hexdigest()
                        for s in ("audit.py","lineage.py")},
                profile=SIM.record(),ascending=ascending(),rejected=errors(),
                delay=delayed(),paired=endpoints(),selection=trials(),arithmetic=arithmetic())


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
