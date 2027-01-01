"""Frozen finite comparison of two anytime gates, plus fixed-horizon reference."""
from fractions import Fraction
from math import comb
_USED = False

def _mass(table, survival, n, p):
    q = 1-p
    acceptance = sum(Fraction(count) * p**s * q**(n-s)
                     for row in table[1:] for s, count in enumerate(row))
    observed = sum(Fraction(k*count) * p**s * q**(n-s)
                   for k, row in enumerate(table) for s, count in enumerate(row))
    observed += n*sum(Fraction(count)*p**s*q**(n-s)
                      for s, count in enumerate(survival))
    return {"accept_probability":str(acceptance), "expected_observations":str(observed)}

def _first_passage(boundary, n):
    active = {0:1}
    hits = [[0]*(n+1) for _ in range(n+1)]
    prefix = []
    for k in range(1, n+1):
        next_active = {}
        newly = {}
        for s, count in active.items():
            for outcome in (0,1):
                z=s+outcome
                if boundary[k-1] <= z:
                    newly[z] = newly.get(z,0)+count
                else:
                    next_active[z] = next_active.get(z,0)+count
        for s,count in newly.items():
            for extra in range(n-k+1):
                hits[k][s+extra] += count*comb(n-k,extra)
        active=next_active
        prefix.append({"n":k,"newly_accepted":sorted(newly.items()),
                       "surviving_prefixes":sum(active.values())})
    survival = [active.get(s,0) for s in range(n+1)]
    assert sum(map(sum,hits))+sum(survival)==2**n
    return hits,survival,prefix

def run_primary(plan):
    global _USED
    if _USED: raise RuntimeError("primary entry already used")
    _USED=True
    if plan["horizon"]!=16 or plan["trials"]!=64 or plan["delta"]!="1/20":
        raise RuntimeError("fixed finite protocol differs")
    n=16
    delta=Fraction(plan["delta"])
    grid=[Fraction(x) for x in plan["lambda_grid"]]
    weights=[Fraction(x) for x in plan["mixture_weights"]]
    if grid!=[Fraction(0),Fraction(1,4),Fraction(1,2),Fraction(3,4),Fraction(1)]:
        raise RuntimeError("grid differs")
    if weights!=[Fraction(1,5)]*5: raise RuntimeError("weights differ")
    probabilities=[Fraction(x) for x in plan["probabilities"]]
    if probabilities!=[Fraction(1,2),Fraction(3,4),Fraction(1)]:
        raise RuntimeError("probabilities differ")
    wealth=[[sum(w*(1+lam)**s*(1-lam)**(k-s)
                  for lam,w in zip(grid,weights,strict=True))
             for s in range(k+1)] for k in range(n+1)]
    for row in wealth:
        assert all(a<=b for a,b in zip(row,row[1:]))
    tail=[[sum(comb(k,j) for j in range(s,k+1)) for s in range(k+2)]
          for k in range(n+1)]
    patterns={}
    arms=[]
    for kind in ("candidate_mixture_anytime","candidate_time_bonferroni_anytime",
                 "candidate_fixed_horizon"):
        trials=[]
        for t in range(1,65):
            alpha=delta/Fraction(t*(t+1))
            boundary=[]
            for k in range(1,n+1):
                if kind=="candidate_mixture_anytime":
                    threshold=next((s for s in range(k+1) if wealth[k][s]>=1/alpha),k+1)
                elif kind=="candidate_time_bonferroni_anytime":
                    allowance=alpha/Fraction(k*(k+1))
                    threshold=next((s for s in range(k+1)
                                    if Fraction(tail[k][s],2**k)<=allowance),k+1)
                elif k==n:
                    threshold=next((s for s in range(k+1)
                                    if Fraction(tail[k][s],2**k)<=alpha),k+1)
                else:
                    threshold=k+1
                boundary.append(threshold)
            key=tuple(boundary)
            if key not in patterns:
                h,s,pref=_first_passage(boundary,n)
                patterns[key]={"id":len(patterns),"boundary":boundary,
                               "first_hit_by_total_wins":h,"survival_by_total_wins":s,
                               "prefix_counts":pref,
                               "probability_rows":{str(p):_mass(h,s,n,p) for p in probabilities}}
            row=patterns[key]
            trials.append({"trial":t,"alpha":str(alpha),"pattern_id":row["id"],
                           "probability_rows":row["probability_rows"]})
        family=1
        for row in trials:
            family*=1-Fraction(row["probability_rows"]["1/2"]["accept_probability"])
        summaries={}
        for p in probabilities:
            acceptance=sum(Fraction(row["probability_rows"][str(p)]["accept_probability"])
                           for row in trials)
            obs=sum(Fraction(row["probability_rows"][str(p)]["expected_observations"])
                    for row in trials)
            summaries[str(p)]={"expected_accepted_candidates":str(acceptance),
                               "expected_total_observations":str(obs)}
        null_family=1-family
        assert null_family<=delta
        arms.append({"name":kind,"trials":trials,
                     "exact_family_false_accept":str(null_family),
                     "sum_trial_alpha":str(sum(delta/Fraction(t*(t+1)) for t in range(1,65))),
                     "never_accept_by_horizon":sum(
                         all(x>k for k,x in enumerate(
                             list(patterns.values())[row["pattern_id"]]["boundary"],1))
                         for row in trials),
                     "summaries":summaries})
    if len(patterns)>plan["limits"]["max_patterns"]: raise RuntimeError("pattern count bound")
    return {"schema":"hepta.pouw.anytime-mixture.primary.v1","plan":plan,
            "wealth_by_n_and_wins":[[str(x) for x in row] for row in wealth],
            "patterns":list(patterns.values()),"arms":arms,
            "counter_semantics":"Exact probability arithmetic; no sampled tasks or model executions.",
            "new_model_fits":0,"random_draws":0,"adoptions":0}
