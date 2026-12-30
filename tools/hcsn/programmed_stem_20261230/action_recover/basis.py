"""Observation-only geometry. Extend only by real rectangles in the current tree."""
import math
from pathlib import Path
import re
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"action_history"))
from reader import observe,NODES, WINS, PROPS, bounds, kind, string, size, within,tokens
from partition import field,check,digest,pack

TRACKS=("old","click","active","text","graphic")
FLAGS=re.compile(r"^      (is_focusable|is_long_clickable|is_scrollable): true$",re.M)


def center(b):
    return ((b[0]+b[2]-1)//2,(b[1]+b[3]-1)//2)


def clip(b,f):
    return max(b[0],f[0]),max(b[1],f[1]),min(b[2],f[2]),min(b[3],f[3])


def distance2(a,b):
    return (a[0]-b[0])**2+(a[1]-b[1])**2


def marked(b,p,f,percent):
    return within(b,p) and distance2(center(b),p)*10000<=percent**2*distance2(f[:2],f[2:])


def contains(a,b):
    return a[0]<=b[0] and a[1]<=b[1] and a[2]>=b[2] and a[3]>=b[3]


def collect(row):
    original=observe(row)
    win=original.bounds
    area=size(win)
    old={n.box:(n.role,n.titles) for n in original.nodes if n.hit}
    proposals={b:(0,k,list(t),0) for b,(k,t) in old.items()}
    labels=[(n.box,n.titles) for n in original.nodes]
    if not area:
        return original,[],labels
    active=[m[1] for m in WINS.finditer(field(row,"screen_description")) if "\n  is_active: true" in m[1]]
    check(len(active)==1,"active frame")
    hidden=-1
    for match in NODES.finditer(active[0]):
        body=match[1]
        props=dict(PROPS.findall(body))
        depth=int(props.get("depth","0"))
        if hidden>=0:
            if depth>hidden:
                continue
            hidden=-1
        if props.get("is_password")=="true":
            hidden=depth
            continue
        b=clip(bounds(body),win)
        if b in old or not 0<4*size(b)<=area:
            continue
        flags=set(FLAGS.findall(body))
        title=tuple(s for k in ("text","content_description","hint_text","tooltip_text")
                    if (s:=string(props.get(k,"")).strip()))
        typ=kind(props)
        if props.get("is_clickable")=="true":
            stage=1
        elif flags & {"is_focusable","is_long_clickable"} or props.get("is_editable")=="true" or props.get("is_checkable")=="true":
            stage=2
        elif title:
            stage=3
        elif typ in ("button","image","switch","tab","link","menu","field"):
            stage=4
        else:
            continue
        if b not in proposals or stage<proposals[b][0]:
            proposals[b]=(stage,typ,list(title),depth)
    # Stable order based exclusively on source attributes and candidate position.
    def order(pair):
        b,(s,k,t,d)=pair
        # Give equal priority to all explicit click targets, without reading labels.
        return (max(1,s), k not in ("field","button","switch","tab"), size(b), b[1], b[0], b[2], b[3])
    items=[(b,s,k,t) for b,(s,k,t,d) in sorted(proposals.items(),key=order)]
    return original,items,labels
