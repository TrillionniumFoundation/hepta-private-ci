"""Score all previously committed swaps. Check each first same-branch failure in native code."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import sys
import json

from .adjacent import locked,originals,nearby,start,execute,read_model,seal,contract
from .bridge import prepare
from .commit import elapsed
from .judge import restore
from .native import native,inventory,executable
from .routes import CASES,HERE,SIZES,encode,valid


def loss(groups,replies):
    first=None
    gross=harmed=total=hits=0
    for k,(block,(ordinal,_,actions)) in enumerate(zip(groups,replies,strict=True)):
        if actions:
            reward=Counter()
            for (_,_,unit,y),bit in zip(block,actions,strict=True):
                reward[unit]+=bit*(5*y-1)
                total+=bit
                hits+=y*bit
            gross+=sum(reward.values())
            for j,value in enumerate(reward.values()):
                if value<0:
                    harmed+=1
                    if first is None:
                        first=dict(position=k,key=ordinal,offset=j,gross=value)
    valid(gross==5*hits-total)
    return gross,harmed,total,hits,first


def independent(binary,history,case,packet,side,count,expected,usage,mask):
    digest,array=native(binary,history)
    head=read_model(packet,case)[0][side]
    row,k=divmod(head,12)
    shares=SIZES[row]
    marks=(array["mask"][row]>>k)&1
    cursor=0
    previous=[[],[],[]]
    first=None
    wait=None
    for index,block in enumerate(history):
        if all(len(v)>=24 for v in previous):
            if wait is None:
                wait=index
            digits=[]
            for lane,q in zip(previous,shares):
                digits.append(sum(lane[(2*j+1)*len(lane)//(2*q)] for j in range(q)))
            a,b,c=digits
            key=a+(1+shares[0])*(b+(1+shares[1])*c)
            if mask&(1<<key):
                rewards={}
                for (_,_,unit,y),v in zip(block,marks[cursor:cursor+len(block)],strict=True):
                    rewards[unit]=rewards.get(unit,0)+int(v)*(5*y-1)
                for j,amount in enumerate(rewards.values()):
                    if first is None and amount<0:
                        first=dict(position=index,key=key,offset=j,gross=amount)
                        positive=digits
        cursor+=len(block)
        for _,t,_,yes in block:
            previous[t].append(yes)
    valid(cursor==len(marks) and wait==count and first==expected and first is not None)
    n=sum(len(g) for g in history[:wait])
    trigger=CASES[case][5]
    choice={"short":wait==1,"long":wait>1,"count":n>117}[trigger]
    valid(not side if choice else side==1)
    bill=array["fees"][row]
    valid(usage[0]==bill[1] and usage[1]==bill[2] and usage[5]==bill[10+k//2])
    return dict(native=digest,positive=positive,total=n)


def audit(repo,target):
    raw=(HERE/"adjacent_actions.json").read_bytes()
    receipt=json.loads(raw)
    trained=(HERE/"adjacent_heads.json").read_bytes()
    valid(receipt["heads"]==sha256(trained).hexdigest())
    models=json.loads(trained)
    valid(models["files"]==locked())
    alternate=inventory(repo)
    binary=target/"adjacent_verify"
    executable(binary)
    report={}
    for domain,archive in restore(repo).items():
        base=originals(domain,len(archive))
        cases=[k for k,v in CASES.items() if v[0]==domain]
        accounts={k:sha256() for k in cases}
        statistics={k:{j:Counter() for j in ("all","same","changed")} for k in cases}
        witnesses={}
        checked=0
        for i,j,key in nearby(base):
            checked+=1
            groups=[archive[a] for a in key]
            stream=prepare(groups)
            for case in cases:
                model=models["cases"][case]
                packet=model["packet"]
                heads,enabled=read_model(packet,case)
                side,wait=start(stream,case)
                records,usage=execute(stream,heads[side],enabled[side])
                seal(accounts[case],i,j,key,packet,side,wait,records,usage)
                gross,harm,total,hits,first=loss(groups,records)
                gain=contract(case,gross,usage,packet)
                fixed=side==model["sides"][i]
                metrics=dict(orders=1,safe=int(harm==0),harm=harm,positive=int(gain>0),
                             safe_positive=int(gain>0 and harm==0),gain=gain,gross=gross,
                             hits=hits,alerts=total)
                for part in ("all","same" if fixed else "changed"):
                    statistics[case][part].update(metrics)
                if fixed and harm and case not in witnesses:
                    details=independent(binary,[alternate[domain][a] for a in key],
                                        case,packet,side,wait,first,usage,enabled[side])
                    witnesses[case]=dict(order=i,swap=j,side=side,completed=wait,
                                          head=heads[side],loss=first,account=details)
            if checked%500==0:
                print(domain,checked,flush=True)
        for case in cases:
            old=receipt["actions"][case]
            valid(checked==old["kept"] and accounts[case].hexdigest()==old["digest"])
            for row in statistics[case].values():
                if row["orders"]:
                    row["average"]=str(F(row["gain"],row["orders"]*CASES[case][4]))
            report[case]=dict(rejected=old["rejected"],statistics=statistics[case],
                              first_same_failure=witnesses.get(case))
    return dict(source=sha256(raw).hexdigest(),report=report)


if __name__=="__main__":
    start_time,cpu=perf_counter_ns(),process_time_ns()
    folder=Path(sys.argv[2])
    output=audit(Path(sys.argv[1]),folder)
    with (folder/"adjacent_score.json").open("xb") as f:
        f.write(encode(output))
    with (folder/"adjacent_score_time.json").open("xb") as f:
        f.write(encode(elapsed(start_time,cpu)))
