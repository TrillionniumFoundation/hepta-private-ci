"""Hand-written relation between an utterance and genuine geometry. No action labels."""
import json
import re
from basis import HERE, center, size, tokens
from partition import check
import sys
sys.path.insert(0,str(HERE.parent))
from hia_theta import _native_lerp

MODEL=json.loads((HERE/"WEIGHTS.json").read_bytes())
NEW,OBJECTS,GENERIC,FAB,TOGGLE,DIRECTION=(set(MODEL[k].split()) for k in
    ("new_verbs","objects","generic","fab_names","toggle","direction"))
CONTRAST=[t.split() for t in MODEL["contrasts"]]
QUOTES=re.compile(r'''["“'‘]([^"”'’]{1,100})["”'’]''')
ARMS=("main","direct","old","new_only","no_geometry","low","static_title","static_command","static_shape","forced","stop")


def select(scores,threshold,margin):
    if not scores:
        return -1
    best=max(scores)
    if best<threshold:
        return -1
    winner=scores.index(best)
    if any(best-v<margin for j,v in enumerate(scores) if winner!=j):
        return -1
    return winner


def terms(q):
    return set(q)-GENERIC


def evidence(view,items,labels):
    query=tokens(view.request)
    q=set(query)
    quoted={tokens(m) for m in QUOTES.findall(view.request)}
    mobile_set=bool(q&NEW and q&OBJECTS)
    switch=bool(q&TOGGLE)
    x0,y0,x1,y1=view.bounds
    width,height=max(x1-x0,1),max(y1-y0,1)
    for box,source,typ,titles in items:
        x,y=center(box)
        u,v=(x-x0)/width,(y-y0)/height
        w,h=box[2]-box[0],box[3]-box[1]
        square=.075<=w/width<=.22 and .72<=w/h<=1.4
        bottom_right=.74<=u<.99 and .64<=v<.965
        words=[tokens(t) for t in titles if tokens(t)]
        all_words=set(word for title in words for word in title)
        hit_fab=bool(all_words&FAB)
        anchor=bool(terms(all_words)) and any(terms(t) and terms(t)<=q for t in words)
        quoted_match=any(t in quoted for t in words)
        # Only for toggle-like controls, never attach arbitrary distant labels.
        aligned=False
        if switch and typ=="switch":
            for r,alternatives in labels:
                if r==box or r[2]>box[0] or box[0]-r[2]>.65*width:
                    continue
                if not r[1]<=y<r[3]:
                    continue
                if any(terms(tokens(t)) and terms(tokens(t))<=q for t in alternatives):
                    aligned=True
                    break
        left=("left" in q and u<.25) or ("right" in q and u>.75)
        vert=(bool(q&{"top","upper"}) and v<.25) or (bool(q&{"bottom","lower"}) and v>.75)
        position=left and vert
        opposite=any((a in q and b not in q and b in all_words and a not in all_words) or
                     (b in q and a not in q and a in all_words and b not in all_words)
                     for a,b in CONTRAST)
        icon=typ in ("button","image")
        add=mobile_set and (hit_fab or not words)
        tog=switch and typ=="switch"
        role=(icon and (add or position or quoted_match)) or tog
        mismatch=bool(words) and not (hit_fab or anchor or quoted_match or aligned)
        features=(add,add and square,add and bottom_right,add and hit_fab,tog,aligned,
                  anchor,position,role,opposite,mismatch,10*size(box)>size(view.bounds),quoted_match)
        title_score=max((len(t)*2+int(t in quoted)*20 for t in words if t in quoted or
                         (terms(t) and terms(t)<=q and len(t)>=2)),default=0)
        command=quoted_match or any(len(t)>=2 and terms(t) and query[i:i+len(t)]==t
                      and query[i-1] in {"tap","choose","select","press","open","click"}
                      for t in words for i in range(1,len(query)-len(t)+1))
        shape=(add and square and bottom_right and not opposite) or (tog and aligned) or (position and icon)
        yield tuple(map(int,features)),title_score,int(command),int(shape)


class Model:
    def __init__(self):
        self.native=_native_lerp()
        self.calls=0

    def predict(self,view,items,labels):
        scores={k:[] for k in ARMS}
        for (b,s,_,_),(f,title,cmd,shape) in zip(items,evidence(view,items,labels),strict=True):
            check(s<=1 and len(f)==13,"candidates")
            native=direct=without=0
            for j,(x,w) in enumerate(zip(f,MODEL["weights"],strict=True)):
                check(x in (0,1) and 0<abs(w)<=4096,"domain")
                z=self.native(0,abs(w)<<12,x<<12)
                self.calls+=1
                native+=z if w>0 else -z
                direct+=x*w
                if j not in (1,2,5,7,11):
                    without+=x*w
            check(native==direct,"native disagreement")
            for arm,total in zip(ARMS,(native,direct,native if s==0 else -1000,native if s==1 else -1000,
                                       without,native,title,cmd,shape,native,-1000)):
                scores[arm].append(total)
        old_index=[i for i,item in enumerate(items) if item[1]==0][:64]
        old_idx=select([scores["old"][i] for i in old_index],MODEL["threshold"],MODEL["margin"])
        scores={k:v[:64] for k,v in scores.items()}
        out={k:select(z,MODEL["threshold"],MODEL["margin"]) for k,z in scores.items()}
        out["old"]=old_index[old_idx] if old_idx>=0 else -1
        out["low"]=select(scores["low"],MODEL["low_threshold"],MODEL["low_margin"])
        for arm in ("static_title","static_command","static_shape"):
            out[arm]=select(scores[arm],1,1)
        out["forced"]=select(scores["forced"],-500,0)
        check(out["main"]==out["direct"],"same law")
        return list(out.values())
