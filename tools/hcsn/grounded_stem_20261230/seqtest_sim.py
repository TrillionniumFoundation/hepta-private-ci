"""Aggregate-only reference experiment. No files read except this program and its module."""
from collections import Counter
from fractions import Fraction as F
from math import comb
from pathlib import Path
import json
import random
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seqtest import Act, STRATA, TILTS, STATS, Frozen, Dialogue, Campaign, digest, zero_count

ALPHA=F(1,20)
OK=Act(True,True,False)
NOT_SENT=Act(False)
MISSING=Act(True,None,None)


def calibration(n=32, alpha=ALPHA):
    """Exact Bernoulli sign paths, four looks vs every look vs final only."""
    rows=[]
    for probability in (F(1,2),F(3,4)):
        for rule in ("e_each","naive_each","naive_four","fixed","bonferroni_each"):
            alive={0:F(1)}
            rejects=F(0)
            for t in range(1,n+1):
                nxt=Counter()
                for wins,mass in alive.items():
                    nxt[wins] += mass*(1-probability)
                    nxt[wins+1] += mass*probability
                alive={}
                for w,p in nxt.items():
                    fixed_tail=F(sum(comb(t,j) for j in range(w,t+1)),2**t)
                    e=sum((1+u)**w*(1-u)**(t-w) for u in TILTS)/len(TILTS)
                    stop=(e*alpha>=1 if rule=="e_each" else
                          fixed_tail<=alpha/n if rule=="bonferroni_each" else
                          fixed_tail<=alpha if rule=="naive_each" else
                          fixed_tail<=alpha and t%(n//4)==0 if rule=="naive_four" else
                          fixed_tail<=alpha and t==n)
                    if stop:
                        rejects+=p
                    else:
                        alive[w]=p
                assert sum(alive.values())+rejects==1
            rows.append({"p_win":str(probability),"rule":rule,"n":n,
                         "probability":float(rejects),"exact":str(rejects)})
    return rows


def exact_null_family(n=24,alpha=ALPHA):
    """Repeated paired improvement tests with missing outcomes at a fixed horizon."""
    rows=[]
    for censored in (False,True):
        alive={(0,0):F(1)}
        bad=F(0)
        # True win, true loss recorded, true loss censored. True P(win)=1/2.
        for t in range(1,n+1):
            nxt=Counter()
            for (win,loss),mass in alive.items():
                for dw,dl,p in [(1,0,F(1,2)),(0,1,F(1,8)),(0,0,F(3,8))]:
                    nxt[(win+dw,loss+dl)] += mass*p
            alive={}
            for (win,loss),mass in nxt.items():
                # 'censored' mode drops missing losses. Correct mode counts the
                # minimum possible paired benefit, here -1 for all missing losses.
                neg=loss if censored else t-win
                e=sum((1+u)**win*(1-u)**neg for u in TILTS)/len(TILTS)
                if e*alpha>=1:
                    bad+=mass
                else:
                    alive[(win,loss)]=mass
            assert sum(alive.values())+bad==1
        rows.append({"rule":"deleted" if censored else "worst_case","n":n,
                     "probability":float(bad),"exact":str(bad)})
    return rows


def failure_modes():
    # 20 identical drafts per dialogue, common latent catastrophe within a dialogue.
    raw=zero_count(ALPHA,F(1,100))
    example_groups=16
    candidates=8
    return {
        "risk_limit":"1/100","nominal":str(ALPHA),
        "single_zero_count":raw,
        "duplicated_drafts":{
            "dialogues":example_groups,"drafts_per_dialogue":20,"false_n":20*example_groups,
            "zero_if_true_risk_2pct":float(F(98,100)**example_groups),
            "wrong_upper":1-float(ALPHA)**(1/(20*example_groups)),
            "right_upper":1-float(ALPHA)**(1/example_groups)},
        "shared_speaker":{
            "independent_entities":1,"dialogues_same_speaker":500,
            "false_release_probability_at_2pct":0.98},
        "parallel_independent_candidates":{
            "k":candidates,"n_each":raw,
            "any_zero_probability_at_1pct":float(1-(1-F(99,100)**raw)**candidates)},
        "coverage_counterexample":{
            "eligible_dialogues":1000,"acted":0,"observed_accidents":0,"conditional_risk":None},
        "reusing_holdout":{
            "finite_id_space":10000,"already_seen":500,
            "always_correct_on_replayed_ids":True,
            "true_error_if_wrong_elsewhere":0.95},
        "matched_without_coupling":{
            "old_pass":0.5,"new_pass":0.5,
            "new_fail_given_old_pass_extremes":[0,1],
            "paired_harm_rate_extremes":[0,0.5]},
    }


def table():
    rows=[]
    for revision in (1,2,5):
        a=ALPHA/(revision*(revision+1)*2*STATS)
        rows.append({"r":revision,"alpha":str(a),
                     "n_exposed_per_stratum":{str(r):zero_count(a,r)
                        for r in (F(1,20),F(1,100),F(1,1000))}})
    return rows


def freeze(r, previous):
    # Only the previous round's aggregate changes the candidate digest.
    mode="incomplete_readback" if r==1 else "supply_evidence" if previous is None else "no_change"
    candidates=tuple(digest([mode,i]) for i in range(2))
    return Frozen(r,digest(["cohort",r]),digest(["baseline",1]),digest(["judge",1]),
                  candidates,cap=1100 if r==1 else 1500)


def simulate(seed=39871):
    campaign=Campaign(ALPHA)
    selected=None
    results=[]
    for r in (1,2):
        f=freeze(r,selected)
        campaign.begin(f)
        rng=random.Random(seed+r)  # fresh synthetic blocks after freeze
        for i in range(1,1+f.cap):
            # Deliberate association among four strata, independent blocks.
            active = i==1 or rng.randrange(10) < 8
            old_good = rng.randrange(10)<6
            rows={}
            for j,s in enumerate(STRATA):
                required=(False,True,False,True) if active else (False,)*4
                base=(NOT_SENT,OK if active else NOT_SENT,NOT_SENT,
                      OK if active and old_good else NOT_SENT)
                arms=[]
                for k,c in enumerate(f.candidates):
                    outcome=[NOT_SENT,OK if active else NOT_SENT,NOT_SENT,OK if active else NOT_SENT]
                    if i==1 and (r==1 or k==1) and j==k:
                        outcome[1]=MISSING
                    arms.append((c,tuple(outcome)))
                rows[s]=Dialogue(digest([r,i,s]),required,base,tuple(arms))
            selected=campaign.feed(rows)
            if not campaign.live:
                break
        report=campaign.report()
        results.append(report)
    return results


if __name__=="__main__":
    out={"authority":"DENY_ALL","source":"synthetic and exact rational only",
         "calibration":calibration(),"missing":exact_null_family(),"examples":failure_modes(),
         "counts":table(),"rounds":simulate()}
    print(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2))
