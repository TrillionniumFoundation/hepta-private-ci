"""Offline Android screen-prefix readout. Emits no OS events or text payloads."""
import re
import unicodedata

from policy import Trace, ThetaMemory, hia_action

# Coordinate order of a new action cell. One prior for the alignment of the
# action phrases and one row of signed integer weights per visible candidate.
WEIGHTS = (170, 3, 2, 85, 62, 25, 30, 15, 20, 8, -145, -335, -180, -1)
THRESHOLD = 190
KERNEL = ThetaMemory(backend="hia")
VERBS = (r"long[ -]press|press and hold|tap and hold|go to|turn (?:on|off)|"
         r"tap|click|press|hit|open|choose|select|pick|touch|launch|enable|"
         r"disable|toggle|visit|swipe|type|enter|input|check|uncheck")
STOP = set("a an and or the under from on of in at your my up to then finally next please icon button option there".split())
ALIAS = {
    "more":"more options", "more menu":"more options", "overflow":"more options",
    "three dots":"more options", "3 dots":"more options", "three vertical dots":"more options",
    "hamburger menu":"menu", "navigation menu":"menu", "side menu":"menu",
    "show navigation drawer":"menu", "open navigation drawer":"menu", "navigation drawer":"menu",
    "device settings":"settings", "phone settings":"settings", "system settings":"settings",
    "google chrome":"chrome", "google photos":"photos", "google maps":"maps",
    "google play store":"play store", "google drive":"drive", "google calendar":"calendar",
    "google mail":"gmail", "google messages":"messages", "play":"play store",
    "back arrow":"navigate up", "back":"navigate up", "plus":"add", "gear":"settings",
    "cog":"settings", "magnifying glass":"search", "bin":"trash", "manage timeline":"timeline",
    "wifi":"wi fi", "wifi networks":"wi fi", "do not disturb mode":"do not disturb",
}


def norm(text, phrase=False):
    words = re.findall("[a-z0-9]+", unicodedata.normalize("NFKC",text).casefold())
    words = [w for w in words if w not in STOP]
    if phrase and len(words)>1 and words[-1] in {"app","application"}:
        words.pop()
    return ALIAS.get(" ".join(words)," ".join(words))


def split(text):
    q = unicodedata.normalize("NFKC", text).casefold()
    q = re.sub(r"\b(?:your |the )?(?:device|phone)(?:'s|’s)\s+", "", q)
    q = re.sub(r"\b(?:your |the )?(?:device|phone|app|this|it) will [^.]*\.?", " ",q)
    q = re.sub(r"\b(?:at|in|near|from|to) (?:the )?(?:top|bottom|upper|lower|right|left)\b[^.,]*", " ",q)
    q = re.sub(r"\bunder [\"“][^\"”]*[\"”],?", " ",q)
    q = re.sub(r"\b(?:and )?then (?!("+VERBS+r")\b)", " tap ", q)
    q = re.sub(r"\b(?:and )?finally (?!("+VERBS+r")\b)", " tap ", q)
    starts = list(re.finditer(r"\b(?:"+VERBS+r")\b",q))
    if not starts:
        return [(2,norm(q,True))]
    out=[]
    for i,m in enumerate(starts):
        action=m.group()
        body=q[m.end():starts[i+1].start() if i+1<len(starts) else None]
        body=re.split(r"\.(?:\s|$)|[,;]\s*(?:and|then|finally)\b",body)[0]
        label=norm(body, True)
        if not label:
            continue
        verb=3 if action in {"type","input","enter"} else 4 if action=="swipe" else (
            7 if "hold" in action or "long" in action else 2)
        out.append((verb,label))
    return out


def fields(phrase, node):
    verb, desired=phrase
    label=norm(node["text"])
    a=set(desired.split())
    b=set(label.split())
    common=len(a & b)
    exact=int(bool(desired) and desired==label)
    region=int(bool(desired) and (" "+desired+" ") in (" "+label+" "))
    lexical=(exact,100*common//max(1,len(a)),100*common//max(1,len(b)),region)
    kind=node["type"]
    touch=(int(node["clickable"]), int(kind in (1,2,3,5,7,10)),int(verb==3 and kind==4))
    x=sum(node["x"])/2
    y=sum(node["y"])/2
    location=(int(desired=="menu" and x<.2 and y<.2),
              int(desired=="more options" and x>.8 and y<.2), int(kind==12))
    return lexical+touch+location


def align(phrases, screen, t, trace):
    # Monotonic progress is a prior. A skipped phrase can realign to the screen.
    rows=[]
    for node in screen:
        best=None
        for i,p in enumerate(phrases):
            if abs(i-t)>3:
                continue
            f=fields(p,node)
            if not (f[1] or f[6]):
                continue
            used=int(trace is not None and trace.seen(i))
            row=f+(abs(i-t),used,int(i<t),node["index"])
            val=sum(x*w for x,w in zip(row,WEIGHTS))
            if best is None or val>best[0]:
                best=(val,row,i,node["index"])
        if best is not None:
            rows.append(best)
    return rows


def read(instruction,screens,mode):
    phrases=split(instruction)
    if not screens or not 1<=len(phrases)<=31 or len(screens)>31:
        return None
    trace=None
    if mode!="reset":
        trace=Trace(mode,KERNEL)
        for step,nodes in enumerate(screens[:-1]):
            earlier=align(phrases,nodes,step,trace)
            if earlier:
                score,_,chosen,_=max(earlier,key=lambda r:r[0])
                if score>=THRESHOLD:
                    trace.tick(chosen)
    rows=align(phrases,screens[-1],len(screens)-1,trace)
    if not rows:
        return None
    # The prefilter changes no top-two scores and handles 93-slot screens.
    rows=sorted(rows,key=lambda r:-r[0])[:64]
    i,scores=hia_action.choose([r[1] for r in rows],WEIGHTS,THRESHOLD,1)
    if list(scores)!=[r[0] for r in rows]:
        raise ArithmeticError("HIA and host action scores differ")
    if i<0:
        return None
    return phrases[rows[i][2]][0],rows[i][3]


def predict(instruction,screens):
    return read(instruction,screens,"full")
