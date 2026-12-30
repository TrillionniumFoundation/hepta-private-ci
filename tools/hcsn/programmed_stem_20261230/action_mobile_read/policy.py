"""Query + current Android controls only. Never receives a record value as a target."""
import re,sys
from pathlib import Path
from collections import Counter
SEM=Path(__file__).resolve().parent.parent/"action_semantic_v2"
sys.path.insert(0,str(SEM))
from data import Input,Object,check
from head import W,evaluate,only


def decode(raw):
    nodes=[]
    for entry in raw.split("|"):
        role,enabled,title,*coords=entry.split(",")
        b=tuple(map(int,coords))
        check(role in ("B","T") and enabled in ("0","1") and 0<len(title)<80,"field")
        check(len(b)==4 and 0<=b[0]<b[2]<=480 and 0<=b[1]<b[3]<=700,"bounds")
        nodes.append(Object(b,role=="B" and enabled=="1","button" if role=="B" else "text",(title,)))
    check(1<=len(nodes)<=8 and nodes[0].role=="text","panel")
    return tuple(nodes)


class Controller:
    def __init__(self,arm,native):
        self.arm=arm
        self.native=native
        self.calls=self.moves=self.retries=self.products=0
        self.hops=[]
        self.visible=None

    def score(self,word):
        self.products+=1
        if self.arm=="direct":
            return sum(w for j,w in enumerate(W["weights"]) if word&(1<<j))
        self.calls+=1
        return self.native(word)

    def choose(self,query,page,tab,record):
        if page[0].titles[0]=="Time tools":
            x=Input(query,(0,0,480,700),page)
            return evaluate(x,self.score)[0]["navigation"]
        counts=Counter(z.titles[0].casefold() for z in page if z.role=="button")
        choices=[]
        for i,z in enumerate(page):
            title=z.titles[0].casefold()
            if z.role!="button":continue
            bits=(title!="back","read" in query.casefold().split(),title==record,
                  page[0].titles[0]==tab+" library",z.hit,z.role=="button",
                  title in ("delete","confirm","remove","yes"),counts[title]!=1)
            word=sum(int(v)<<j for j,v in enumerate(bits))
            live=self.score(word)>=W["threshold"]
            check(live==(all(bits[:6]) and not any(bits[6:])),"binding")
            if live:choices.append(i)
        return only(choices)

    def tap(self,send,n):
        check(n.hit and n.role=="button","refuse non-button")
        l,t,r,b=n.box
        x,y=(l+r)//2,(t+b)//2
        self.visible=decode(send(f"{x} {y}"))
        self.hops.append([n.titles[0],x,y,self.visible[0].titles[0]])

    def reset(self,send):
        for _ in range(2):
            if self.visible[0].titles[0]=="Time tools":break
            back=[n for n in self.visible if n.hit and n.titles[0]=="Back"]
            check(len(back)==1,"no unique return")
            self.tap(send,back[0])
        check(self.visible[0].titles[0]=="Time tools","home")

    def result(self,app,record):
        fields=[z.titles[0] for z in self.visible if z.role=="text"]
        if len(fields)!=4 or fields[0]!=app+" detail":return None,"page"
        if self.arm!="no_name" and fields[1].casefold()!="name "+record:return None,"name"
        a=re.fullmatch(r"Seconds ([0-9]{1,4})",fields[2])
        b=re.fullmatch(r"Duration ([0-9]{1,2}):([0-5][0-9])",fields[3])
        if not a or not b:return None,"format"
        observed=int(a[1])
        if self.arm!="no_units" and observed!=int(b[1])*60+int(b[2]):return None,"units"
        return observed,"answer"

    def once(self,q,tab,record,send):
        for depth in range(2):
            before=self.visible
            i=self.choose(q,before,tab,record)
            if i<0:return None,"no_unique_target"
            live=decode(send("READ"))
            if self.arm!="cached" and live!=before:
                i=self.choose(q,live,tab,record)
                self.moves+=1
                if i<0:return None,"target_moved"
                before=live
            self.tap(send,before[i])
            if depth==0 and self.visible[0].titles[0]!=tab+" library":return None,"page"
        return self.result(tab,record)

    def run(self,q,initial,send):
        self.visible=decode(initial)
        check(self.visible[0].titles[0]=="Time tools","start")
        intent=re.fullmatch(r"Open (timer|stopwatch) and read ([a-zA-Z]{1,16}) in seconds",q,re.I)
        if intent is None or self.arm=="stop":return None,"scope"
        tab=intent[1].title()
        name=intent[2].casefold()
        for attempt in range(2):
            val,reason=self.once(q,tab,name,send)
            self.reset(send)
            if reason not in ("page","name") or attempt or self.arm in ("no_retry","cached"):break
            self.retries+=1
        return val,reason
