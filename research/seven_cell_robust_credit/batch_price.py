"""Schedule a fixed order of bytes with a per-message fee, in quarter-byte units."""
import ctypes
from itertools import product
from pathlib import Path
import sys

from rank_boxes import Guard
from seven_roles import check,encode,names,neighbors,pin,put
from stream_votes import ask,HERE,load

TAXES=(0,1,4,16,64)
FULL=2**64-1
LIB="44c72b28f05a2222a458495299c055698e295f1b2d7e6abcc0a3eb32d50cbdc5"


class Charge:
    def __init__(self,path):
        check(pin(path.read_bytes())==LIB,"schedule library")
        self.lib=ctypes.CDLL(str(path.resolve()))
        self.fn=self.lib.batch_cost
        self.fn.argtypes=[ctypes.c_uint64]*5
        self.fn.restype=ctypes.c_uint64
        self.calls=self.edges=0
        for i,j,n,p,t in product((0,1,29,63,64,65,FULL),(0,1,30,64,65,FULL),
                                  (0,1,4096,4097,FULL),(0,1,4,4096,4097,FULL),(0,1,2**40,2**40+1,FULL)):
            valid=i<j<=64 and n<=4096 and p<=4096 and t<=2**40
            goal=t+n*(4*(j-i)+p) if valid else FULL
            check(self.fn(i,j,n,p,t)==goal,"schedule domain")
            self.edges+=1

    def __call__(self,i,j,n,p,t):
        self.calls+=1
        actual=self.fn(i,j,n,p,t)
        check(actual==t+n*(4*(j-i)+p),"cost")
        return actual


def metrics(d,policy,lengths,tax):
    check(policy and policy[-1]==d and all(i<j for i,j in zip([0]+list(policy),policy)),"policy")
    consumed=rounds=0
    for l in lengths:
        if l==0:
            continue
        t=next(k for k,v in enumerate(policy) if v>=l)
        consumed+=policy[t]
        rounds+=t+1
    return 4*consumed+tax*rounds,rounds,consumed


def key(value):
    cost,rounds,path=value
    return cost,rounds,tuple(-i for i in path)


def plan(d,lengths,tax,charge):
    entries={d:(0,0,[])}
    for i in range(d-1,-1,-1):
        count=sum(l>i for l in lengths)
        choices=[]
        for j in range(i+1,d+1):
            cost,rounds,path=entries[j]
            choices.append((charge(i,j,count,tax,cost),rounds+count,[j]+path))
        entries[i]=min(choices,key=key)
    cost,rounds,path=entries[0]
    check(metrics(d,path,lengths,tax)[:2]==(cost,rounds),"DP totals")
    return path


def schedule(d,lengths,tax,charge):
    def chunk(x):
        return list(range(x,d,x))+[d]
    def select(paths):
        return min(paths,key=lambda row:key((*metrics(d,row,lengths,tax)[:2],row)))
    return dict(full=[d],bytes=chunk(1),four=chunk(4),two=select([[v,d] for v in range(1,d)]+[[d]]),
                fixed=select([chunk(b) for b in range(1,d+1)]),
                dynamic=plan(d,lengths,tax,charge))


def choose(folder,path,price,output):
    source=load(HERE/"seven_live_lock.json")
    check(pin(folder.read_bytes())==source["visible"],"previous input")
    inputs=load(folder)
    guard,charge=Guard(path),Charge(price)
    decisions={}
    for name in names:
        policy=source["policy"][name]
        src=inputs[name]
        bank=src["bank"]
        d=policy["paid_width"]
        cut=src["width"]-d
        lengths=[]
        for row,_ in src["a"]+src["b"]:
            _,v,a,r=neighbors(bank,row[:cut])
            g=4*v+2*a+(r>policy["median"])
            if (policy["chosen"]>>g)&1:
                path=[ask(bank,row[:cut+i],guard) for i in range(d+1)]
                first=next(i for i,label in enumerate(path) if label is not None)
                check(set(path[first:])=={neighbors(bank,row)[0]},"monotone stop")
                lengths.append(first)
        tables={str(t):schedule(d,lengths,t,charge) for t in TAXES}
        decisions[name]=dict(width=d,counts=[lengths.count(i) for i in range(d+1)],rules=tables)
    put(output,dict(choices=decisions,cost_calls=charge.calls,edges=charge.edges,guard_calls=guard.calls,
                    code=pin(Path(__file__).read_bytes()),library=LIB,guard=pin((HERE/"rank_guard.hepta").read_bytes()),
                    core=pin((HERE/"batch_cost.hepta").read_bytes()),plan=pin((HERE/"BATCH_PRICE_PLAN.md").read_bytes())))


def run(visible,orders,provided,predictions,path,price,lock):
    source=load(HERE/"seven_live_predictions.json")
    for k,p in (("visible",visible),("orders",orders),("provided",provided),("predictions",predictions)):
        check(pin(p.read_bytes())==source[k],"actual order")
    data,req,store,want,record=map(load,(visible,orders,provided,predictions,lock))
    check(record["code"]==pin(Path(__file__).read_bytes()),"same method")
    guard,charge=Guard(path),Charge(price)
    rows={}
    for name in names:
        bank=data[name]["bank"]
        width=record["choices"][name]["width"]
        cases={}
        def delivery(policy):
            consumed=rounds=0
            per=[]
            for index,g,lite,size in req[name]:
                if not size:
                    check(lite==want[name][index],"free")
                    continue
                query=list(data[name]["c"][index])
                prediction=ask(bank,query,guard)
                last=0
                for end in policy:
                    if prediction is not None:
                        break
                    query+=store[name][str(index)][last:end]
                    consumed+=end-last
                    last=end
                    rounds+=1
                    prediction=ask(bank,query,guard)
                check(prediction==want[name][index],"same response")
                per.append(last)
            return per,rounds,consumed
        lengths=delivery(list(range(1,width+1)))[0]
        for tax in TAXES:
            options=dict(record["choices"][name]["rules"][str(tax)])
            options["hindsight"]=plan(width,lengths,tax,charge)
            totals={}
            for method,policy in options.items():
                _,rounds,amount=delivery(policy)
                cost=4*amount+tax*rounds
                check(metrics(width,policy,lengths,tax)==(cost,rounds,amount),"charge")
                totals[method]=dict(rounds=rounds,bytes=amount,quarters=cost,policy=policy)
            cases[str(tax)]=totals
        rows[name]=dict(counts=[lengths.count(i) for i in range(width+1)],results=cases)
    combined={}
    for tax in TAXES:
        combined[str(tax)]={k:[sum(tab["results"][str(tax)][k][field] for tab in rows.values())
                               for field in ("bytes","rounds","quarters")]
                            for k in ("full","bytes","four","two","fixed","dynamic","hindsight")}
    main=combined["4"]
    return dict(reports=rows,combined=combined,primary=main["dynamic"][2]<min(main[k][2] for k in ("fixed","full")),
                lock=pin(lock.read_bytes()),charge_calls=charge.calls,guard_calls=guard.calls)


if __name__=="__main__":
    args=list(map(Path,sys.argv[2:]))
    if sys.argv[1]=="fit":
        choose(*args)
    elif sys.argv[1]=="test":
        print(encode(run(*args)).decode(),end="")
    else:
        raise ValueError("phase")
