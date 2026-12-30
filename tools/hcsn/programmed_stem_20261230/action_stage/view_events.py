"""Anonymised task-local events. No training, commands, completed steps or expected labels."""
from split import HERE,key,field,tokens
from event import languages,Screen,RISK,SENSITIVE,NAV,VISIBLE,observe,named
from dataclasses import dataclass
import json,re

WEIGHTS=json.loads((HERE/"WRITES.json").read_bytes())
WORDS={k:frozenset(v.split()) for k,v in WEIGHTS["words"].items()}
SYNONYMS={t:group[0] for group in WEIGHTS["synonyms"] for t in group}

@dataclass(frozen=True,slots=True)
class Job:
    old:object
    body:tuple
    aims:frozenset
    read:bool
    simple:bool
    search:bool
    create:bool
    modify:bool
    title:bool

@dataclass(frozen=True,slots=True)
class Panel:
    legacy:object
    symbols:tuple
    labels:frozenset
    static:frozenset
    busy:bool
    empty:bool
    sparse:bool
    buttons:int
    digest:str


def request(text):
    g=languages(text)[0]["en"]
    words=g.seq
    title=named(words)
    # Remove the named application span only, not a repeated object of the same name.
    parts=words
    if title:
        for k in range(len(words)-len(title)):
            if words[k:k+len(title)]==title and words[k+len(title)] in ("app","application"):
                parts=words[:k]+words[k+len(title)+1:]
                break
    body=tuple(SYNONYMS.get(x,x) for x in parts)
    aims=frozenset(body)-WORDS["ignore"]
    action=set(parts)
    return Job(g,body,aims,bool(action&WORDS["read"]),not aims,bool(action&WORDS["search"]),
               bool(action&WORDS["create"]),bool(action&WORDS["modify"]),bool(title))


def panel(row,job):
    active=tokens(field(row,"active_application"))
    home=active in (("home",),("home","screen"),("launcher",),("pixel","launcher"))
    if job.old.risk:
        return Panel(Screen(False,"",frozenset(),(),False),(),frozenset(),frozenset(),False,True,True,0,"")
    x=observe(row)
    titles=set()
    items=[]
    options=[]
    static=set()
    labels=set()
    for b in x.nodes:
        used=set()
        names=set()
        for label in b.titles:
            if SENSITIVE.search(label):continue
            t=tokens(label)
            if not 1<=len(t)<=5 or set(t)&RISK:continue
            if b.hit:
                titles.add(key(t))
                if set(t)<=VISIBLE and set(t)&NAV:used.add(t)
            canonical=tuple(SYNONYMS.get(s,s) for s in t)
            overlap=set(canonical)&job.aims
            known=set(canonical)&WORDS["public"]
            labels.update(overlap|known)
            if not b.hit:
                static.update(overlap|known)
            elif (overlap or known) and len(t)<=4 and set(canonical)<=(job.aims|WORDS["public"]|WORDS["filler"]):
                names.add(canonical)
        if b.hit and names:
            options.append((b.box,b.role,tuple(sorted(names))))
        for t in sorted(used):items.append((t,b.box,b.role))
    clock={key((t,)) for t in ("clock","stopwatch","timer")}<=titles
    original=Screen(home,key(active),frozenset({job.old.app} & titles),tuple(items),clock)
    return Panel(original,tuple(options),frozenset(labels),frozenset(static),
                 "ProgressBar" in field(row,"screen_description"),not x.nodes,len(x.nodes)<=2,
                 field(row,"screen_description").count("is_clickable: true"),
                 key((original.current,sorted(titles),sorted(static),len(x.nodes))))
