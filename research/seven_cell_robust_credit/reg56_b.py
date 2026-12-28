"""Select from the actually frozen A packets, with two disjoint B observations. C not an argument."""
from math import isqrt
import json
from pathlib import Path
import sys

from lineage_source import GEN,check,digest,wire
from reg55_panel import Q,decide,direct,load
from reg56_a import P,groups,rowkey
from reg56_source import SITES,item,manifest,values

ROOT=Path(__file__).resolve().parent
A_LOCK="ba52cd41840adb9dea02bea15f6c8121ff9c48bc26c018ac46a6751167a1a0ff"


def iid(k):
    mult=3-2*k
    component=(isqrt(3*mult*mult*Q*Q)+6)//12
    return (2*k-1)*(Q//4)+(component if mult>0 else -component)


def compare(a,b,c,bank,pick):
    p=decide(pick,P,bank,[b,c])
    j=a+b+c
    nb=b+c
    mae=min([P,*bank],key=lambda q:abs(b*Q-q)+abs(c*Q-q))
    check(p==min([P,*bank],key=lambda q:(b*Q-q)**2+(c*Q-q)**2))
    check(nb!=1 or mae==P)
    return dict(panel=p,mae=mae,parent=P,A=Q*a,single1=(1+2*b)*Q//4,single2=(1+2*c)*Q//4,
                pair=nb*Q//2,mean=(Q*j+1)//3,Jeffreys=(2*j+1)*Q//8,
                iid=iid(j),binary=direct(P,Q*a,nb))


def select(folder,frozen,native):
    registry=manifest(folder,"B")
    current=json.loads(frozen.read_bytes())
    check(digest(current)==A_LOCK and current["parent"]==P)
    panels=current["panels"]
    handles,_,pick=load(native)
    check(handles)
    table=[compare(i//4,i//2%2,i%2,panels[i//4],pick) for i in range(8)]
    result={}
    n=kept=diverged=0
    for s in sorted(SITES):
        for g in GEN:
            key=rowkey(s,g)
            source=current["rows"][key]
            t=source["calibration"][1]
            offered=[]
            selected=[]
            labels=[]
            values_b=values(folder,s,g,"B")
            for i,sym in enumerate(source["bits"]):
                b=item(values_b,i,t)
                c=item(values_b,i+336,t)
                if sym!="-":
                    a=int(sym)
                    offered.append([s,g,i,a,P,panels[a]])
                if sym=="-" or b is None or c is None:
                    labels.append("-")
                    continue
                idx=4*a+2*b+c
                pred=compare(a,b,c,panels[a],pick)
                check(pred==table[idx])
                selected.append([s,g,i,idx,pred])
                labels.append(str(idx))
                n+=1
                kept+=int(pred["panel"]==P)
                diverged+=int(b!=c)
            check(digest(offered)==source["frozen"] and len(offered)==source["n"] and len(labels)==168)
            result[key]=dict(row="".join(labels),n=len(selected),used=digest(selected))
    return dict(a=A_LOCK,registry=registry,clusters=groups(registry,"B"),canonical=current["canonical"],
                count=n,kept=kept,diverged=diverged,rows=result,table=table)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(select(*map(Path,sys.argv[1:]))))
