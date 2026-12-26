"""Drive real opt-in price tests. The scorer holds the targets. No interval enters a scalar slot."""
from collections import Counter
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

from agentd_hia import ONE,PIN,mapped
from priced_supervise import Assessor,expected
from sense_prepare import HERE,check,digest,dump,pin,put
from sharp import FREE,Kernel,LOCK
from tele_live import SLOTS,exercise

FEED = "bf045d2b9bb217b5ec5d64e003773335ee95d9f1be66818afc9d2f3545201a30"


class MissingReview(Exception):
    """At least two alternative scores still fit the observations."""


def load(folder):
    check(digest(HERE/"sharp_feed.json")==FEED,"fixed inputs")
    note = json.loads((HERE/"sharp_feed.json").read_bytes())
    check(digest(folder/"arms")==note["proposals"] and note["source"]==digest(HERE/"sharp_feed.py") and
          note["plan"]==digest(HERE/"SHARP_HOST_PLAN.md"),"packets")
    return note,json.loads((folder/"arms").read_bytes())


class Reviewer:
    def __init__(self,folder,w,j):
        self.child = subprocess.Popen([sys.executable,"-B","-I","-S",str(HERE/"sharp_reviewer.py"),str(folder),
                                       FEED,str(w),str(j)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        check(self.child.stdout.readline()=="ready\n","scorer")
        self.total = Counter()

    def ask(self,slot,role,ids,kind):
        self.child.stdin.write(json.dumps([slot,role,ids])+"\n")
        self.child.stdin.flush()
        response = json.loads(self.child.stdout.readline())
        check(len(response)==len(ids) and all(type(x) is int and 0<=x<=10000 for x in response),"scores")
        self.total[kind] += len(ids)
        self.total["requests"] += 1
        return response

    def close(self):
        self.child.stdin.close()
        check(self.child.wait(timeout=5)==0 and not self.child.stdout.read(),"reviewer shutdown")
        self.child.stdout.close()


def settle(api,agent,items,slot,pair,role,allow_review):
    n = len(items)
    observed = agent.ask(slot,role,list(range(n)),"primary")
    left,right = pair[role],pair[1-role]
    gaps = []
    pending = []
    count = Counter()
    for index,(row,r) in enumerate(zip(items,observed,strict=True)):
        mask,alt = row[left],row[right]
        if mask==alt:
            count["equal"] += 1
            lo,hi = r,r
        else:
            lo,hi = api.interval(FREE,mask,alt,r)
            if lo==hi:
                count["inferred"] += 1
            else:
                count["reviewed"] += 1
                pending.append(index)
        gaps.append([lo,hi])
    if pending and not allow_review:
        raise MissingReview
    answers = agent.ask(slot,1-role,pending,"supplement") if pending else []
    repeats = dict(zip(pending,answers,strict=True))
    values = []
    for pos,(lo,hi) in enumerate(gaps):
        value = lo if lo==hi else repeats[pos]
        check(lo<=value<=hi,"outside feasible interval")
        values.append(value)
    totals = [sum(observed),sum(values)]
    if not role:
        totals.reverse()
    delta = totals[0]-totals[1]
    g = ((abs(delta)+8*n)//(16*n))*(1 if delta>=0 else -1)
    check(-625<=g<=625 and abs(16*n*g-delta)<=8*n and sum(count.values())==n,"fee")
    hidden = [observed if role==0 else values,values if role==0 else observed]
    return dict(n=n,first=role,totals=list(reversed(totals)),gain=g,counts=count,readback=pin(dump(hidden)))


class Live(Assessor):
    def __init__(self,api,agent,cases,pair,ops,allow_review):
        self.api,self.agent,self.cases,self.pair,self.ops = api,agent,cases,pair,ops
        self.allow_review = allow_review
        self.total,self.errors,self.events = Counter(),[],[]
        self.used = 0
        self.queue,self.values = [],[]
        self.pending = self.report = None
        self.slot = -1

    def exchange(self,tag,buf):
        check(self.report is None and not self.errors,"closed")
        if tag=="gate":
            frame = stage,old,new = struct.unpack("<Bqq",buf)
            check(stage in (1,2,3) and 0<=old<=ONE and 0<=new<=ONE,"gate")
            value = self.ops["lineage_pick"](ONE-old,0,ONE-new,0,0)
            check(value==int(new>old),"comparison")
            data = bytes((stage,value))
            self.total[("","predict","evaluate","recover")[stage]] += 1
        else:
            frame = stage,index,action,arg = struct.unpack("<BBBq",buf)
            check(tag=="case" and action in (0,1) and 1<=stage<=4,"frame")
            value = 2
            if stage==1:
                check(self.slot<5 and not self.queue and self.pending is None,"commit")
                self.slot += 1
                ref,*indices = SLOTS[self.slot]
                check(index==ref and (arg==2 if len(indices)==1 else arg in (0,1)),"indices")
                self.queue = list(zip(indices,[action] if arg==2 else [action,arg],strict=True))
            elif stage==2:
                check(self.queue and self.pending is None and arg==2,"score order")
                check(self.queue.pop(0)==(index,action),"precommitted")
                if self.slot==len(self.values):
                    paid = settle(self.api,self.agent,self.cases[self.slot],self.slot,
                                  self.pair,action,self.allow_review)
                    self.values.append(paid)
                value = self.values[self.slot]["gain"]
                self.pending = index,action,(2048+(2*action-1)*value)<<20
            elif stage==3:
                check(self.pending==(index,action,arg),"acknowledgment")
                self.pending = None
            else:
                check(not self.queue and not self.pending and index==0 and self.slot==5 and arg in (0,1),"cold")
                # No alternative or missing review is needed for the cold deployment.
                score = self.agent.ask(6,arg,list(range(len(self.cases[6]))),"cold")
                self.report = [arg,len(score),sum(score),pin(dump(score))]
            self.total[("","commit","scored","acknowledged","reopened")[stage]] += 1
            data = struct.pack("<BBq",stage,index,value)
        self.used += 1
        self.events.append((tag,frame,value))
        return data

    def result(self):
        trace,host = expected([item["gain"] for item in self.values])
        check(not self.errors and self.report is not None and self.events==trace,"receipt sequence")
        return dict(host=dict(host,counts=dict(self.total)),cold=self.report,asks=dict(self.agent.total),
                    prices=self.values,trace=pin(dump(trace)))


def run(crate,package,image,folder,out,limit):
    note,visible = load(folder)
    check(1<=limit<=48,"trajectory count")
    out.mkdir(mode=0o700)
    owned = []
    api = Kernel(image)
    try:
        ops = mapped(package,owned)
        for index in range(limit):
            w,j = divmod(index,6)
            reviewer = Reviewer(folder,w,j)
            try:
                judge = Live(api,reviewer,visible[w],note["pairs"][j],ops,True)
                result = exercise(crate,judge,(w,j))
            finally:
                reviewer.close()
            put(out/f"receipt{index:02d}",dump(result))
            print(index,result["host"]["adopted"],result["asks"],flush=True)
        info = dict(feed=FEED,package=PIN,review=LOCK,checks=api.counts,
                    sources={k:digest(HERE/k) for k in ("sharp_live.py","sharp_reviewer.py","sharp.py",
                             "tele_live.py","priced_supervise.py","priced_trial.rs","agentd_hia.py","quarter_bare.py")},
                    records=[json.loads((out/f"receipt{i:02d}").read_bytes()) for i in range(limit)])
        put(out/"receipts",dump(info))
    finally:
        api.close()
        while owned:
            os.close(owned.pop())


if __name__=="__main__":
    run(*map(Path,sys.argv[1:6]),int(sys.argv[6]))
