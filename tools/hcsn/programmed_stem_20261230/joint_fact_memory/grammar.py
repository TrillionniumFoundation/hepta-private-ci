import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from data import *
import re
# Limited forms drawn from the pre-existing fact_return grammar.
RULES=(
    (1,"pl",r"([a-z]+) (?:went(?: back)? to|journeyed to|moved to|travelled to) the ([a-z]+)\."),
    (2,"po",r"([a-z]+) (?:grabbed|got|picked up|took) the ([a-z]+)(?: there)?\."),
    (3,"po",r"([a-z]+) (?:put down|left|discarded|dropped) the ([a-z]+)(?: there)?\."),
    (4,"p",r"where is ([a-z]+)\?"),
    (4,"o",r"where is the ([a-z]+)\?"),
    (4,"ol",r"where was the ([a-z]+) before the ([a-z]+)\?"))
def parse(seq,rename=False):
    vocab={k:{} for k in "pol"}
    names={"p":"abcd","o":"efg","l":"hijklm"}
    rooms={}
    events=[]
    view=[]
    # Role names are bound online. A question never creates a world fact.
    for s in seq:
        for op,kinds,rule in RULES:
            mt=re.fullmatch(rule,s.lower())
            if mt:break
        else:break
        args=[]
        text=s.lower()
        spans=[]
        for k,token in zip(kinds,mt.groups()):
            sub=vocab[k]
            if token not in sub:
                if len(sub)>=len(names[k]):return events,rooms,view
                sub[token]=len(sub)+(5 if k=="o" else 1)
            ix=sub[token]
            args.append(ix)
            if k=="l":rooms[ix]=token
            if rename:
                start,end=mt.span(len(args))
                spans.append((start,end,names[k][ix-(5 if k=="o" else 1)]))
        if len(args)==1:args.append(0)
        events.append((op,*args))
        if rename:
            for start,end,value in reversed(spans):
                text=text[:start]+value+text[end:]
            view.append(text)
    return events,rooms,view

def signature(events,ix):
    # Every observed type independently relabelled in first mention order,
    # excluding prior questions while including the current one.
    lut=[{}, {}, {}]
    def key(role,id):
        if not id:return 0
        return lut[role].setdefault(id,len(lut[role])+1)
    out=[]
    for j,(op,u,v) in enumerate(events[:ix+1]):
        if op==4 and j<ix:continue
        out.extend((op,int(u>=5),key(int(u>=5),u),key(1 if op in (2,3) else 2,v)))
    return sha(bytes(out))

def training():
    seen=set();totals=[]
    for i,path,source in tasks("en","train"):
        count=0;parsed=0
        for seq in visible(source):
            events,_,renamed=parse(seq,True)
            need(parse(renamed)[0]==events)
            for j,s in enumerate(seq):
                if s.endswith("?"):
                    count+=1
                    if j<len(events):
                        parsed+=1
                        seen.add(signature(events,j))
        totals.append(dict(task=i,digest=sha(source),questions=count,parsed=parsed))
    return seen,totals
if __name__=="__main__":print(training()[1])
