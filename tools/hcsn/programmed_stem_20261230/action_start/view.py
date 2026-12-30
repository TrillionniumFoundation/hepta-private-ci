"""Only a high-level request and the first accessibility tree."""
import sys,json,re,unicodedata
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"action_select"
sys.path.insert(0,str(BASE))
from decode import check,many,one,text,fields,window,rect,clip,size,prefixes,records
from fetch import sha
from selector import tokens,span

def frame0(raw):
    m={}
    for entry in many(one(memoryview(raw),1),1):
        key=bytes(one(entry,1))
        if key in (b"goal",b"accessibility_trees"):
            check(key not in m,"duplicate field")
            # Extract exactly the first element. Other array content never enters this function.
            f=next(fields(one(one(entry,2),1)))
            check(f[0]==1,"first field")
            m[key]=f[1]
    return text(m[b"goal"]),m[b"accessibility_trees"]


def current(tree):
    states=[dict(fields(w)) for w in many(tree,1)]
    active=[s for s in states if s.get(8) and 11 in s]
    if len(active)!=1:
        return "",(),False
    w=active[0]
    pkg=Counter()
    for a in many(w[11],1):
        node=dict(fields(a))
        if node.get(23) and node.get(6):
            name=text(node[6]).casefold()
            pkg[name]+=1
    items=pkg.most_common(1)
    tag=items[0][0] if items else ""
    label=tokens(text(w.get(5,b"")))
    # A visible launcher package is evidence for the home screen, not an installed-app registry.
    home=any(v in tag for v in ("launcher","quickstep","nexuslauncher","homeactivity"))
    return tag,label,home


def agree(a,b):
    fold=lambda s:unicodedata.normalize("NFKC",s).strip().casefold()
    return bool(fold(a)) and fold(a)==fold(b)
