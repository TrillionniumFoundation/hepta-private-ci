"""Closed-loop replay requiring native eligibility before each optional paid query."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from flight_env import Environment,Judge
from grow_trial import dump
from live_check import BEGIN,CLEAR,END,LIMIT,SIZE,Machine,qualify
from native_head import compile_head
from paid_policy import Policy,address,check,rank
from paid_study import HERE,groups,run,score

SKIP=bytes((5,0,0))


def source(n):
    check(n==26,"two cabin groups times thirteen prices")
    return (HERE/"observed.hepta").read_bytes()


def exercise(op):
    old=qualify(op)
    m=Machine(op)
    for i in range(26):
        frame=bytes((1,i//13,1+i%13))
        m.request(SKIP,102)
        m.ack(BEGIN)
        m.request(SKIP,102)
        m.ack(frame)
        m.request(bytes((5,1,0)),102)
        m.request(bytes((5,0,1)),102)
        m.ack(SKIP)
        check(m.state()==struct.pack("<III",3,2,1)+bytes(104),"skip history")
        m.request(SKIP,102)
        m.ack(frame)
        m.ack(bytes((2,frame[2],0)))
        check(m.request(frame)==frame[2],"enabled")
        m.request(SKIP,102)
        m.ack(bytes((2,0,0)))
        m.ack(END)
        m.ack(CLEAR)
    m.ack(BEGIN)
    for _ in range(LIMIT):
        m.ack(bytes((1,1,13)))
        m.ack(SKIP)
    check(m.state()==struct.pack("<III",3,2,LIMIT)+bytes(104),"capacity")
    m.request(bytes((1,0,1)),102)
    m.ack(END)
    m.request(BEGIN,102)
    m.ack(CLEAR)
    check(m.state()==bytes(SIZE),"qualified")
    return dict(base=old,extra=m.calls,omissions=26+LIMIT,extra_rejections=6*26+2)


class Native:
    def __init__(self,op,seed):
        self.model=Policy("serve",None,seed)
        self.engine=Machine(op)
        self.state=bytearray(SIZE)
        self.counts=Counter()

    def decide(self,q,first):
        i=address(q[3],first)
        m=self.engine
        m.ack(BEGIN)
        struct.pack_into("<II",self.state,0,1,2)
        check(m.state()==self.state,"begin")
        name=i%13+1
        token=m.request(bytes((1,i//13,name)))
        check(token in (0,name),"suggestion")
        self.state[:4]=bytes((2,i+1,name,token))
        check(m.state()==self.state,"offer")
        probe=not token and rank(q,self.model.seed)[0]<32
        result=(bool(token),probe,bool(token) or probe)
        check(result==self.model.decide(q,first),"before observing alternative")
        self.counts["decisions"]+=1
        self.counts["probes"]+=probe
        self.counts["chosen"]+=bool(token)
        return result

    def settle(self,improved):
        i=self.model.settle(improved)
        _,index,name,token=self.state[:4]
        check(i+1==index,"pending")
        if improved is None:
            self.engine.ack(SKIP)
            self.counts["missing"]+=1
        else:
            self.engine.ack(bytes((2,name if improved else 0,0)))
            self.counts["updates"]+=1
            struct.pack_into("<HH",self.state,12+4*i,self.model.n[i],self.model.h[i])
        # The inner balance includes the ordinary selection only. Outer billing
        # includes every actual query, including audits and mandatory calls.
        balance=2+(5*int(improved)-1 if token else 0)
        struct.pack_into("<III",self.state,0,3,balance,self.model.clock)
        check(self.engine.state()==self.state,"feedback")
        self.engine.ack(END)
        self.state[0]=0
        check(self.engine.state()==self.state,"settle")

    def close(self):
        self.model.close()
        self.engine.ack(CLEAR)
        check(self.engine.state()==bytes(SIZE),"erasure")
        self.counts["requests"]=self.engine.calls
        self.counts["streams"]=1
        c=self.counts
        check(c["requests"]==4*c["decisions"]+1 and
              c["updates"]==c["chosen"]+c["probes"] and
              c["decisions"]==c["updates"]+c["missing"],"counts")


def trial(folder,root,compiler,out):
    with TemporaryDirectory() as work:
        op,identity=compile_head(root,compiler,Path(work),26,generator=source)
        tests=exercise(op)
        env=Environment(folder)
        _,cohort=groups(env,folder)
        counts=Counter()
        reports={}
        for order in ("forward","reverse"):
            grouped=[tasks if order=="forward" else tasks[::-1] for tasks in cohort]
            for seed in range(8):
                name="paid_"+order+"_"+str(seed)+".json"
                models=[Native(op,seed) for _ in grouped]
                paths=[run(env,qs,m) for qs,m in zip(grouped,models,strict=True)]
                judge=Judge(folder)
                parts=[score(judge,q,w,"serve") for q,w in zip(grouped,paths,strict=True)]
                for p,m in zip(parts,models,strict=True):
                    check(p["learned"]==m.counts["updates"] and
                          p["opportunities"]==m.counts["decisions"],"terminal vs native")
                    counts.update(m.counts)
                    counts.update({k:p[k] for k in ("calls","n","reference","ok","fifths")})
                reports[name]=sha256(dump(parts)).hexdigest()
                print(name,flush=True)
        check(env.calls==[0,counts["calls"]],"physical calls")
        env.unchanged()
        record=dict(code=sha256((HERE/"observed_check.py").read_bytes()).hexdigest(),
                    native=identity,qualification=tests,parts=reports,totals=dict(counts))
        with out.open("xb") as f:
            f.write(dump(record))


def verify(path,folder):
    record=json.loads(path.read_bytes())
    main=json.loads((folder/"paid_result.json").read_bytes())
    check(len(record["parts"])==16,"coverage")
    for name,value in record["parts"].items():
        raw=(folder/name).read_bytes()
        check(sha256(raw).hexdigest()==main["files"][name],"pinned panel")
        check(sha256(dump(json.loads(raw)["serve"]["parts"])).hexdigest()==value,"match")


if __name__=="__main__":
    if sys.argv[1]=="check":
        verify(*map(Path,sys.argv[2:]))
    else:
        trial(*map(Path,sys.argv[1:]))
