"""Independent passive observation adapter. No answers, history strings or app IDs."""
from dataclasses import dataclass
from functools import lru_cache
import json
import re
import unicodedata
from partition import field

WINS=re.compile(r"^windows \{\n(.*?)^\}",re.M|re.S)
NODES=re.compile(r"^    nodes \{\n(.*?)^    \}",re.M|re.S)
BOX=re.compile(r"^ +bounds_in_screen \{\n(.*?)^ +\}",re.M|re.S)
DIMS=re.compile(r"^ +(left|top|right|bottom): (-?\d+)$",re.M)
PROPS=re.compile(r"^      (text|content_description|hint_text|tooltip_text|depth|class_name|is_password|is_clickable|is_editable|is_checkable): ([^\n]+)",re.M)


@dataclass(frozen=True)
class Object:
    box:tuple
    hit:bool
    role:str
    titles:tuple

    def representation(self):
        return self.box,self.hit,self.role,self.titles


@dataclass(frozen=True)
class Input:
    request:str
    bounds:tuple
    nodes:tuple

    def representation(self):
        return self.request,self.bounds,[n.representation() for n in self.nodes]


def size(b):
    return max(0,b[2]-b[0])*max(0,b[3]-b[1])


def within(b,p):
    return b[0]<=p[0]<b[2] and b[1]<=p[1]<b[3]


def bounds(s):
    g=BOX.search(s)
    a={k:int(v) for k,v in DIMS.findall(g[1])} if g else {}
    return tuple(a.get(k,0) for k in ("left","top","right","bottom"))


def string(s):
    try:
        return json.loads(s)[:200] if s.startswith('"') else ""
    except ValueError:
        return ""


def kind(a):
    name=string(a.get("class_name","")).casefold()
    if a.get("is_editable")=="true" or "edittext" in name:
        return "field"
    if a.get("is_checkable")=="true" or "switch" in name:
        return "switch"
    return next((w for w in ("button","tab","menu","image","link") if w in name),"text")


def observe(row):
    q=field(row,"instruction")
    screen=field(row,"screen_description")
    active=[m[1] for m in WINS.finditer(screen) if "\n  is_active: true" in m[1]]
    if len(active)!=1:
        return Input(q,(0,0,0,0),())
    win=active[0]
    frame=bounds(win.split("  tree {",1)[0])
    groups={}
    stack=[]
    for match in NODES.finditer(win):
        body=match[1]
        attrs=dict(PROPS.findall(body))
        depth=int(attrs.get("depth","0"))
        while stack and stack[-1][0]>=depth:
            stack.pop()
        b=bounds(body)
        b=(max(b[0],frame[0]),max(b[1],frame[1]),min(b[2],frame[2]),min(b[3],frame[3]))
        if not 0<4*size(b)<=size(frame) or attrs.get("is_password")=="true":
            continue
        role=kind(attrs)
        active=attrs.get("is_clickable")=="true"
        if active:
            stack.append((depth,b,role))
        else:
            for _,parent,typ in reversed(stack):
                if parent[0]<=b[0] and parent[1]<=b[1] and parent[2]>=b[2] and parent[3]>=b[3]:
                    b,role,active=parent,typ,True
                    break
        record=groups.setdefault(b,[active,role,{}])
        if active:
            record[:2]=[True,role]
        for key in ("text","content_description","hint_text","tooltip_text"):
            s=string(attrs.get(key,"")).strip()
            if s:
                record[2][s]=None
    return Input(q,frame,tuple(Object(b,v,r,tuple(z)) for b,(v,r,z) in groups.items() if z))


@lru_cache(maxsize=32768)
def tokens(s):
    return tuple(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold()))
