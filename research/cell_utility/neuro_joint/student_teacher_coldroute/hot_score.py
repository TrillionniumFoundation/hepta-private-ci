"""Match only after training and deployment receipts are frozen."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys

from .hot_receiver import LABELS
from .hot_train import models,save,TESTED
from .hot_run import install,projection,frozen
from .judge import restore
from .routes import HERE,CASES,valid

FIELDS=("hits","errors","gross","harmed_units","harmed_orders","reads","packets",
        "keys","answers","loaded","hot_ticks","cold_ticks","supervision",
        "train_fee_ticks","hot_minus_training_each","hot_minus_training_once","covered")
MAIN="query/pair/pure"
FIRST="group/pair/pure"


def account(case,data,p,m,tables,indices,info,proof):
    values=[Counter() for _ in LABELS]
    answers=Counter()
    def open_order(round_no,groups):
        def consume(i,j,bits):
            _,_,u,label=groups[i][j]
            while bits:
                b=bits&-bits
                k=b.bit_length()-1
                answers[k]+=label
                values[k][round_no,u]+=5*label-1
                bits-=b
        return consume
    valid(install(data,case,p,m,tables,indices,open_order)==proof)
    a,b,c,r,_,_=proof["traffic"]
    n=proof["orders"]
    _,_,col,rate,den,*_=CASES[case]
    score={}
    for k,tag in enumerate(LABELS):
        if tag=="silent":
            score[tag]=[0]*len(FIELDS)
            continue
        length=len(tables[k])
        amount=proof["alerts"][k]
        gross=sum(values[k].values())
        valid(gross==5*answers[k]-amount)
        harmed=[j for (j,_),value in values[k].items() if value<0]
        hot=gross*den-rate*(a if col==2 else length*n)
        cold=gross*den-rate*(r if col==2 else length*n*proof["groups"])
        if tag=="all":
            cover=amount
            train_fee=labels=0
        else:
            seen=tag.rsplit("/",1)[0]+"/seen"
            cover=proof["alerts"][LABELS.index(seen)]
            labels=0 if tag==seen else info["eligible_labels"]
            train_fee=rate*(labels+info["reads"]) if col==2 else 0
        valid(cover>=amount and hot>=cold)
        score[tag]=[answers[k],amount-answers[k],gross,len(harmed),len(set(harmed)),
                    a,b,2*c,c,n*length,hot,cold,labels,train_fee,hot-n*train_fee,hot-train_fee,cover]
    return score


def summary(page):
    def merge(folds,mask,tag=MAIN):
        return [sum(r) for r in zip(*(page[f"{i}.{mask}"][tag] for i in folds),strict=True)]
    results=[]
    for folds in ((0,),(1,),(0,1)):
        tri=merge(folds,7)
        others=[merge(folds,m) for m in range(1,7)]
        gap=tri[10]-max([0]+[r[10] for r in others])
        results.append(dict(net_gap_ticks=gap,damage=tri[3],
                            query_minus_group_ticks=tri[10]-merge(folds,7,FIRST)[10],
                            eligible=gap>0 and tri[3]==0))
    return dict(results=results,pass_both=all(r["eligible"] for r in results[:2]))


def score(repo):
    body=(HERE/"hot_actions.json").read_bytes()
    document=json.loads(body)
    digest,trained=frozen()
    valid(document["source"]==digest)
    panel=restore(repo)
    report={}
    for case in TESTED:
        domain=CASES[case][0]
        data=panel[domain]
        page={}
        for p,m,tables,info in models(data):
            k=f"{p}.{m}"
            valid(info==trained[case][k])
            ids=projection(domain,len(data),p)
            page[k]=account(case,data,p,m,tables,ids,info,document["cases"][case][k])
        report[case]=dict(results=page,primary=summary(page),scale=CASES[case][4])
        print(case,flush=True)
    return dict(actions=sha256(body).hexdigest(),fields=FIELDS,main=MAIN,cases=report)


if __name__=="__main__":
    wall,cpu=perf_counter_ns(),process_time_ns()
    save(Path(sys.argv[2]),"hot_score",score(Path(sys.argv[1])),wall,cpu)
