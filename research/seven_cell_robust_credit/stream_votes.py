"""Causal byte delivery and rank interval stopping. Use only the paid order stream."""
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np

from rank_boxes import Guard,bounds
from seven_roles import check,encode,names,neighbors,pin,put

HERE=Path(__file__).resolve().parent
ORDERS=("forward","reverse","variance")


def load(file):
    return json.loads(file.read_bytes())


def order(bank,cut,method):
    columns=list(range(cut,len(bank[0][0])))
    if method=="forward":
        return columns
    if method=="reverse":
        return columns[::-1]
    check(method=="variance","order")
    def merit(i):
        n=len(bank)
        total=sum(row[i] for row,y in bank)
        base=Fraction(total**2,n)
        ss=sum(row[i]**2 for row,y in bank)-base
        if not ss:
            return Fraction(0)
        groups=sorted({y for row,y in bank})
        agg=[[row[i] for row,y in bank if y==v] for v in groups]
        return (sum(Fraction(sum(g)**2,len(g)) for g in agg)-base)/ss
    return sorted(columns,key=lambda i:(-merit(i),i))


def reorder(bank,cut,method):
    keys=order(bank,cut,method)
    return [(row[:cut]+[row[j] for j in keys],y) for row,y in bank],[i-cut for i in keys]


def ask(bank,x,guard):
    points=np.array([row for row,y in bank],dtype=np.int64)
    labels=np.array([y for row,y in bank],dtype=np.int64)
    observed=points[:,:len(x)]
    suffix=points[:,len(x):]
    rank=np.abs(observed-x).sum(1)
    # Distance evaluations at every row's best attainable suffix.
    matrix=(rank+np.abs(suffix[:,None,:]-suffix[None,:,:]).sum(2))*len(bank)+np.arange(len(bank))
    winner=neighbors(bank,x+suffix[0].tolist())[0]
    return winner if bounds(matrix,labels,winner,guard) else None


def consume(bank,prefix,pull,batch,guard):
    visible=list(prefix)
    left=len(bank[0][0])-len(visible)
    rounds=0
    for _ in range(left+1):
        prediction=ask(bank,visible,guard)
        if prediction is not None:
            return dict(pred=prediction,bytes=len(visible)-len(prefix),rounds=rounds)
        remaining=len(bank[0][0])-len(visible)
        check(remaining>0,"singleton")
        amount=min(batch,remaining)
        data=pull(amount)
        check(len(data)==amount and all(0<=v<=255 for v in data),"delivery")
        visible.extend(data)
        rounds+=1
    raise ValueError("no decision")


def run(visible,orders,provided,lib,path):
    meta=load(HERE/"seven_live_predictions.json")
    for name,p in (("visible",visible),("orders",orders),("provided",provided)):
        check(pin(p.read_bytes())==meta[name],name)
    public,wanted,delivered=map(load,(visible,orders,provided))
    guard=Guard(lib)
    records={}
    for tab in names:
        src=public[tab]
        panel={}
        for method in ORDERS:
            bank,keys=reorder(src["bank"],src["width"]//2,method)
            for batch in (1,4):
                data=[]
                for j,g,lite,size in wanted[tab]:
                    if not size:
                        data.append(dict(pred=lite,bytes=0,rounds=0))
                        continue
                    check(len(keys)==size,"budget")
                    sent=[]
                    def pull(how_many):
                        start=len(sent)
                        values=[delivered[tab][str(j)][k] for k in keys[start:start+how_many]]
                        sent.extend(values)
                        return values
                    result=consume(bank,src["c"][j],pull,batch,guard)
                    check(result["bytes"]==len(sent)<=size,"meter")
                    data.append(result)
                panel[method+str(batch)]=data
        records[tab]=panel
    put(path,records)
    return dict(code=pin(Path(__file__).read_bytes()),outputs=pin(encode(records)),calls=guard.calls,
                boundary=guard.edges,policy=pin((HERE/"seven_live_predictions.json").read_bytes()),
                version=pin((HERE/"rank_boxes.py").read_bytes()),library=pin(lib.read_bytes()),
                summary={tab:{k:dict(bytes=sum(r["bytes"] for r in v),
                    rounds=sum(r["rounds"] for r in v),queries=sum(o[-1]>r["bytes"] for o,r in zip(wanted[tab],v,strict=True)))
                    for k,v in group.items()} for tab,group in records.items()})


if __name__=="__main__":
    print(encode(run(*map(Path,sys.argv[1:]))).decode(),end="")
