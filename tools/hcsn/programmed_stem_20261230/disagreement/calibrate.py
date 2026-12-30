"""Finite-family conditional-risk calibration on the previously seen Optdigits evaluation set."""
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
import numpy as np
from scipy.stats import beta
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"optical_balance"))
import balance
from balance import t

PROTOCOL="b0243cdc75bb408fb7e38445a81015ada33bb309ddeec91d28b6d0f9b6571572"
BALANCE_LOCK="98730875c7abb0a10f9941dd24ff78da3fd1dfb4a553059fdda772086448253f"
ARMS=("joint_margin","third_margin","third_top","literal_support","mean_support")
BUDGETS=(1,5,10)
GRID=(-40,*range(41))
FAMILY=len(ARMS)*len(GRID)
INV_ALPHA=20*FAMILY


def check(x):
    if not x:
        raise ValueError("calibration consistency failure")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file(path,expected):
    data=path.read_bytes()
    check(digest(data)==expected)
    return data


def fp(a):
    return digest(np.asarray(a,dtype="u1").tobytes())


def model(data,heads,child):
    file(HERE/"PROTOCOL_ZH.md",PROTOCOL)
    lock=json.loads(file(balance.HERE/"LOCK.json",BALANCE_LOCK))
    check(lock["optical"]==t.identity())
    first=json.loads(file(HERE.parent/"optical"/"RESULTS.json",lock["base"]))
    final=json.loads(file(balance.HERE/"DIAGNOSTIC.json",lock["local"]["DIAGNOSTIC.json"]))["arms"]["inherited_clock"]
    field=first["fields"]["literal_clock"]
    support=file(data/"optdigits.tra",first["data_sha256"][0])
    x=t.embed(t.sensor(support,3823),"clock")
    with np.load(child/"optical.npz",allow_pickle=False) as saved:
        a,i,v=saved["prototypes"],saved["ids"],saved["field"]
        check(np.array_equal(saved["keys"],x) and v.dtype==np.dtype("<f4"))
    check(t.fingerprint(x,a,i)==field["key_fingerprint"] and digest(v.tobytes())==field["field_sha256"])
    images,j=balance.templates(heads,"inherited")
    c=t.embed(images,"clock")
    check(t.fingerprint(x,c,j)==final["keys_sha256"])
    w=np.frombuffer(file(balance.HERE/"weights"/"balanced.f32", final["v_sha256"]),"<f4").reshape(3823,10)
    return x, ((a,i,0,v),(c,j,np.asarray(final["bias"]),w)), first, final


def raw(params,imgs):
    x,readouts=params[:2]
    f=t.embed(imgs,"clock")
    hood=balance.neighbors(f,x)
    q,p=[balance.predict(hood,t.scores(f,c,y),b,v) for c,y,b,v in readouts]
    check(np.isfinite(p).all() and np.isfinite(q).all() and p.min()>=0 and q.min()>=0)
    check(p.max()<=1 and q.max()<=1)
    return q,p


def rankings(q,p):
    top=p.argmax(1)
    ix=np.arange(len(top)),top
    def margin(z):
        competitor=z.copy()
        competitor[ix]=-np.inf
        return z[ix]-competitor.max(1)
    a=margin(q)
    b=margin(p)
    return dict(zip(ARMS,(np.minimum(a,b),b,p[ix],q[ix],(q[ix]+p[ix])*.5)))


@lru_cache(None)
def eligible(n,errors,target):
    if n==0 or errors==n:
        return False
    # Exact one-sided binomial test at target/100. Compute the lower tail by ratios.
    risk=Fraction(target,100)
    a,b=risk.numerator,risk.denominator
    term=total=(b-a)**n
    for i in range(errors):
        term,rem=divmod(term*(n-i)*a,(i+1)*(b-a))
        check(rem==0)
        total+=term
    return total*INV_ALPHA <= b**n


@lru_cache(None)
def upper(n,k):
    if n==0:
        return None
    if k==n:
        return 1.
    return float(beta.isf(1/INV_ALPHA,k+1,n-k))


def inspect(mask,wrong):
    count=int(mask.sum())
    errors=int(wrong[mask].sum())
    return dict(accepted=count,errors=errors,coverage=count/len(mask),
                answered_risk=errors/count if count else None,
                marginal_error=errors/len(mask),mask_digest=fp(mask))


def rules(q,p,y):
    ranks=rankings(q,p)
    wrong=p.argmax(1)!=y
    all_rows=[]
    for name in ARMS:
        for g in GRID:
            accept=ranks[name]>=g/40
            metric=inspect(accept,wrong)
            n,k=metric["accepted"],metric["errors"]
            passes=[risk for risk in BUDGETS if eligible(n,k,risk)]
            u=upper(n,k)
            check(all((n>0 and u<=risk/100)==(risk in passes) for risk in BUDGETS))
            all_rows.append(dict(score=name,threshold_40=g,passing_targets=passes,upper=u,**metric))
    check(len(all_rows)==FAMILY==210)
    return all_rows


def select(rows, percent):
    choices={}
    for name in ARMS:
        passing=[r for r in rows if r["score"]==name and percent in r["passing_targets"]]
        choices[name]=max(passing,key=lambda r:(r["accepted"],r["threshold_40"]),default=None)
    choices["automatic"]=max((r for r in choices.values() if r is not None),
                               key=lambda r:r["accepted"],default=None)
    return choices


def conformal(p,y,percent):
    # The m-th smallest true-class score includes ties. A true class below it is a miss.
    scores=p[np.arange(len(y)),y]
    m=(len(y)+1)*percent//100
    return float(np.sort(scores)[m-1]) if m else -1.


def masks(q,p,choices,threshold):
    z=rankings(q,p)
    result={}
    for name,row in choices.items():
        result[name]=np.zeros(len(p),bool) if row is None else z[row["score"]]>=row["threshold_40"]/40
    prediction_set=p>=threshold
    result["conformal"]=(prediction_set.sum(1)==1)&prediction_set[np.arange(len(p)),p.argmax(1)]
    return result,prediction_set


def run(data,heads,child):
    params=model(data,heads,child)
    source=file(data/"optdigits.tes",params[2]["data_sha256"][1])
    q,p=raw(params,t.sensor(source,1797))
    check(fp(q.argmax(1))==params[2]["arms"]["literal_clock_graph"]["predictions"])
    check(fp(p.argmax(1))==params[3]["graph"]["predictions"])
    y=t.labels(source,len(p))
    rows=rules(q,p,y)
    entries={}
    for percent in BUDGETS:
        policy=select(rows,percent)
        threshold=conformal(p,y,percent)
        decisions,ps=masks(q,p,policy,threshold)
        records={k:inspect(accept,p.argmax(1)!=y) for k,accept in decisions.items()}
        for name,candidate in policy.items():
            if candidate is not None:
                check(candidate["mask_digest"]==records[name]["mask_digest"])
        entries[str(percent)]=dict(rules=policy,conformal_threshold=threshold,
                                   conformal_set_misses=int((~ps[np.arange(len(y)),y]).sum()),
                                   source_metrics=records)
    return dict(scope="known Optdigits evaluation labels used only for calibration",
                candidate_count=FAMILY,inv_per_rule_alpha=INV_ALPHA,source_rows=len(p),
                original_errors=int((p.argmax(1)!=y).sum()),protocol=PROTOCOL,
                script=digest(Path(__file__).read_bytes()), readouts=t.fingerprint(q,p),
                entries=entries,candidates=rows,authority="DENY_ALL")


def arguments():
    import argparse
    parser=argparse.ArgumentParser()
    for key in ("data","heads","child"):
        parser.add_argument(key,type=Path)
    return vars(parser.parse_args())


if __name__=="__main__":
    print(json.dumps(run(**arguments()),sort_keys=True,indent=1,allow_nan=False))
