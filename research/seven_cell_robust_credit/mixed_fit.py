"""Fit the pre-specified method separately on each training split, with disjoint sentence roles."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
import numpy as np
from dialogue_credit import fit_tree,apply_tree
from trace_text import BASIS,train,predict
from trace_state import pack_tree,Tree
from trace_source import rows
from mixed_source import PLAN,HERE,check,digest,dump,put,roles
from count_fit import proposals
from stack_live import Stack


def data(words):
    return [[i,0,i,0,[],text] for i,text in enumerate(words)]


def pad(tree):
    # Replicate the last leaf as two equal children without changing any values.
    count=0
    for t in tree["trees"]:
        check(1<=len(t)<=29 and len(t)%2==1,"size")
        while len(t)<29:
            stop=len(t)
            v=t[-1]
            check(len(v)==1,"last node is a leaf")
            t[-1]=[0,0.0,stop,stop+1]
            t.extend([v[:],v[:]])
            count+=1
    return count


def run(assembly,domain,src,dest):
    reference=HERE/("mixed_"+domain+"_train.json")
    q=json.loads(reference.read_bytes())
    check(q["dataset"]==domain and q["plan"]==PLAN and q["part"]=="train","fixed split")
    check(q["source"]==digest(HERE/"mixed_source.py"),"extractor")
    check(all(q[k]==digest(src/k/"items") for k in ("free","judge")),"input files")
    words=[s for _,s in rows(src/"free"/"items")]
    labels=[y for _,y in rows(src/"judge"/"items")]
    flags=roles(words)
    check(len(words)==len(labels)==q["rows"],"denominator")
    vocab=sorted({a for y in labels for a in y})
    check(len(vocab)=={"MixSNIPS":7,"MixATIS":17}[domain],"vocabulary")
    fitted=[v for v,a in zip(words,flags,strict=True) if not a]
    targets=np.array([[int(k in y) for k in vocab] for y,a in zip(labels,flags,strict=True) if not a],dtype=np.int8)
    dest.mkdir(mode=0o700)
    free=train("free",data(fitted),[[]]*len(fitted),targets,dest/"free.bin")
    meta=dict(free=free,features=BASIS,source=digest(HERE/"trace_text.py"),vocabulary=vocab)
    remaining=[w for w,a in zip(words,flags,strict=True) if a]
    truth=[tuple(y) for y,a in zip(labels,flags,strict=True) if a]
    base,scores=predict(dest,meta,"free",data(remaining),[[]]*len(remaining))
    delta=[]
    pairs=[]
    features=[]
    hits=[]
    for text,goal,guess,v in zip(remaining,truth,base,scores,strict=True):
        original=tuple(guess)
        for ans,row in proposals(vocab,0,text,0,guess,v):
            correct=int(ans==goal)
            hits.append(correct)
            features.append(row)
            if ans!=original:
                pairs.append(row)
                delta.append(correct-int(original==goal))
    stats={}
    api=Stack(assembly)
    try:
        for name,x,y in (("pair",pairs,delta),("exact",features,hits)):
            raw=fit_tree(x,y)
            before=apply_tree(raw,x)
            tree=deepcopy(raw)
            repeated=pad(tree)
            check(np.array_equal(before,apply_tree(tree,x)),"leaf replication")
            q64=pack_tree(tree)
            engine=Tree(api,tree)
            maximum=0.0
            mismatches=0
            for row,f in zip(x,before,strict=True):
                fixed,sign=engine.evaluate(row)
                maximum=max(maximum,abs(f-q64["factor"]*fixed/(1<<64)))
                mismatches+=int(sign!=int(f>0))
            engine.verify()
            check(maximum<1e-11 and mismatches==0,"unmodified tree")
            path=dest/(name+".json")
            put(path,dump(dict(raw=raw,stored=tree)))
            stats[name]=dict(sha=digest(path),pack=q64,replicated=repeated,counts=dict(Counter(y)),
                             max_float_gap=float(maximum),original_sign_changes=mismatches)
    finally:
        api.close()
    inputs=("mixed_fit.py","mixed_source.py","trace_text.py","dialogue_text.py","trace_state.py",
            "count_fit.py","dialogue_credit.py","forest_live.py","stack_live.py")
    return dict(plan=PLAN,training=digest(reference),domain=domain,policy=stats,model=meta,
                sizes=dict(fit=len(fitted),A=len(remaining)),code={k:digest(HERE/k) for k in inputs})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2],*map(Path,sys.argv[3:])),sort_keys=True,indent=2))
