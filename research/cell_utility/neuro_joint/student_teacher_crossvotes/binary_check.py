"""Check complete branch coverage and any unresolved bound using integer arithmetic."""
from .check import ROOT,requests,partitions,valid,frac,scale,unpack,check_tier
from collections import Counter
from hashlib import sha256
from base64 import b64decode
from fractions import Fraction as F
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import json
import resource
import sys
import zlib


def certify_tier(table,receipt,previous,tally):
    dim,proofs=previous
    root=F(proofs[-1][0])
    valid(str(root)==proofs[-1][1])
    mapping={v:i for i,v in enumerate(sorted({x for _,x in table}))}
    valid(len(mapping)==dim)
    triples=[(u,mapping[k],v) for (u,k),v in table.items() if v]
    lo,hi,word,nodes,branch=receipt
    gate=int(word)
    valid(0<=gate<2**dim and str(gate)==word)
    earned=[0]*174
    for task,state,delta in triples:
        if (gate>>state)&1:
            earned[task]+=delta
    byorder=[sum(earned[:87]),sum(earned[87:])]
    valid(min(earned)>=0 and min(byorder)==lo)
    visits=0

    def descend(path,assignment,cap):
        nonlocal visits
        if path is None:
            return cap
        visits+=1
        if len(path)==2:
            proof=path
        else:
            proof,column,left,right=path
        ratio,extra=proof
        p=frac(ratio)
        valid(0<=p<=1)
        prices=unpack(174,extra)
        weights,den=scale([(p if i<87 else 1-p)+v for i,v in enumerate(prices)])
        sums=[0]*dim
        for task,state,delta in triples:
            sums[state]+=weights[task]*delta
        total=sum(x*assignment.get(j,int(x>0)) for j,x in enumerate(sums))
        cap=min(cap,total//den)
        if len(path)==2:
            return cap
        valid(type(column) is int and 0<=column<dim and column not in assignment)
        a=descend(left,{**assignment,column:0},cap)
        b=descend(right,{**assignment,column:1},cap)
        return max(a,b)

    valid(lo<=hi==descend(branch,{},int(root)))
    valid(0<=visits<=nodes<=2048)
    tally["verified_nodes"]+=visits
    tally["charged_nodes"]+=nodes
    tally["gates"]+=1
    tally["integer_gap_proved"]+=int(hi<root)
    tally["intervals"]+=int(lo<hi)
    return [lo,hi,byorder,gate.bit_count(),str(root)]


def best(table,scope):
    score=max(table[q][0] for q in scope)
    upper=max(table[q][1] for q in scope)
    first=min(q for q in scope if table[q][0]==score)
    return [score,upper,first,*table[first][2:]]


def validate(repo):
    start,cpu=perf_counter_ns(),process_time_ns()
    prior=(ROOT/"certificate.json").read_bytes()
    body=(ROOT/"binary.json").read_bytes()
    container=json.loads(body)
    valid(container["reference"]==sha256(prior).hexdigest())
    refs=json.loads(zlib.decompress(b64decode(json.loads(prior)["proofs"],validate=True)))
    rows=json.loads(zlib.decompress(b64decode(container["proofs"],validate=True)))
    valid(container["solver"]=="binary-v1")
    audit=Counter()
    tally=Counter()
    catalog=list(requests(repo))
    valid(catalog.pop()==json.loads(prior)["events"])
    tables=[{},{}]
    expected={(a,b,c) for a in range(13) for b in range(13-a) for c in range(13-a-b)}
    for (q,*receipt),(prior_q,_,merged,split) in zip(rows,refs,strict=True):
        expected.remove(tuple(q))
        valid(q==prior_q and len(receipt)==1+int(sum(q)>0))
        pooled,local,_=partitions(catalog,q)
        for j,arm in enumerate(receipt):
            data=(pooled,local)[j]
            earlier=(merged,split)[j]
            check_tier(data,earlier,audit)
            tables[j][tuple(q)]=certify_tier(data,arm,earlier,tally)
    valid(not expected and audit["exact"]==5454)
    valid(tally["charged_nodes"]==container["visited"]<=30000 and tally["intervals"]==container["intervals"])
    summaries={}
    for name,table in zip(("pooled","split"),tables,strict=True):
        def focal(mask):
            return tuple(x if 1<<j & mask else 0 for j,x in enumerate((6,4,2)))
        summary={"focal":[table[focal(mask)] for mask in range(1,8)]}
        for key in ("exact","upto"):
            summary[key]=[best(table,[q for q in table if sum(bool(x) for x in q)==n and
                                      (key=="upto" or sum(q)==12)]) for n in (1,2,3)]
        summaries[name]=summary
    return dict(sha256=sha256(body).hexdigest(),zero=tables[0][0,0,0],
                counts=dict(tally),results=summaries,
                wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    print(json.dumps(validate(Path(sys.argv[1])),sort_keys=True))
