"""Programmed relation weights and four dual-rate event traces, plus exact integer ablation."""
from view_events import WEIGHTS as P,WORDS
from event import Arithmetic,Q,State,decide,check
from score import DONE

ARMS=("hia","integer","v1","static","no_wait","no_progress","no_finish","wide_start","eager_end","dictionary","stop")
ZERO=(0,0)
WAIT=("wait",None)


class Motor:
    def __init__(self):
        self.ops=Arithmetic()
        self.mask={}
        self.products=0
        self.transitions=0

    def weighted(self,key,features,live):
        w=P[key]
        f=tuple(map(int,features))
        check(len(w)==len(f),"width")
        raw=sum(v*j for v,j in zip(f,w))
        if not live:return raw
        k=key,f
        if k not in self.mask:
            total=0
            for v,j in zip(f,w):
                check(v in (0,1) and abs(j)<=4096,"domain")
                x=self.ops.native(0,abs(j)<<12,v<<12)
                total+=int(x)*(1 if j>0 else -1)
                self.products+=1
            self.mask[k]=total
        check(raw==self.mask[k],"native mismatch")
        return self.mask[k]

    def update(self,state,fired,live):
        out=[]
        for a,x in zip(P["rates"],state):
            pulse=Q*int(fired)
            y=(x*(Q-a)+pulse*a)//Q
            if live:
                native=int(self.ops.native(x,pulse,a))
                check(native==y,"clock")
                self.transitions+=1
                y=native
            out.append(y)
        return tuple(out)


class Stage:
    def __init__(self):
        self.z={k:ZERO for k in P["event_keys"]}
        self.previous=""
        self.old_labels=frozenset()
        self.old_heading=frozenset()
        self.object=frozenset()

    def active(self,channel):
        f,s=self.z[channel]
        return f>=Q//8 and s>=Q//16

    def update(self,motor,event,focus,screen,arm):
        if arm=="static":return
        live=arm=="hia"
        self.z={k:motor.update(v,event==k,live) for k,v in self.z.items()}
        self.previous=screen.digest
        self.old_labels=screen.labels
        self.old_heading=screen.static
        if event=="focus":self.object=focus
        elif event in ("launch","finish") or not self.active("focus"):self.object=frozenset()


def literal(job,screen):
    options=set()
    for box,role,titles in screen.symbols:
        for t in titles:
            if set(t)==job.aims:options.add(box)
    return ("click",next(iter(options))) if len(options)==1 else None

def route(job,s,stage,score,step,changed,current,waiting,arm):
    remaining=job.aims
    pool={}
    relation={}
    seen=stage.object if step else frozenset()
    for box,role,names in s.symbols:
        for title in names:
            keys=frozenset(title)-WORDS["filler"]
            overlap=remaining&keys
            specific=bool(overlap&WORDS["specific"])
            exact=bool(remaining and keys==remaining)
            search=bool(job.search and "search" in keys)
            create=bool(job.create and keys.intersection({"create","add"}) and specific)
            menu=bool(remaining.intersection({"settings","theme","dark","notification","language","profile"}) and
                      not s.labels.intersection(remaining) and
                      (keys=={"menu"} or set(title)=={"more","options"}))
            used=bool(step and seen and keys&seen)
            if not (overlap or menu or create or search):continue
            direct=bool(overlap and (job.read or job.create) and (specific or exact))
            acquired=bool((current or waiting) and not s.legacy.home)
            denial=role=="field" and not search or not acquired and not exact
            if arm=="no_progress":
                search=create=menu=direct=used=False
            bits=(bool(overlap),len(overlap)>=2,direct,exact,current,waiting,
                  changed and bool(keys-stage.old_labels),search,create,menu,
                  used,not current and not waiting,s.legacy.home,denial)
            points=score("route",bits)
            if points>pool.get(box,-1000):
                pool[box]=points
                relation[box]=keys
    ranked=sorted(pool,key=pool.get,reverse=True)
    if not ranked or pool[ranked[0]]<P["route_threshold"]:return None,None
    if len(ranked)>1 and pool[ranked[0]]-pool[ranked[1]]<P["margin"]:return None,None
    return ("click",ranked[0]),relation[ranked[0]]


def step(motor,job,s,stage,arm):
    g=job.old
    if g.risk:return None
    def score(key,features):return motor.weighted(key,features,arm=="hia")
    current=bool(g.app and g.app==s.legacy.current)
    opening=bool(g.app and s.legacy.current and not current)
    launch=stage.active("launch")
    press=stage.active("focus")
    transition=bool(stage.previous and stage.previous!=s.digest)
    if arm=="dictionary":
        return ("open_app",g.app) if opening and s.legacy.home else literal(job,s)
    bits=(bool(g.app),opening,s.legacy.home,g.width==1,g.launch,g.app in s.legacy.visible,
          launch,press,not opening)
    start=score("entry",bits)>=P["entry_threshold"]
    if arm=="wide_start":start=opening and not launch and not press
    pending=stage.z["launch"][0]>=Q//2 and not press
    busy_bits=(pending,s.buttons==0,s.buttons==1,s.busy,s.empty,
               stage.active("settle"),not pending)
    wait=score("wait",busy_bits)>=P["wait_threshold"] and arm!="no_wait"
    tap,keyset=route(job,s,stage,score,press,transition,current,launch,arm)
    visible=bool(job.aims and job.aims<=s.labels)
    heading=bool((job.aims&s.static)-stage.old_heading)
    ready=(job.simple and launch and current) or (visible and heading and job.read)
    final=(launch or press,current,transition,job.simple,visible,job.read,heading,press,
           s.empty or s.busy,job.modify,not ready or not transition or not current or not (press or launch))
    done=score("end",final)>=P["end_threshold"] and arm not in ("no_finish","no_progress")
    if arm=="eager_end" and current and (launch or press):done=True
    if start:choice,event=("open_app",g.app),"launch"
    elif wait:choice,event=WAIT,"settle"
    elif done:choice,event=DONE,"finish"
    elif tap:choice,event=tap,"focus"
    else:choice,event=None,"idle"
    stage.update(motor,event,keyset if event=="focus" else frozenset(),s,arm)
    return choice


def episode(motor,job,frames):
    answers={}
    previous=None
    for t,s in sorted(frames.items()):
        if previous is None or t!=previous+1:
            states={a:Stage() for a in ARMS}
            old=State()
        previous=t
        proposals={}
        for a in ARMS:
            if a=="stop":proposals[a]=None
            elif a=="v1":proposals[a]=decide(motor.ops,job.old,s.legacy,old,False)["hia"]
            else:proposals[a]=step(motor,job,s,states[a],a)
        check(proposals["hia"]==proposals["integer"] and vars(states["hia"])==vars(states["integer"]),"control")
        answers[t]=proposals
    return answers
