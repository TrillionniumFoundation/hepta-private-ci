"""Offline one-step proposal from an instruction and a currently visible tree."""
from functools import lru_cache
import math
import re
import unicodedata

from . import action_extract
import hia_action
from pixel_policy import WEIGHTS,THRESHOLD

MODES=("compact","direct","words","first")
FILLERS=set("please on it in into a an the of icon symbol button tab menuitem labelled labeled located corner screen tile option section category from underneath bar box field named to at near and my your for app application popup with should shown item page select choose go this that now".split())
MAP={"settings":"setting","preferences":"setting","stats":"insights","statistics":"insights",
     "overflow":"more","options":"more","dots":"more","ellipsis":"more","dismiss":"close",
     "exit":"close","cross":"close","cancel":"close","x":"close","plus":"add","magnifying":"search",
     "hamburger":"menu","tick":"done","checkmark":"done","trash":"delete","bin":"delete",
     "compose":"create","starred":"favorite","favourite":"favorite","favorites":"favorite",
     "profile":"account","picture":"photo","image":"photo","mic":"microphone","backward":"back"}
ORDINALS="first second third fourth fifth sixth seventh eighth ninth tenth".split()


def normalize(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())


def words(s,clean=True):
    tokens=re.findall(r"[^\W_]+",normalize(s))
    if not clean:
        return tokens
    result=[]
    for word in tokens:
        if word in FILLERS or word in ("right","left","bottom","upper","lower","top","side","hand","three","vertical","horizontal"):
            continue
        w=MAP.get(word,word)
        if w.endswith("s") and len(w)>5 and not w.endswith(("ss","us","is")):
            w=w[:-1]
        if not result or result[-1]!=w:
            result.append(w)
    return result


def parse(d):
    s=d["instruction"].strip()
    low=normalize(s)
    active=any(n["enabled"] and (n["clickable"] or n["editable"]) for n in d["nodes"])
    if not active or re.match(r"^(?:please )?(?:wait|pause|allow .*load)",low):
        return "wait",None
    if re.search(r"^(?:(?:navigate|head|go|come|move) (?:back\b|to (?:the )?previous)|back\b|return to (?:the )?(?:last|previous)|(?:tap|press) (?:the )?(?:device |system |phone )?back button)",low):
        return "navigate_back",None
    if re.search(r"^(?:go|navigate|return) (?:back )?(?:to )?(?:the )?home(?: screen)?[.!]?$",low):
        return "navigate_home",None
    if re.match(r"^(?:please )?(?:swipe|scroll|slide|drag|flick)\b",low):
        axis=re.search(r"\b(up|down|left|right|top|bottom|upward|downward|upwards|downwards)\b",low)
        if not axis:
            return None,None
        v=axis[1].replace("wards","").replace("ward","")
        if v in ("top","bottom"):
            v={"top":"up","bottom":"down"}[v]
        elif low.startswith(("swipe","slide","drag","flick")) and "from " not in low:
            v={"left":"right","right":"left","up":"down","down":"up"}[v]
        return "scroll",v
    if re.match(r"^(?:please )?(?:type|input|enter|write|fill|key in|insert|paste)\b",low):
        quoted=re.search(r'["“]([^"”]+)["”]',s) or re.search(r"(?:^|\s)'([^']+)'(?:$|[\s.])",s)
        if quoted:
            return "input_text",quoted[1]
        payload=re.sub(r"(?i)^(?:please )?(?:type|input|enter|write|fill|key in|insert|paste)\s+(?:in )?(?:the )?(?:(?:words?|text|phrase|query|keyword|message|name|number|email id|email address|email|id)\s*:?\s+)?","",s)
        payload=re.split(r"(?i)\s+(?:in(?:to)?|on|to) (?:the |a |this )|\s+(?:and )?(?:tap|click|press|hit) ",payload)[0]
        return ("input_text",payload.strip().rstrip(".")) if payload else (None,None)
    if re.match(r"^(?:please )?(?:open|launch|start|run|access)\b",low):
        app=re.sub(r"(?i)^(?:please )?(?:open|launch|start|run|access)\s+(?:up )?(?:the )?","",s)
        app=re.split(r"(?i)\s+(?:app(?:lication)?|on your|from|by|and then)\b",app)[0].strip(' ."‘’“”')
        if re.search(r"\b(?:app|application)\b",low) or not any(normalize(n["text"])==normalize(app) for n in d["nodes"]):
            return ("open_app",app) if app else (None,None)
    verb="long_press" if re.search(r"\blong[- ](?:click|press|tap)|\bhold\b",low) else "click"
    return verb,None


def goal(q):
    text=normalize(q)
    text=re.sub(r"^(?:(?:please |long[- ]|double )*(?:tap|click|press|touch|select|hit|open|hold|choose|pick|go to|find|navigate to|look for|check|tick|turn on|turn off))\s*(?:and hold )?(?:on )?","",text)
    text=re.split(r"\s+(?:to (?:view|access|open|send|add|unmark|mark|see|enable|change|check|create)|in order to|and then|located |which is |that is |(?:at|on|in) the (?:left|right|top|upper|lower|bottom|middle|center)|towards the )",text)[0]
    text=re.sub(r"^(?:the )?(?:three|3) (?:vertical |horizontal )?dots?", "more",text)
    if re.search(r"\b(?:more|overflow)\b",text):
        text=re.sub(r"\b(?:next to|of|for)\b"," ",text)
    return words(text)


def geometry(n,w,h):
    x,y,r,b=n["bounds"]
    return ((x+r)/(2*w),(y+b)/(2*h),((r-x)*(b-y))/(w*h))


def candidates(d):
    nodes=d["nodes"]
    parent={j:i for i,n in enumerate(nodes) for j in n["children"]}
    for i,n in enumerate(nodes):
        if not n["enabled"]:
            continue
        target=i
        for _ in range(4):
            if nodes[target]["clickable"] or nodes[target]["editable"] or target not in parent:
                break
            ancestor=parent[target]
            if geometry(nodes[ancestor],d["width"],d["height"])[2]>.30:
                break
            target=ancestor
        label=[v for v in (n["text"],n["description"],n["hint"]) if v]
        if n["editable"]:
            label.extend(("input","search"))
        yield i,target,label


def features(d):
    q=normalize(d["instruction"])
    nodes=d["nodes"]
    w,h=d["width"],d["height"]
    target=goal(q)
    edit=bool(re.search(r"input|text (?:field|box)|search (?:field|box|bar)|type here",q))
    ordinal=next((i for i,t in enumerate(ORDINALS) if t in target),None)
    target=[t for t in target if t not in ORDINALS]
    topic=set(target)
    position=[s for s in ("top","bottom","left","right") if re.search(r"\b"+s+r"\b",q)]
    editable=[i for i,n in enumerate(nodes) if n["editable"] and n["enabled"]]
    focus=editable[ordinal] if edit and ordinal is not None and ordinal<len(editable) else None
    for i,j,labels in candidates(d):
        n=nodes[j]
        x,y,area=geometry(n,w,h)
        if area>.60:
            continue
        click=int(n["clickable"] or n["long_clickable"] or n["editable"])
        act=int(n["class_name"].endswith(("Button","EditText","Switch","CheckBox","Tab")))
        rank=min(92,j//3)
        direction={"left":x<.4,"right":x>.6,"top":y<.3,"bottom":y>.7}
        loc=sum(direction[z] for z in position)
        bad=sum(not direction[z] for z in position)
        sel=int(focus==i or (edit and n["editable"] and focus is None and len(editable)==1))
        for label in labels or [""]:
            toks=words(label)
            group=set(toks)
            common=len(topic&group)
            score=int(topic==group and bool(topic))
            if not common and not sel:
                continue
            sub=int(bool(target) and (" "+" ".join(target)+" ") in (" "+" ".join(toks)+" "))
            row=(score,100*common//max(1,len(topic)),100*common//max(1,len(group)),sub,
                 click,act,sel,int(loc>=1),int(loc>=2),int(bool(n["text"])),min(3,bad),
                 int(edit and focus is not None and focus!=i),int(area>.25),rank)
            yield j,row


@lru_cache(maxsize=1)
def compact():
    return action_extract.open_model("0.1B")


def choose(d,mode):
    if mode=="first":
        return next((i for i,n in enumerate(d["nodes"]) if n["enabled"] and n["clickable"]),None)
    if mode=="words":
        q=set(words(d["instruction"],False))
        rows=[]
        for i,j,labels in candidates(d):
            for label in labels:
                t=set(words(label,False))
                if q&t:
                    rows.append((len(q&t)/len(q|t),-j))
        return -max(rows)[1] if rows else None
    pairs=list(features(d))
    if not pairs:
        return None
    if mode=="compact":
        raw,_=compact().predict("android",[f for _,f in pairs])
    elif mode=="direct":
        raw=[sum(x*y for x,y in zip(f,WEIGHTS,strict=True)) for _,f in pairs]
    else:
        raise ValueError("unknown readout")
    scores={}
    for (j,_),value in zip(pairs,raw,strict=True):
        bounds=tuple(d["nodes"][j]["bounds"])
        scores[bounds]=max(scores.get(bounds,(-10**6,j)),(int(value),j))
    ordered=sorted(scores.values(),reverse=True)[:64]
    ix,_=hia_action.choose([[v] for v,_ in ordered],[1],THRESHOLD,1)
    return None if ix<0 else ordered[ix][1]


def predict(d,mode="compact"):
    kind,arg=parse(d)
    if kind is None:
        return None
    ret={"action_type":kind}
    if kind in ("click","long_press"):
        i=choose(d,mode)
        if i is None:
            return None
        l,t,r,b=d["nodes"][i]["bounds"]
        ret.update(x=(l+r)//2,y=(t+b)//2)
    if arg is not None:
        ret[{"scroll":"direction","open_app":"app_name","input_text":"text"}[kind]]=arg
    return ret
