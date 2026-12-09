"""Exact binary randomized credit on a separately registered fixed software panel."""
import argparse
from fractions import Fraction
import itertools
import json
import math
import os
from pathlib import Path
import sys
import traceback

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_software_credit import canonical, cost, difference, features, put, seed, sha

def exact_interval(m, observed, threshold_denominator=120):
    """Invert inclusive upper and lower randomized tails over all possible nuisance counts."""
    if abs(observed)>m or (observed-m)%2:
        raise ValueError("impossible observed centered score")
    # binom_lower[h][b] is the number of h-bit strings with at most b ones.
    binom_lower=[]
    for h in range(m+1):
        coeff=1
        total=0
        cdf=[]
        for b in range(h+1):
            total+=coeff
            cdf.append(total)
            if b<h:coeff=coeff*(h-b)//(b+1)
        assert total==2**h
        binom_lower.append(cdf)
    def lo(h,b):
        return 0 if b<0 else 2**h if b>=h else binom_lower[h][b]
    admissible=[]
    for k in range(-m,m+1):
        lower_possible=False
        upper_possible=False
        for h in range((m-k)%2,m-abs(k)+1,2):
            # Independent of the equal-outcome type, (observed-k+h) must be even.
            b=(observed-k+h)//2
            denom=2**h
            lower_possible |= threshold_denominator*lo(h,b)>=denom
            upper_possible |= threshold_denominator*(denom-lo(h,b-1))>=denom
            if lower_possible and upper_possible:
                admissible.append(k)
                break
    if not admissible:
        raise ValueError("empty randomized confidence set")
    return min(admissible),max(admissible)

def verify_inversion():
    smallest=Fraction(1)
    patterns=0
    # Exhaust over all unknown positive, negative and equal-outcome counts. Include
    # a larger test alpha to force rejections on small panels, as well as the real one.
    for denominator in (8,120):
        for m in range(9):
            intervals={t:exact_interval(m,t,denominator) for t in range(-m,m+1,2)}
            for a in range(m+1):
                for b in range(m-a+1):
                    h=m-a-b
                    k=a-b
                    labels=[k+2*r-h for r in range(h+1)]
                    coverage=sum(Fraction(math.comb(h,r),2**h) for r,t in enumerate(labels) if intervals[t][0]<=k<=intervals[t][1])
                    assert coverage>=1-Fraction(2,denominator)
                    patterns+=1
                    smallest=min(smallest,coverage)
    return {"potential_count_patterns":patterns,"min_observed_coverage_over_both_test_alphas":str(smallest),"m_through":8}

def run(repo,training_path,out):
    start=cost()
    sys.path.insert(0,str(repo))
    from experiments.verification_cell_verify1 import paired_ips as ips, software_tasks as tasks, software_pair_protocol as pairs, model_protocol as mp
    inherited=training_path.read_bytes()
    fit="21ef39f8821834c9f1cb3c619642b5cb25355ebd471872e5077dc12b78775f65"
    assert sha(inherited)==fit
    old=json.loads(inherited)
    assert all(sha(Path(m.__file__).read_bytes())==old["sources"][m.__name__] for m in (ips,tasks,pairs,mp))
    beta=np.frombuffer(bytes.fromhex(old["weights_fp64_le_hex"]),dtype="<f8")
    assert beta.shape==(129,) and len(old["receipts"])==64
    math_test=verify_inversion()
    ids=[]; prefs=[]; entries=[]; masks={"pooled":[],"familiar":[],"text":[]}
    family_seen={"affine_clip","interval_count","stable_unique","window_sum"}
    panel=pairs.pair_cases(seed("confirmation-v2"),48,192,"verifier-credit-confirmation-v2")
    assert len(panel)==288 and len({p[0]["source_group"] for p in panel})==288
    for i,pair in enumerate(panel):
        mask="familiar" if pair[0]["family"] in family_seen else "text"
        masks["pooled"].append(i); masks[mask].append(i)
        pub=[case["public"] for case in pair]
        pair_ids=[mp.digest(p) for p in pub]
        s0=cost(); baseline=min(range(2),key=lambda a:pair_ids[a]); cost0=difference(s0)
        s1=cost(); scores=[float(features(p["source"])@beta) for p in pub]
        candidate=min(range(2),key=lambda a:(-scores[a],pair_ids[a])); cost1=difference(s1)
        pref={"id":pair[0]["source_group"],"policy_scores":scores,"public":pub,"candidate":candidate,"baseline":baseline,
              "frozen_model":fit,"policy_cost":{"baseline":cost0,"candidate":cost1}}
        prefs.append(pref); ids.append(pair_ids)
        prob=lambda a:[ips.Q if j==a else 0 for j in range(2)]
        entries.append({"decision_id":pref["id"],"candidate_ids":pair_ids,"public_request_sha256":sha(canonical(pub)),
                "predecision_evidence_sha256":sha(canonical(pref)),"behavior_probabilities_q32":[ips.Q//2]*2,
                "baseline_probabilities_q32":prob(baseline),"candidate_probabilities_q32":prob(candidate)})
    plans={s:ips.freeze_plan([entries[i] for i in ix],look_sizes=[len(ix)],family_alpha_ppm=50000,simultaneous_metrics=3,
          assumptions_sha256=sha(b"independent fair draws after policy freeze on fixed finite panel"),policy_artifact_sha256={"baseline":sha(b"lexical-public-sha"),"candidate":fit}) for s,ix in masks.items()}
    frozen=put(out/"BEFORE-ACTIONS.json",{"protocol_commit":"f13d12a8ec683757d58b3d34f7556f8d82544ed8","plans":plans,"policy":prefs,
                              "panel":panel,"source":old["sources"],"fresh_outcomes":0,"inversion_math_checks":math_test})
    bits=os.urandom(36)
    actions=[(bits[i//8]>>(i%8))&1 for i in range(288)]
    assignments=put(out/"ASSIGNMENTS.json",{"panel_sha256":frozen,"bits_le":bits.hex(),"actions":actions})
    begin=cost()
    chosen=[]; rows=[]; z=[]
    for i,action in enumerate(actions):
        obs=tasks.execute(panel[i][action])
        assert obs["task_id"]==ids[i][action] and obs["returncode"]==0
        chosen.append(obs)
        y=int(not obs["goal_error"])
        c,b=prefs[i]["candidate"],prefs[i]["baseline"]
        z.append(0 if c==b else (2*y-1)*(1 if action==c else -1))
        rows.append({"decision_id":entries[i]["decision_id"],"chosen_index":action,"reward_q32":ips.Q*y,"behavior_probability_q32":ips.Q//2,
                "predecision_evidence_sha256":entries[i]["predecision_evidence_sha256"],"outcome_evidence_sha256":sha(canonical(obs))})
    estimates={}
    for s,ix in masks.items():
        m=sum(prefs[i]["candidate"]!=prefs[i]["baseline"] for i in ix)
        observed=sum(z[i] for i in ix)
        low,high=exact_interval(m,observed)
        estimates[s]={"n":len(ix),"disagreements":m,"centered_total":observed,"point":observed/len(ix),
              "exact_integer_limits":[low,high],"effect_interval":[low/len(ix),high/len(ix)],
              "original_ips":ips.estimate(plans[s],[rows[i] for i in ix])}
    before=put(out/"FACTUAL-ONLY.json",{"assignments_sha256":assignments,"chosen":chosen,"rows":rows,"estimates":estimates,"cost":difference(begin),"unselected_executions":0})
    begin=cost()
    other=[]
    for i,action in enumerate(actions):
        obs=tasks.execute(panel[i][1-action])
        assert obs["returncode"]==0 and obs["task_id"]==ids[i][1-action]
        other.append(obs)
    after=put(out/"COMPLEMENTARY-ORIGINALS.json",{"factual_sha256":before,"census_complement":other,"cost":difference(begin)})
    for s,ix in masks.items():
        ca=ba=0; strong={"candidate":[0,0],"baseline":[0,0]}
        for i in ix:
            wins={actions[i]:not chosen[i]["goal_error"],1-actions[i]:not other[i]["goal_error"]}
            ca+=wins[prefs[i]["candidate"]]
            ba+=wins[prefs[i]["baseline"]]
            for arm in strong:
                a=prefs[i][arm]
                strong[arm][0]+=int(any(wins.values()))
                strong[arm][1]+=1 if wins[a] else 2
        e=estimates[s]
        e.update(candidate_first=ca,base_first=ba,census_net=ca-ba,census_effect=(ca-ba)/len(ix),
                 contains_census=e["exact_integer_limits"][0]<=ca-ba<=e["exact_integer_limits"][1],
                 oracle_confirmed_successes_and_replayed_calls=strong)
    familiar=estimates["familiar"]; txt=estimates["text"]
    both=bool(familiar["exact_integer_limits"][0]>0 and familiar["census_net"]>0 and txt["exact_integer_limits"][1]<0 and txt["census_net"]<0)
    result={"primary_both_directions_confirm":both,"panels":estimates,"actual_new_selected":len(chosen),"actual_new_unselected":len(other),
            "actual_new_test_cases":sum(x["checked_cases"] for x in chosen+other),"new_fit":0,"inherited_training_executions":64,
            "inherited_fit_sha256":fit,"original_census_sha256":after,"original_chosen_sha256":before,"original_freeze_sha256":frozen,"source":old["sources"],
            "cost":difference(start),"adoption":False,"math_verification":math_test}
    print(json.dumps({"result_sha256":put(out/"RESULT.json",result),"primary":both,"rows":[[k,v["candidate_first"],v["base_first"],v["exact_integer_limits"]] for k,v in estimates.items()]}),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",required=True,type=Path); parser.add_argument("--training",type=Path,required=True); parser.add_argument("--out",required=True,type=Path)
    a=parser.parse_args(); a.out.mkdir(mode=0o700)
    try: run(a.repo.resolve(),a.training,a.out)
    except BaseException as e:
        put(a.out/"FAILURE.json",{"error":repr(e),"traceback":traceback.format_exc()})
        raise
