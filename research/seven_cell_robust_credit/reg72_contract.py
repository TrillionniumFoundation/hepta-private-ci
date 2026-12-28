"""Commit and answer exactly one stage for a complete disjoint batch."""
from hashlib import sha256
import json
from pathlib import Path
import re
from lineage_source import check,digest,wire

Q=1<<32
PREFIX=b"hepta.agentd.forecast-bank.jeffreys-brier.v1\0"
SCHEDULE="7dbf9ba48a8babc0f801ea9b89871de29aa8bf2df36cca567602a10e5b7bdca7"


def nonzero(v):
    return type(v) is str and re.fullmatch(r"[0-9a-f]{64}",v) and v!="0"*64


def ids(batch):
    if batch in (6,7,8):
        size={6:2,7:8,8:16}[batch]
        return [digest(["external-pair-synthetic",batch,j]) for j in range(size)]
    check(type(batch) is int and 0<=batch<6)
    raw=Path(__file__).with_name("reg72_calendar.json").read_bytes()
    check(sha256(raw).hexdigest()==SCHEDULE)
    return [x["ticket"] for x in json.loads(raw)["windows"] if x["batch"]==batch]


def demo(batch):
    check(batch in (6,7,8))
    return {k:[j%2,(j//2)%2,(j//4)%2,(j//8)%2] for j,k in enumerate(ids(batch))}


def bits(rows):
    check(all(type(y) is int and y in (0,1) for y in rows))


def check_plan(a,record):
    token,second,encoded=record
    check(nonzero(token) and second.startswith("forecast.") and nonzero(second[9:]))
    check(type(encoded) is str and re.fullmatch("[0-9a-f]+",encoded))
    packet=bytes.fromhex(encoded)
    check(packet.startswith(PREFIX) and sha256(packet).hexdigest()==token)
    payload=packet[len(PREFIX):]
    check(len(payload)==88)
    left,right=payload[:32].hex(),payload[32:64].hex()
    check(nonzero(left) and nonzero(right) and len({left,right,token})==3)
    preds=[int.from_bytes(payload[i:i+8],"big") for i in (64,72,80)]
    check(preds==[(2*(a+k)+1)*(Q//8) for k in (1,0,2)])
    return left,right


def dispatch(batch,db):
    keys=ids(batch)
    check(len(set(keys))==len(keys)==len(db) and set(db)==set(keys))
    for k in keys:
        check(nonzero(k) and len(db[k])==4)
        bits(db[k])
    return ["batch",[[k,db[k][0]] for k in keys]]


def start(batch,assignment):
    tag,rows=assignment
    check(tag=="batch" and [k for k,a in rows]==ids(batch))
    bits([a for k,a in rows])
    return dict(rows)


class Review:
    def __init__(self,batch,assignment):
        self.batch=batch
        self.a=start(batch,assignment)
        self.prior={}
        self.plan={}
        self.first={}
        self.estimates={}
        self.c={}
        self.stage="B"
        self.used=set(self.a)

    def novel(self,*xs):
        check(len(xs)==len(set(xs)) and not self.used.intersection(xs))
        self.used.update(xs)

    def request(self,message,db=None):
        tag,items=message
        check(tag==self.stage and tag in ("B","B2","C"))
        check([x[0] for x in items]==list(self.a))
        reply=[]
        for k,run,stamp,p,q,keep,extra in items:
            check(type(keep) is bool and type(p) is type(q) is int and 0<q<Q)
            kind="use." if tag=="C" else "forecast."
            check(run.startswith(kind) and nonzero(run[len(kind):]) and nonzero(stamp))
            a=self.a[k]
            check(p==(q if keep else a*Q))
            if tag=="B":
                check(not keep)
                left,right=check_plan(a,extra)
                token,second,encoded=extra
                check(stamp==left and run!=second)
                self.novel(run,second,stamp,right,token)
                self.first[k]=run
                self.plan[k]=token,second
                self.prior[k]=q
            elif tag=="B2":
                check(not keep and extra==[] and q==self.prior[k])
                check((stamp,run)==self.plan[k])
            else:
                token,shadow,evidence=extra
                check(token==self.plan[k][0] and type(shadow) is int and nonzero(evidence))
                check(shadow in [(1+2*(a+i))*(Q//8) for i in range(3)])
                check(q==self.prior[k])
                self.novel(run,stamp,evidence)
                if db is not None:
                    first,b,d,_=db[k]
                    check(a==first and keep==(a!=b))
                    check(shadow==(1+2*(a+b+d))*(Q//8))
                self.estimates[k]=shadow,evidence
                self.c[k]=[run,stamp,p,q,keep]
            if db is not None:
                check(db[k][0]==a)
                reply.append([k,stamp,db[k][{"B":1,"B2":2,"C":3}[tag]]])
        self.stage={"B":"B2","B2":"C","C":"done"}[tag]
        return [tag,reply]

    def finish(self,packet,db):
        tag,items=packet
        check(self.stage==tag=="done" and [x[0] for x in items]==list(self.a))
        for k,actual,hidden,head,choice in items:
            a,b,d,c=db[k]
            run,stamp,p,q,kept=self.c[k]
            estimate,proof=self.estimates[k]
            check(actual==["sample."+k,a*Q,run,stamp,p,q,c*Q,kept])
            check(type(actual[-1]) is bool and all(type(actual[i]) is int for i in (1,4,5,6)))
            check(hidden==[a,b,d,estimate,q,self.first[k],self.plan[k][1],proof])
            check(all(type(v) is int for v in hidden[:5]))
            check(nonzero(head) and kept==(a!=b) and choice==("kept" if kept else "used"))
            self.novel(head)
        self.stage="closed"
        return digest(packet)


def responses(message,reply):
    stage,items=message
    tag,values=reply
    check(tag==stage and len(items)==len(values))
    bits([v[2] for v in values])
    result=[]
    for (k,run,key,*_),[ticket,stamp,y] in zip(items,values,strict=True):
        check((ticket,stamp)==(k,key))
        result.append(f"VALUE {k} {stage} {stamp} {y}\n".encode())
    return result


def replay(batch,db,frames):
    assignment,*rest=frames
    check(assignment==dispatch(batch,db) and len(rest)==7)
    review=Review(batch,assignment)
    for index in (0,2,4):
        req,reply=rest[index:index+2]
        check(review.request(req,db)==reply)
        responses(req,reply)
    return review.finish(rest[-1],db)
