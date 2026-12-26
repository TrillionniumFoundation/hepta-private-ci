"""Two authorized local policies with closed-loop SDK execution. Only synthetic read-only books."""
import asyncio
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from open_decoder import BASE,Engine,body,require
from open_source import Checkpoint,crosscheck,template_check
from open_tasks import LETTERS,TOOLS,examples,features
from open_stream import Observer,audit_stream
from sdk_student import setup

MODES = ("free","once")


def choose(scores,history,mode):
    require(mode in MODES and len(scores)==5 and np.isfinite(scores).all(),"policy")
    allowed = [i for i,a in enumerate(LETTERS) if mode=="free" or a not in history]
    return max(allowed,key=lambda i:scores[i])


def step(scores,history,mode):
    a = LETTERS[choose(scores,history,mode)]
    if a=="E":
        return "finish",None
    if len(history)>=4:
        return "limit",None
    return None,a


def replay(mode,steps):
    history = ""
    for j,(prior,scores) in enumerate(steps):
        require(prior==history,"history")
        end,a = step(scores,prior,mode)
        if end is not None:
            require(j==len(steps)-1,"trailing")
            return history,end
        history += a
    raise ValueError("unfinished")


class Teacher:
    def __init__(self,bank,engine):
        self.bank = bank
        self.engine = engine
        self.tokens = self.calls = self.time = 0

    def request(self,text):
        # First hidden representation captured before the teacher's own first action.
        # Reuse an identical prefix only within the two comparisons on one request.
        cache = {}
        hidden = []
        def decision(history):
            if history not in cache:
                tic = perf_counter_ns()
                z,v,n = self.bank.query(self.engine,text,history)
                self.time += perf_counter_ns()-tic
                self.tokens += n
                self.calls += 1
                if not history:
                    hidden.append(z)
                cache[history] = v.tolist()
            return cache[history]
        return decision,hidden


@dataclass(frozen=True)
class Check:
    plan:tuple


def import_fixture():
    setup(os.environ["NEIGHBOR"])
    import sdk_fixture as f
    from sdk_trial import offline_only
    from agents import set_tracing_disabled
    from agents.tracing import set_trace_provider
    from agents.tracing.provider import DefaultTraceProvider
    offline_only()
    set_trace_provider(DefaultTraceProvider())
    set_tracing_disabled(True)
    require(tuple(f.TOOLS)==TOOLS,"SDK actions")
    return f


async def run(f,index,mode,predict,goal):
    class Model(f.Script):
        def __init__(self):
            super().__init__(())
            self.history = ""
            self.end = None
            self.decisions = []

        def choose(self):
            require(self.end is None,"already ended")
            scores = predict(self.history)
            self.decisions.append((self.history,scores))
            self.end,letter = step(scores,self.history,mode)
            if self.end:
                return "reply"
            self.history += letter
            return TOOLS[LETTERS.index(letter)]

    ledger = f.Books(index)
    agent = Model()
    final = await f.execute(f.actor(agent,ledger))
    require(not final.interruptions and agent.end,"fixture")
    actual = "".join(LETTERS[TOOLS.index(v)] for v in ledger.done)
    require((actual,agent.end)==replay(mode,agent.decisions),"SDK replay")
    check = Check(tuple(TOOLS[LETTERS.index(v)] for v in goal))
    matched = ledger.verify(check,final)
    require(matched==(sorted(actual)==list(goal)),"set and sum")
    return [actual,agent.end,bool(matched and agent.end=="finish"),agent.decisions]

def report(traces):
    counts = {}
    catalog = list(examples())
    for mode,rows in traces.items():
        require(len(rows)==len(catalog),"episodes")
        for (split,text,goal),(actual,end,ok,log) in zip(catalog,rows,strict=True):
            require((actual,end)==replay(mode,log),"choices")
            require(ok==(sorted(actual)==list(goal) and end=="finish"),"goal")
            if mode=="once":
                require(len(set(actual))==len(actual) and end=="finish","masked")
            key = mode+"_"+split+("_small" if len(goal)<=2 else "_large")
            vector = [1,int(ok),len(actual),int(end=="limit"),int(len(set(actual))!=len(actual)),
                      int(bool(set(actual)-set(goal))),int(bool(set(goal)-set(actual)))]
            totals = counts.setdefault(key,[0]*len(vector))
            for i,n in enumerate(vector):
                totals[i] += n
    return counts


async def evaluate(f,teacher):
    traces = {m:[] for m in MODES}
    feats = []
    items = list(examples())
    _,matrix = features(items)
    observers = {m:Observer(m) for m in MODES}
    for index,(split,text,goal) in enumerate(items):
        decision,z = teacher.request(text)
        decision("")
        for m in MODES:
            observers[m].start(index,matrix[index],z[0])
        for m in MODES:
            row = await run(f,index,m,decision,goal)
            observers[m].complete(index,split,row[0],row[2])
            traces[m].append(row)
        require(len(z)==1,"initial state")
        feats.append(z[0])
    h = np.array(feats,dtype="<f4")
    audited = {m:audit_stream(m,items,matrix,h,traces[m]) for m in MODES}
    require(all(observers[m].digest()==audited[m]["trace"] for m in MODES),"online replay")
    return traces,h,audited


def main(folder,key,library,out):
    templates = template_check(folder,key)
    require(templates==json.loads((BASE/"open_templates.json").read_bytes())[key],"tokenization")
    bank = Checkpoint(folder,key)
    f = import_fixture()
    with Engine(library,bank.shape,bank) as engine:
        checks = crosscheck(bank,engine)
        print("validation",body(checks).decode(),file=sys.stderr,flush=True)
        teacher = Teacher(bank,engine)
        traces,features,audited = asyncio.run(evaluate(f,teacher))
    result = dict(key=key,online=audited,checks=checks,calls=teacher.calls,tokens=teacher.tokens,
                  wall=teacher.time,counts=report(traces),traces=sha256(body(traces)).hexdigest(),
                  embeddings=sha256(features.tobytes()).hexdigest())
    out.mkdir(mode=0o700)
    np.save(out/"embeddings.npy",features,allow_pickle=False)
    (out/"actions.json").write_bytes(body(traces))
    (out/"report.json").write_bytes(body(result)+b"\n")
    return result


if __name__=="__main__":
    print(body(main(sys.argv[1],sys.argv[2],sys.argv[3],Path(sys.argv[4]))).decode())
