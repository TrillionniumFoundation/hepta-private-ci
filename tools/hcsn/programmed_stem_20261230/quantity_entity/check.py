"""Regression and new synthetic stress. Do not import this file from prediction."""
from pathlib import Path
from collections import Counter
import json,sys,re,unicodedata
from fractions import Fraction
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from batch import *
sys.path.insert(0,str(D))
from entity_cases import probes
from proof import prove
from probes import build
from cases import cases
from dev import DEV
Q=D.parent/"quantity_challenge"
def load(path,pin):
    data=path.read_bytes()
    assert sha(data)==pin
    return json.loads(data)
def score(y,z):
    assert len(y)==len(z)
    correct=miss=wrong=refused=false=0
    for a,b in zip(y,z):
        if b is None:
            if a is None:refused+=1
            else:miss+=1
        elif a is not None and Fraction(a)==Fraction(b):correct+=1
        else:
            wrong+=1
            false+=int(a is None)
    return dict(n=len(z),right=correct,wrong=wrong,miss=miss,refused=refused,false_accept=false,net=correct-4*wrong)
def groups(y,z,items):
    report={}
    for label in sorted(set(items)):
        indices=[i for i,x in enumerate(items) if x==label]
        report[str(label)]=score([y[i] for i in indices],[z[i] for i in indices])
    return report
def collision():
    p=[]
    for name,value in (("J","623"),("K","640")):
        p.append((f"Device J has 640 MB free. Device {name} saves 17 MB. How many MB are free on device J?",value))
    for verb in ("is the owner of","owns"):
        for name,value in (("Nora","29"),("Quin","7")):
            p.append((f"Nora {verb} 29 tickets and Quin {verb} 7 tickets. How many tickets does {name} own?",value))
    return p
def inspect(old,new):
    lock=(D/"MODEL.sha256").read_bytes()
    assert sha(lock)=="9e53c39db8b371b547226cc4173b8ed485959af7a6f0d3a9225aa090c05f37b8"
    initial=(D/"INITIAL.sha256").read_bytes()
    assert sha(initial)=="3037f29d7592d788d34b4dd0dacb24e391ddc9cff8c23dcc161e50cbff79c5c5"
    original=(D/"surface.py").read_bytes().replace(b"ORDINAL_INDEX",b"ORDINAL")
    assert (sha(original)+"  surface.py") in initial.decode().splitlines()
    text=""
    for row in lock.decode().splitlines():
        pin,name=row.split()
        code=(D/name).read_bytes()
        assert sha(code)==pin
        text+=code.decode()
    for token in ("quantity_challenge","questions.json","labels.json","entity_cases","probes.py","cases.py"):
        assert token not in text
    def norm(s):return re.sub(r"[^a-z\u4e00-\u9fff]+","",unicodedata.normalize("NFKC",s).lower())
    oldnorm=set(map(norm,old))
    cleaned=norm(text)
    return dict(model=sha(lock),new_matching_old=sum(norm(q) in oldnorm for q in new),
        exact_match=sum(q in text for q in old+new),normalized_match=sum(norm(q) in cleaned for q in old+new))
def evaluate(w):
    original=load(Q/"questions.json","998f69e4cd0307738da3b5349d3d1877b85184fe13e1726c590c110dd983edb5")
    older=build()
    later=cases()
    oldq=original+[s for s,_ in DEV]+[row[2] for row in older+later]
    pairs=collision()
    add=probes()
    oldq+=[s for s,_ in pairs]
    stress=[row[3] for row in add]
    req=oldq+stress
    assert len(oldq)==733 and len(stress)==300
    guard=inspect(oldq,stress)
    tape=planes(w,"10")[3]
    assert tape.tobytes()==(w/"binding/entities_dense.u8").read_bytes()
    truth=prove(tape)
    summary={}
    predictions={}
    evidence={}
    runs=[("10","primary",True),("10","previous",False),("10","direct",False),
          ("05","primary",False)]+[("10",m,False) for m in MODES if m not in ("previous","direct")]
    for key,mode,physical in runs:
        name=key+"_"+mode+("_1B" if physical else "_cell")
        full=physical or mode in ("previous","direct")
        questions=req if full else stress
        trace=[]
        outputs,s=assess(w,questions,key,mode,checkpoint=w/"tiers/1B" if physical else None,audit=trace)
        print(name,len(outputs),s["issued"],s["answer"],file=sys.stderr,flush=True)
        predictions[name]=outputs
        evidence[name]=trace
        keep=("tier","mode","source","answer","bindings","reads","issued","slot_checks","count")
        summary[name]=dict(run=s if physical else {k:s[k] for k in keep})
    primary="10_primary_1B"
    previous="10_previous_cell"
    direct="10_direct_cell"
    main=predictions[primary]
    prev=predictions[previous]
    assert predictions[direct]==main and summary[direct]["run"]["bindings"]==summary[primary]["run"]["bindings"]
    states=[v["signature"] for v in evidence[primary][-300:]]
    for name in ("05_primary_cell","10_primary_cell"):
        assert predictions[name]==main[-300:] and states==[v["signature"] for v in evidence[name]]
    prior=load(D.parent/"quantity_roles/RESULTS.json","3d38ef9d60e61af1be6f5bd205dc8e6b88d31e791f3eb61b824a62b175c324bc")
    assert sha(freeze(prev[:727]))==prior["runs"][prior["main"]]["result"]["answer"]
    sealed=sha(freeze(summary))
    labels=load(Q/"labels.json","d9f46d57d4819cc013dad48c36fb03a76ad4ec690cdcdb9f7be01f013d5a901d")
    y=[row["target"] for row in labels]+[t for _,t in DEV]+[v[3] for v in older+later]+[v for _,v in pairs]
    target=[r[4] for r in add]
    assert len(y)==733
    for name,v in summary.items():
        z=predictions[name]
        if len(z)>300:
            v["prior511"]=score(y[:511],z[:511])
            v["prior216"]=score(y[511:727],z[511:727])
            v["pairs"]=score(y[727:],z[727:733])
        v["new"]=score(target,z[-300:])
        v["disagreed_new"]=sum(a!=b for a,b in zip(z[-300:],main[-300:]))
    failures=[]
    for i,(v,p,t) in enumerate(zip(main[-300:],prev[-300:],target)):
        if v!=t:
            e=evidence[primary][-300+i]
            failures.append([i,add[i][0],add[i][2],t,v,p,e["status"]])
    by={}
    for name in (primary,previous,"10_nearest_cell","10_flat_cell","10_reverse_cell"):
        z=predictions[name][-300:]
        by[name]={tag:groups(target,z,[row[index] for row in add]) for index,tag in enumerate(("family","arity","lang"))}
    paired={}
    for name in (previous,primary):
        paired[name]=[dict(answer=predictions[name][i],target=y[i],**evidence[name][i]) for i in range(727,733)]
    assert all(x["answer"]==x["target"] for x in paired[primary])
    main_e=evidence[primary][-300:]
    return dict(main=primary,initial_aborted="ordinal_type",dense_layer35_equal=True,source=sha(freeze(req)),seal=sealed,model=guard,tables=truth,
        old727_verified=True,same_direct_all=True,same_compact_and_05_new=True,runs=summary,
        diagnostics=by,pairs=paired,errors=failures,
        by_state=dict(Counter(x["status"] for x in main_e)),
        old_retreats=sum(y[i]==prev[i] and y[i]!=main[i] for i in range(727)))
if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=1,ensure_ascii=False))
