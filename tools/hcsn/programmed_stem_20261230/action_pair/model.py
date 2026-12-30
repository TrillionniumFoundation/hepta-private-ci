"""No launch authority. Bind only a visible title or a tightly delimited, properly capitalized phrase."""
from sources import *
from collections import Counter
from selector import Model,span,choose
import re
CONFIG=json.loads((DIR/"PARAMETERS.json").read_bytes())
TITLE=CONFIG["title_threshold"]
MARGIN=CONFIG["title_margin"]
VERBS=set(CONFIG["verbs"].split())
NEG=set(CONFIG["negative"].split())
GEN=set(CONFIG["generic"].split())
S=CONFIG["second"]
ARMS=("visible","extended","legacy","linguistic","exact_title","longest","capitalized","screen_only","stop")


def location(q,t):
    return [i for i in range(len(q)-len(t)+1) if q[i:i+len(t)]==t] if t else []


def proper(s):
    return any(x.isupper() for x in s)


def validate(s):
    return bool(s and len(s)<=52 and tokens(s) and not re.search(r"[\x00-\x1f/\\<>|=~$]",s))


class Head:
    def __init__(self):
        self.net=Model()
        self.calls=0
        self.legacy=Reader(Library())

    def score(self,features):
        z=0
        for w,x in zip(CONFIG["weights"],features,strict=True):
            x=int(x)
            check(x in (0,1),"bit")
            z+=self.net.op(0,abs(w)<<12,x<<12)*(1 if w>0 else -1)
            self.calls+=1
        check(z==sum(x*y for x,y in zip(CONFIG["weights"],features,strict=True)),"integer")
        return z

    def start(self,goal,tree):
        q=tokens(goal)
        package,label,home=current(tree)
        f,items=window(tree)
        name,marker=raw_name(goal)
        phrase=tokens(name)
        neg=bool(set(q)&NEG or re.search(r"n['’]t\b",goal.lower()))
        named=bool(home and name and not neg and not match(name,package,label))
        capital=bool(named and marker and proper(name) and len(phrase)<=3)
        surfaces=sorted(s for s in names(items) if validate(s))
        freq=Counter(tokens(s) for s in surfaces)
        scores=[]
        exact=[]
        longest=[]
        for surface in surfaces:
            t=tokens(surface)
            loc=location(q,t)
            suffix=any(q[i+len(t):i+len(t)+1] in (("app",),("application",)) for i in loc)
            lead=any(i and q[i-1] in VERBS for i in loc)
            full=bool(phrase and phrase==t)
            prefix=bool(phrase and span(phrase,t))
            duplicate=freq[t]>1
            generic=any(x in GEN for x in t) and not (suffix or full)
            f0=(bool(loc),suffix,full,prefix,proper(surface),len(t)>1,lead,surface in goal,
                generic or duplicate,neg,home,match(surface,package,label))
            z=self.score(f0)
            # Structural checks are distinct from the weighted per-title decision.
            ok=home and bool(loc) and not neg and not duplicate
            check(z<TITLE or not (neg or duplicate or match(surface,package,label)),"reject")
            scores.append(z if ok else -1000)
            exact.append(1 if ok and full else 0)
            longest.append(len(t) if ok else 0)
        def resolve(s,t,m):
            i=choose(s,t,m)
            return surfaces[i] if i>=0 else ""
        visible=resolve(scores,TITLE,MARGIN)
        ext=visible or (name if capital and max(scores,default=-1000)<TITLE else "")
        legacy=self.legacy.predict(goal,tree)[2][0]
        return (visible,ext,legacy[1] or "",name if not neg else "",resolve(exact,1,1),
                resolve(longest,1,1),name if capital else "",resolve(longest,1,1) if len(surfaces)==1 else "","")


def next_action(goal,proposed,tree):
    """Never read human instructions. Synchronous check of the currently observed window only."""
    pkg,wlabel,home=current(tree)
    f,items=window(tree)
    ready=bool(proposed and not home and pkg and match(proposed,pkg,wlabel))
    titles={tokens(s) for s in names(items)}
    q=set(tokens(goal))
    out=[]
    for b in items:
        allwords=set(x for s in b.names for x in tokens(s))
        # Require intent and an actual corresponding affordance.
        create=bool(q.intersection(S["create"].split()) and allwords.intersection(S["add"].split()))
        search=bool(q.intersection(S["find"].split()) and allwords.intersection(S["search"].split()))
        prefs=bool(q.intersection(S["setting"].split()) and allwords.intersection(S["setting"].split()))
        mention=any(len(tokens(s))>=2 and span(tokens(goal),tokens(s)) and
                    not span(tokens(proposed),tokens(s)) for s in b.names)
        eligible=b.role in ("button","image","tab","menu","field")
        risk=bool(allwords&{"send","buy","pay","delete","confirm","call","share","upload"})
        out.append(11*int(create or search or prefs)+12*int(mention)+3*int(eligible)-
                   36*int(b.selected or risk))
    target=choose(out,S["limit"],S["margin"])
    boxes=tuple(b.rect for b in items)
    direct=("click",target) if target>=0 else ("stay",-1)
    if not ready:
        guarded=("stay",-1)
    elif not boxes:
        guarded=("wait",-1)
    else:
        guarded=direct
    return ready,f,boxes,guarded,direct
