"""Local three-role edits. Only a numeric observation callable and goal text enter run()."""
import json,re
from pathlib import Path
from isolate import check
from policy import Controller

W=json.loads(Path(__file__).with_name("WEIGHTS.json").read_text())
OPS=W["operators"]


class Failed(Exception):
    pass


class Unavailable(Exception):
    pass


class Cell:
    def __init__(self,arm):
        check(arm in ("weak","retry","direct","hia"),"arm")
        self.arm=arm
        self.parser=Controller("direct" if arm=="direct" else "hia")
        self.calls=0
        self.edits=[]
        self.weight=W["initial"]
        self.direct={k:k for k in OPS}
        self.probes=[]

    def field(self):
        if self.arm=="direct":
            return [[int(self.direct.get(x)==y) for y in OPS] for x in OPS]
        return self.weight

    def mul(self,x,y):
        check(abs(x)<=32767 and abs(y)<=W["max_abs"],"HIA scale")
        z=self.parser.native(0,abs(x)<<9,abs(y)<<15)
        self.calls+=1
        return -z if (x<0)!=(y<0) else z

    def signature(self,a,b):
        check(abs(a)<=W["max_abs"] and 0<=b<=W["max_abs"],"semantic range")
        if self.arm=="direct":
            return [a+b,a-b,a*b]
        features=(a,b,self.mul(a,b))
        return [sum(self.mul(v,t) for v,t in zip(features,row)) for row in W["check"]]

    def route(self,label):
        check(label in OPS and len(label)==1,"role")
        if self.arm=="direct":
            if label not in self.direct:
                raise Unavailable()
            return self.direct[label]
        values=[sum(self.mul(int(op==label),self.weight[i][j]) for i,op in enumerate(OPS))
                for j in range(3)]
        hi,runner=sorted(values,reverse=True)[:2]
        if hi-runner<W["step_margin"]:
            raise Unavailable()
        return OPS[values.index(hi)]

    def learn(self,read):
        # Static roles only. Never fit to a target answer or deployment identifier.
        check(not self.edits and not self.probes,"one local transaction")
        a,b=W["probe"]
        labels=self.signature(a,b)
        check(len(set(labels))==3,"probe degeneracy")
        physical={}
        for key in OPS:
            check(len(self.probes)<W["max_probes"],"probe bound")
            read("AC")
            x=read(str(a))
            read(key)
            y=read(str(b))
            out=read("=")
            read("AC")
            label=OPS[labels.index(out)] if x==a and y==b and out in labels else None
            self.probes.append([key,out,label])
            if label:
                physical.setdefault(label,[]).append(key)
        inverse={op:(op if op in keys else keys[0]) for op,keys in physical.items()}
        old=self.field()
        if self.arm=="direct":
            self.direct=inverse
        else:
            self.weight=[[int(inverse.get(x)==y) for y in OPS] for x in OPS]
        new=self.field()
        delta=sum(i!=j for a,b in zip(old,new) for i,j in zip(a,b))
        check(delta<=6 and all(sum(row)<=1 for row in new)
              and all(sum(col)<=1 for col in zip(*new)),"bounded edit")
        self.edits.append([old,new,delta])

    def execute(self,read,goal):
        sequence,cond=self.parser.parse(goal)
        m=re.fullmatch(r"([0-9]{1,2})([+*-])([0-9]{1,2})=",sequence)
        check(m,"two small operands")
        a,first,b=m.groups()
        a,b=int(a),int(b)
        observations=[]
        reasons=[]
        choices=[]
        before=self.calls+self.parser.calls
        def step(k):
            check(len(observations)<W["max_reads_per_goal"],"action budget")
            out=read(k)
            observations.append([k,out])
            return out
        def digits(n):
            seen=""
            for k in str(n):
                seen+=k
                if step(k)!=int(seen):
                    raise Failed("digit")
        def stage(left,op,right):
            physical=self.route(op)
            step(physical)
            digits(right)
            out=step("=")
            if self.arm!="weak" and out!=self.signature(left,right)[OPS.index(op)]:
                raise Failed("semantics")
            return out
        result=None
        state="aborted"
        for attempt in range(W["max_attempts"]):
            step("AC")
            try:
                digits(a)
                subtotal=stage(a,first,b)
                if cond:
                    cut,t,f=cond
                    take=self.parser.condition(subtotal,cut)
                    choices.append([subtotal,take])
                    suffix=t if take else f
                    check(re.fullmatch(r"[+*-][0-9]{1,2}",suffix),"bounded suffix")
                    result=stage(subtotal,suffix[0],int(suffix[1:]))
                else:
                    result=subtotal
                state="result"
                break
            except Unavailable:
                reasons.append("unavailable")
                state="refused"
                break
            except Failed as e:
                reasons.append(e.args[0])
                if self.arm in ("hia","direct") and len(self.edits)<W["max_writes"]:
                    self.learn(step)
        step("AC")
        return dict(outcome=state,value=result,observations=observations,reasons=reasons,
                    calls=self.calls+self.parser.calls-before,branches=choices,attempts=attempt+1,
                    writes=len(self.edits))

    def check_route(self,read):
        try:
            key=self.route("+")
        except Unavailable:
            return None
        read("AC")
        read("2")
        read(key)
        read("3")
        observed=read("=")
        read("AC")
        return observed

    def rollback(self,read):
        old=self.check_route(read)
        self.weight=W["initial"]
        self.direct={k:k for k in OPS}
        check(self.field()==W["initial"],"restore")
        return [old,self.check_route(read)]
