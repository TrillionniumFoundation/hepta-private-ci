"""Independent Pascal and literal-path verification; never imports primary."""
from fractions import Fraction
_USED=False

def run_reference(original):
    global _USED
    if _USED: raise RuntimeError("reference entry already used")
    _USED=True
    plan=original["plan"]
    assert plan["horizon"]==16 and plan["trials"]==64 and plan["delta"]=="1/20"
    n=16
    pascal=[[1]]
    for k in range(1,n+1):
        prev=pascal[-1]
        pascal.append([1]+[prev[j-1]+prev[j] for j in range(1,k)]+[1])
    # Integer product numerator, deliberately not Fraction exponentiation.
    own_wealth=[]
    checks=0
    for k in range(n+1):
        row=[]
        for wins in range(k+1):
            total=0
            for bet in range(5):
                acc=1
                for _ in range(wins): acc*=4+bet
                for _ in range(k-wins): acc*=4-bet
                total+=acc
            v=Fraction(total,5*4**k)
            assert str(v)==original["wealth_by_n_and_wins"][k][wins]
            checks+=1
            row.append((total,5*4**k))
        own_wealth.append(row)
    pattern_by_boundary={tuple(v["boundary"]):v for v in original["patterns"]}
    own_arms={}
    for arm in original["arms"]:
        own=[]
        for t in range(1,65):
            alpha_den=20*t*(t+1)
            boundary=[]
            for k in range(1,n+1):
                threshold=k+1
                for wins in range(k+1):
                    if arm["name"]=="candidate_mixture_anytime":
                        a,b=own_wealth[k][wins]
                        accepted=a>=alpha_den*b
                    else:
                        tail=sum(pascal[k][j] for j in range(wins,k+1))
                        if arm["name"]=="candidate_time_bonferroni_anytime":
                            accepted=tail*alpha_den*k*(k+1)<=2**k
                        else:
                            accepted=k==n and tail*alpha_den<=2**k
                    if accepted:
                        threshold=wins
                        break
                boundary.append(threshold)
            row=arm["trials"][t-1]
            assert row["trial"]==t and row["alpha"]==str(Fraction(1,alpha_den))
            assert tuple(boundary) in pattern_by_boundary
            assert row["pattern_id"]==pattern_by_boundary[tuple(boundary)]["id"]
            checks+=2
            own.append(tuple(boundary))
        own_arms[arm["name"]]=own
    assert set(pattern_by_boundary)=={b for arm in own_arms.values() for b in arm}
    assert len(pattern_by_boundary)==len(original["patterns"])
    checks+=2
    keys=sorted(pattern_by_boundary)
    if len(keys)>128: raise RuntimeError("fixed pattern count bound exceeded")
    hits={b:[[0]*17 for _ in range(17)] for b in keys}
    survives={b:[0]*17 for b in keys}
    literal_wealth_checks=0
    boundary_comparisons=0
    for mask in range(1<<16):
        outcomes=[(mask>>k)&1 for k in range(16)]
        wins=sum(outcomes)
        cumulative=[]
        count=0
        product=[1]*5
        for k,win in enumerate(outcomes,1):
            count+=win
            cumulative.append(count)
            for bet in range(5): product[bet]*=4+(bet if win else -bet)
            a,b=own_wealth[k][count]
            assert sum(product)*b==a*(5*4**k)
            literal_wealth_checks+=1
        for boundary in keys:
            first=0
            for k,count in enumerate(cumulative,1):
                boundary_comparisons+=1
                if count>=boundary[k-1]:
                    first=k
                    break
            if first:
                hits[boundary][first][wins]+=1
            else:
                survives[boundary][wins]+=1
    pattern_reports=[]
    masses={}
    for boundary in keys:
        expected=pattern_by_boundary[boundary]
        assert hits[boundary]==expected["first_hit_by_total_wins"]
        assert survives[boundary]==expected["survival_by_total_wins"]
        checks+=2
        by_p={}
        for pn,pd in [(1,2),(3,4),(1,1)]:
            numer_accept=0
            numer_obs=0
            denominator=pd**16
            for wins in range(17):
                weight=pn**wins*(pd-pn)**(16-wins)
                for k in range(1,17):
                    count=hits[boundary][k][wins]
                    numer_accept+=count*weight
                    numer_obs+=k*count*weight
                numer_obs+=16*survives[boundary][wins]*weight
            p=str(Fraction(pn,pd))
            by_p[p]={"accept_probability":str(Fraction(numer_accept,denominator)),
                     "expected_observations":str(Fraction(numer_obs,denominator))}
            assert by_p[p]==expected["probability_rows"][p]
            checks+=1
        masses[boundary]=by_p
        pattern_reports.append({"pattern_id":expected["id"],"counts_match":True,
                                "probabilities":by_p})
    family_rows=[]
    for arm in original["arms"]:
        names=own_arms[arm["name"]]
        complement=Fraction(1)
        for boundary in names:
            complement*=1-Fraction(masses[boundary]["1/2"]["accept_probability"])
        null=1-complement
        assert str(null)==arm["exact_family_false_accept"] and null<=Fraction(1,20)
        checks+=2
        never=sum(all(threshold>k for k,threshold in enumerate(b,1)) for b in names)
        assert never==arm["never_accept_by_horizon"]
        checks+=1
        for p in ["1/2","3/4","1"]:
            accepted=sum(Fraction(masses[b][p]["accept_probability"]) for b in names)
            obs=sum(Fraction(masses[b][p]["expected_observations"]) for b in names)
            assert {"expected_accepted_candidates":str(accepted),
                    "expected_total_observations":str(obs)}==arm["summaries"][p]
            checks+=1
        family_rows.append({"arm":arm["name"],"exact_family_false_accept":str(null),
                            "never_accept_by_horizon":never})
    return {"schema":"hepta.pouw.anytime-mixture.reference.v1","passed":True,
            "checks":checks,"literal_paths":65536,"unique_patterns":len(keys),
            "literal_wealth_checks":literal_wealth_checks,
            "threshold_comparisons":boundary_comparisons,
            "pattern_reports":pattern_reports,"family_rows":family_rows,
            "shared_backend":"CPython integer and Fraction; independent arithmetic algorithms, not independent runtime."}
