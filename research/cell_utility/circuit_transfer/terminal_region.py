"""Reprice the published fixed distributions. Do not refit the decoder or optimize a new policy."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

SOURCE = "b582bcd7f56352450e0db3bb72c3d2ae1db7368029668988205deaa0ec4387e1"
PMF = "9ededdd5af8de1c036e0a88db8a34f7bca7c154e0e776299b44c9a5fab9abb6e"
HOST = "043be7b33ca99a5640ebe995cca67014330067c78f1d11557559bf2ab73aa9f8"
HERE = Path(__file__).resolve().parent
PRICE = F(1,100)
RISK = F(1,4)


def need(v):
    if not v:
        raise ValueError("identity or utility invariant")


def read(path,pin):
    data = path.read_bytes()
    need(sha256(data).hexdigest()==pin)
    return json.loads(data)


def compare_host(path):
    upstream = read(path,HOST)
    local = json.loads((HERE/"registered_result.json").read_bytes())
    native = json.loads((HERE/"registered_native.json").read_bytes())["directions"]
    cases = upstream["cases"]
    need(upstream["case_count"]==len(cases)==32 and all(x["passed"] for x in cases))
    need([x["case"] for x in cases]==local["cases"])
    need([x["case"] for x in cases if "expected_rejection" in x]==local["rejections"])
    need(cases[0]["profiles"]==local["profiles"])
    for i,key in enumerate(sorted(native)):
        item = native[key]
        need(item["source"]==item["restored_gzip"]==local["fixtures"][key])
        need(item["candidate"]==cases[i+1]["candidate"])
        need(item["profile"]==local["profiles"][i])
        need(item["changed"]==cases[i+1]["changed_words"]==147)
    return dict(matched_cases=32,matched_profiles=2,matched_native_candidate_identities=2)


def coefficients(q):
    return tuple(F(q[k]) for k in ("mean","cvar","calls"))


def region(old,new):
    """Strict improvement against both baseline and immediate STOP."""
    m0,v0,n0 = old
    m,v,n = new
    if new==old:
        return dict(verdict="baseline_tie")
    need(v0>v>0 and n>n0>=1 and m<m0)
    # lambda > lo0 + lo1 * k, lambda < hi0 - hi1 * k
    lo0,lo1 = (m0-m)/(v0-v),(n-n0)/(v0-v)
    hi0,hi1 = m/v,(n-1)/v
    need(lo1>0 and hi1>0)
    cap = (hi0-lo0)/(lo1+hi1)
    q = dict(verdict="nonempty" if cap>0 else "empty",lower_intercept=float(lo0),
             upper_intercept=float(hi0),lower_slope=float(lo1),upper_slope=float(-hi1),
             call_price_supremum=float(cap) if cap>0 else None)
    if cap>PRICE:
        a,b = lo0+PRICE*lo1,hi0-PRICE*hi1
        need(0<a<b)
        w = (a+b)/2
        score = m-v*w-n*PRICE
        need(score>max(-PRICE,m0-v0*w-n0*PRICE))
        q.update(open_risk_at_original_price=list(map(float,(a,b))),
                 witness_risk=float(w),witness_gain_above_better=float(score-max(-PRICE,m0-v0*w-n0*PRICE)))
    return q


def analyze(result, independent):
    need(independent["passed"] and result["counts"]["original_Actor_calls"]==24760)
    need(independent["world_PMFs_checked"]==192 and independent["pooled_PMFs_checked"]==8)
    out = {}
    gates = 0
    for cohort,row in result["cohorts"].items():
        ref = independent["cohorts"][cohort]
        rows = row["pooled_metrics"]
        baseline = rows["e6"]
        summary = {}
        for method,q in rows.items():
            m,v,n = coefficients(q)
            j = m-RISK*v-PRICE*n
            need(j==F(q["J"])==F(q["support"])+F(q["eta_gap"]))
            need(all(F(ref[method][k])==F(q[k]) for k in ("mean","cvar","calls","J")))
            dj = j-F(baseline["J"])
            for eta,gate in row["eta_gate_matrix"][method].items():
                support = F(gate["support_gain"])
                new_gap, old_gap = (F(gate[k+"_eta_gap"]) for k in ("candidate","baseline"))
                lower = support-old_gap
                need(min(new_gap,old_gap)>=0 and dj==lower+new_gap==F(gate["actual_J_gain"]))
                need(F(gate["J_gain_lower_bound"])==lower)
                need((lower>0)==gate["global_gap_gate_strict"])
                gates += 1
            summary[method] = dict(region=region(coefficients(baseline),(m,v,n)),
                                   gain=float(dj),above_stop=float(j+PRICE))
        out[cohort] = summary
    need(gates==24 and len(out)==2)
    return dict(cohorts=out,support_identities=gates,matched_PMF_summary_values=32,
                fixed_distributions_only=True)


def audit(path):
    scores = analyze(read(path/"RESULT.json",SOURCE),read(path/"terminal48_pmf_audit_q1.json",PMF))
    scores["archived_containers"] = compare_host(path/"codec_main.json")
    return scores


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
