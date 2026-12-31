"""Post-release regression only. Predictions are fixed before opening challenge labels."""
from collections import Counter
from pathlib import Path
import ast,json,re,sys,unicodedata
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from batch import assess,freeze,sha,MODES
from observe import Read,image
from weights import field,VOTES
from probes import build
from dev import DEV

CH=D.parent/"quantity_challenge"
QPIN="998f69e4cd0307738da3b5349d3d1877b85184fe13e1726c590c110dd983edb5"
YPIN="d9f46d57d4819cc013dad48c36fb03a76ad4ec690cdcdb9f7be01f013d5a901d"
BPIN="5f7026f24908d384edfd4e0d2814eb48e9b311539301827c3cbadb75fdb350b2"

def load(filename,pin):
    data=(CH/filename).read_bytes()
    assert sha(data)==pin
    return json.loads(data)

def audit_sources(q,probes,extra):
    def canonical(s):
        return re.sub(r"[^a-z\u4e00-\u9fff]+","",unicodedata.normalize("NFKC",s).lower())
    hashes={}
    src=[]
    for line in (D/"MODEL.sha256").read_text().splitlines():
        digest,name=line.split()
        data=(D/name).read_bytes()
        assert sha(data)==digest
        hashes[name]=digest
        s=data.decode()
        src.append(s)
        tree=ast.parse(s)
        if name!="batch.py":
            # No direct file access in the local language front end or weight generator.
            assert not any(isinstance(node,ast.Call) and (
                isinstance(node.func,ast.Name) and node.func.id=="open" or
                isinstance(node.func,ast.Attribute) and node.func.attr in ("read_text","read_bytes")
            ) for node in ast.walk(tree))
    source="\n".join(src)
    forbidden=["quantity_challenge","labels.json","questions.json","05_primary.json",
               "quantity_challenge/","probes.py","dev.py","GUARDED.json","gsm/"]
    assert not any(word in source for word in forbidden)
    norm=canonical(source)
    exact=sum(text in source for text in q)
    skeleton=sum(canonical(text) in norm for text in q)
    overlaps=sum(canonical(text) in set(map(canonical,q)) for text in probes)
    n=np.packbits(extra,bitorder="little")
    size=int.from_bytes(n[4:6].tobytes(),"little")
    return dict(sources=hashes,full_text_found=exact,
                numeric_and_punctuation_stripped_found=skeleton,
                synthetic_same_normalized_as_challenge=overlaps,
                model_checked=True,no_question_references=True,compression_size=size)

def guards(work,extra):
    tested=[]
    variant=extra.copy()
    variant[0]^=1
    w=image(work,"10")
    for name,bits in [("bit",variant),("length",extra[:-1]),("scalar",extra.astype("i1")),
                      ("swap",np.roll(extra,28)),("boolean",extra.astype(bool))]:
        try:Read(w,"primary",bits)
        except ValueError:tested.append(name)
        else:raise AssertionError("binding accepted")
    return tested

def score(y,z):
    assert len(y)==len(z)
    right=sum(a==b and a is not None for a,b in zip(y,z))
    wrong=sum(a!=b and b is not None for a,b in zip(y,z))
    refused=sum(a is None and b is None for a,b in zip(y,z))
    miss=sum(a is not None and b is None for a,b in zip(y,z))
    assert len(z)==right+wrong+refused+miss
    return dict(n=len(z),right=right,wrong=wrong,miss=miss,refused=refused,
        false_accept=sum(a is None and b is not None for a,b in zip(y,z)),net=right-4*wrong)

def groups(y,z,items):
    result={}
    for k in sorted(set(items)):
        use=[i for i,v in enumerate(items) if v==k]
        result[k]=score([y[i] for i in use],[z[i] for i in use])
    return result

def evaluate(work):
    if not __debug__:raise RuntimeError("checks required")
    w=Path(work)
    questions=load("questions.json",QPIN)
    probes=build()
    additional=[s for _,_,s,_ in probes]
    extra=np.fromfile(w/"binding/relations.u8",dtype="u1")
    assert sha(extra.tobytes())==BPIN and np.array_equal(extra,field())
    inspection=audit_sources(questions,additional,extra)
    validation=guards(w,extra)
    req=questions+[s for s,_ in DEV]+additional
    n=len(questions)
    j=n+len(DEV)
    # All review arms run on the same text in the same order, with fresh graph state.
    scores={}
    results={}
    aliases={}
    evidence={}
    runs=[("10","primary",True),("10","primary",False),("05","primary",False)]
    runs.extend(("10",mode,False) for mode in MODES if mode!="primary")
    for key,mode,physical in runs:
        name=key+"_"+mode+("_1B" if physical else "_cell")
        audit=[]
        values,s=assess(w,req,key,mode,extra,checkpoint=w/"tiers/1B" if physical else None,audit=audit)
        assert len(values)==len(req) and all(v is None or type(v) is str for v in values)
        print(name,s["issued"],s["answer"],flush=True,file=sys.stderr)
        scores[name]=values
        evidence[name]=audit
        compact={k:s[k] for k in ("answer","bindings","image","count","issued")}
        if mode=="primary" and (physical or key=="05"):
            compact["identity"]=s["identity"]
            compact["calls"]=s["calls"]
        results[name]=dict(run=compact)
    main="10_primary_1B"
    old="10_previous_cell"
    z=scores[main]
    for name in ("10_primary_cell","05_primary_cell","10_direct_cell"):
        aliases[name]=dict(outputs=z==scores[name],graphs=results[main]["run"]["bindings"]==
                                          results[name]["run"]["bindings"])
        assert all(aliases[name].values())
    assert json.loads((CH/"10_primary.json").read_text())==scores[old][:n]
    changed=list(reversed(questions))+questions[:11]+questions[-11:]
    replay,run=assess(w,changed,"05","primary",extra)
    assert replay==list(reversed(z[:n]))+z[:11]+z[n-11:n]
    # Hash the answer and graph streams before using the released challenge reference.
    sealed=sha(freeze({name:v["run"] for name,v in results.items()}))
    labels=load("labels.json",YPIN)
    y=[t["target"] for t in labels]
    kinds=[t["kind"] for t in labels]
    langs=[t["lang"] for t in labels]
    authors=[v for s,v in DEV]
    syn=[v for _,_,_,v in probes]
    families=[k for k,_,_,_ in probes]
    compare=scores[old][:n]
    for name,a in scores.items():
        v=results[name]
        v["challenge"]=score(y,a[:n])
        v["regression"]=score(authors,a[n:j])
        v["new_synthetic"]=score(syn,a[j:])
        v["same_outputs_as_main"]=sum(c==d for c,d in zip(a,z))
        v["before_labels_sha256"]=sha(freeze(a[:n]))
    trace=evidence[main][:n]
    detail=dict(languages=groups(y,z[:n],langs),depth_or_refusal=groups(y,z[:n],kinds),
        domain=groups(y,z[:n],[l["domain"] for l in labels]),
        path=groups(y,z[:n],[t["path"] for t in trace]),
        status=groups(y,z[:n],[t["status"] for t in trace]),
        solver=groups(y,z[:n],[t["solver"] for t in trace]),
        code_counts=dict(Counter(c for t in trace for c in t["codes"])),
        facts=sum(t["facts"] for t in trace),
        max_facts=max(t["facts"] for t in trace),
        previous_correct_retained=sum(x==p==a and x is not None for x,p,a in zip(y,compare,z)),
        corrected_wrong=sum(x!=p and p is not None and x==a for x,p,a in zip(y,compare,z)),
        corrected_miss=sum(x==a and p is None and x is not None for x,p,a in zip(y,compare,z)),
        previously_correct_now_failed=sum(x==p and x!=a for x,p,a in zip(y,compare,z)))
    syn_details=dict(family=groups(syn,z[j:],families),
        language=groups(syn,z[j:],[l for _,l,_,_ in probes]),
        disagreement_by_mode={k:dict(Counter(family for family,a,b in zip(families,scores[k][j:],z[j:]) if a!=b))
                                for k in scores},
        mismatches=[dict(row=i,family=probes[i][0],language=probes[i][1],target=t,answer=v,
                          path=evidence[main][j+i]["path"],status=evidence[main][j+i]["status"])
                    for i,(t,v) in enumerate(zip(syn,z[j:])) if t!=v])
    return dict(model=inspection,weight_bits=extra.size,ones=int(extra.sum()),nonzero_votes=sum(map(len,VOTES.values())),
        source=QPIN,reference=YPIN,supplementary=BPIN,requests=sha(freeze(req)),prediction_streams=sealed,
        main=main,aliases=aliases,previous_challenge_reproduced=True,reverse_and_duplicates=len(changed),
        field_rejections=validation,runs=results,challenge=detail,new_synthetic=syn_details)

if __name__=="__main__":
    result=evaluate(Path(sys.argv[1]))
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=1))
