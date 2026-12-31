"""Offline score replay. Development targets are withheld from the inference calls."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import json,re,sys,unicodedata
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from batch import assess,MODES,sha,freeze,Q
from cases import cases
from proof import proof
from probes import build
from dev import DEV
CH=Q.parent/"quantity_challenge"
WPIN="6fd62223de1b9180afc466c252598ee8e885a3d7fbaec1da67f9248098b425a8"
def read(p,digest):
    s=p.read_bytes()
    assert sha(s)==digest
    return json.loads(s)
def score(y,z):
    assert len(y)==len(z)
    correct=wrong=miss=refused=false=0
    for reference,issued in zip(y,z):
        if issued is None:
            if reference is None:refused+=1
            else:miss+=1
        elif reference is not None and Fraction(issued)==Fraction(reference):correct+=1
        else:
            wrong+=1
            if reference is None:false+=1
    return dict(n=len(z),correct=correct,wrong=wrong,miss=miss,refused=refused,
                false_accept=false,net=correct-4*wrong)

def groups(y,z,k):
    result={}
    for label in sorted(set(k)):
        ids=[i for i,t in enumerate(k) if t==label]
        result[label]=score([y[i] for i in ids],[z[i] for i in ids])
    return result

def inspect(req,novel):
    model=(D/"MODEL.sha256").read_bytes()
    assert sha(model)=="b917e1889ed7938ea0ca6646fa8ee400a2d14310e1c763871c04ea6d12f9b1a5"
    text=""
    for line in model.decode().splitlines():
        digest,name=line.split()
        content=(D/name).read_bytes()
        assert sha(content)==digest
        text+=content.decode()+"\n"
    for word in ("cases.py","probes.py","labels.json","questions.json","quantity_challenge","GSM","dev.py"):
        assert word not in text
    def strip(s):return re.sub(r"[^a-z\u4e00-\u9fff]+","",unicodedata.normalize("NFKC",s).lower())
    body=strip(text)
    old=set(map(strip,req[:-novel]))
    return dict(model=sha(model),normalized_match=sum(strip(s) in body for s in req),
                exact_match=sum(s in text for s in req),
                repeats=sum(strip(s) in old for s in req[-novel:]))

def evaluate(w):
    if not __debug__:raise RuntimeError
    bits=np.fromfile(w/"binding/roles.u8","u1")
    assert sha(bits.tobytes())==WPIN
    verified=proof(bits)
    original=read(CH/"questions.json","998f69e4cd0307738da3b5349d3d1877b85184fe13e1726c590c110dd983edb5")
    old=build()
    stress=cases()
    req=original+[s for s,_ in DEV]+[s for _,_,s,_ in old+stress]
    validation=inspect(req,len(stress))
    n=len(original)
    j=n+len(DEV)
    k=j+len(old)
    assert (n,j,k,len(req))==(180,213,511,727)
    summary={}
    issued={}
    evidence={}
    runs=[("10","primary",True),("05","primary",False)]+[("10",mode,False) for mode in MODES]
    for key,mode,physical in runs:
        name=key+"_"+mode+("_1B" if physical else "_cell")
        records=[]
        values,info=assess(w,req,key,mode,checkpoint=w/"tiers/1B" if physical else None,audit=records)
        print(name,info["issued"],info["answer"],flush=True,file=sys.stderr)
        issued[name]=values
        evidence[name]=records
        keep=("mode","tier","source","relations","roles","answer","bindings","issued","role_reads","slot_replays")
        r=info if physical else {a:info[a] for a in keep}
        summary[name]=dict(result=r)
    main="10_primary_1B"
    prior="10_previous_cell"
    z=issued[main]
    oldz=issued[prior]
    oldreport=read(Q/"RESULTS.json","185a820bde0b07ef2e393eec8131cc02a699a12fa2ed8d641b7b46ad6943afaf")
    assert sha(freeze(oldz[:k]))==oldreport["runs"]["10_primary_1B"]["run"]["answer"]
    aliases={}
    for name in ("10_primary_cell","05_primary_cell","10_direct_cell"):
        aliases[name]=dict(answers=issued[name]==z,graphs=summary[name]["result"]["bindings"]==summary[main]["result"]["bindings"])
        assert all(aliases[name].values())
    seal=sha(freeze(summary))
    labels=read(CH/"labels.json","d9f46d57d4819cc013dad48c36fb03a76ad4ec690cdcdb9f7be01f013d5a901d")
    y=[row["target"] for row in labels]+[v for s,v in DEV]+[t for _,_,_,t in old+stress]
    for name,values in issued.items():
        r=summary[name]
        r["challenge"]=score(y[:n],values[:n])
        r["regression"]=score(y[n:j],values[n:j])
        r["known_stress"]=score(y[j:k],values[j:k])
        r["new_stress"]=score(y[k:],values[k:])
        r["disagreements_vs_main"]=sum(a!=b for a,b in zip(z,values))
    detail={}
    for name in (prior,main):
        a=issued[name]
        detail[name]=dict(family=groups(y[k:],a[k:],[t[0] for t in stress]),
                language=groups(y[k:],a[k:],[t[1] for t in stress]),
                channel=groups(y[k:],a[k:],[t["channel"] for t in evidence[name][k:]]),
                status=dict(Counter(t["status"] for t in evidence[name][k:])))
    failures=[dict(row=i,family=stress[i][0],lang=stress[i][1],target=b,prior=c,answer=a,
                state=evidence[main][k+i]) for i,(a,b,c) in enumerate(zip(z[k:],y[k:],oldz[k:])) if a!=b]
    paired={}
    for name,start,stop in [("development",0,k),("stress",k,len(req))]:
        t=Counter()
        for i in range(start,stop):
            key=lambda v:"correct" if v==y[i] else "miss" if v is None else "wrong"
            t[key(oldz[i])+"_to_"+key(z[i])]+=1
        paired[name]=dict(t)
    return dict(main=main,validation=validation,readback=verified,ones=int(bits.sum()),source=sha(freeze(req)),
                streams=seal,runs=summary,aliases=aliases,prior_first511_verified=True,
                paired=paired,new_stress=detail,new_failures=failures)
if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,ensure_ascii=False,indent=1))
