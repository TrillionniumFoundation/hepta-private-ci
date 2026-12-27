"""An SDK-only local four-tool experiment. No production actions."""
import asyncio
from importlib.metadata import version
from itertools import permutations
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from agents import ModelResponse,Usage,function_tool
from openai.types.responses import ResponseFunctionToolCall

from sdk_fixture import Script,TOOLS,COMMAND,Request,actor,execute,observe,permits,local,prefix,reply
from sdk_trial import checked,clean,offline_only,unit
from order_graph import (ALL,ARCS,PAIRS,TASKS,check,derived,next_pair,observe_pair,possible,
                         relations,respects,sort)

CUES = tuple(COMMAND)
IDS = tuple(prefix.ACTIONS["retail"].index(k) for k in TOOLS)
COLS = tuple(prefix.CUES.index(k) for k in CUES)
MAPS = tuple(permutations(ALL))


class Service:
    """Synthetic read-only tools enforce a fixture-local order and rolling sum."""
    def __init__(self,goal,relation,case):
        self.goal = goal
        self.relation = relation
        self.values = [1+(case*17+73*j)%401 for j in ALL]
        self.calls = []
        self.total = 0
        self.blocked = 0
        self.errors = 0
        self.tools = [self.reader(j) for j in ALL]

    def reader(self,j):
        @function_tool(name_override=TOOLS[j],failure_error_function=None)
        async def read(running:int)->str:
            """Read one local value with the sum returned from previous local reads."""
            await asyncio.sleep(0)
            valid = j in self.goal and j not in self.calls and running==self.total
            ready = all(a in self.calls for a,b in self.relation if b==j and a in self.goal)
            self.calls.append(j)
            self.errors += int(not valid)
            self.blocked += int(not ready)
            if valid and ready:
                self.total += self.values[j]
            return json.dumps(dict(total=self.total,accepted=bool(valid and ready)))
        return read

    def verify(self,result):
        ok = (not result.interruptions and not self.errors and not self.blocked and
              tuple(sorted(self.calls))==self.goal and
              result.final_output==str(sum(self.values[j] for j in self.goal)))
        check(not ok or respects(self.calls,self.relation))
        return ok


class Client(Script):
    """Only the plan and the local SDK responses are available to this model."""
    def __init__(self,steps):
        super().__init__(steps or ())

    async def get_response(self,system_instructions,input,*args,**kwargs):
        outputs = [json.loads(r["output"]) for r in input if isinstance(r,dict)
                   and r.get("type")=="function_call_output"]
        check(self.index==len(outputs))
        last = outputs[-1] if outputs else {"total":0,"accepted":True}
        if not last["accepted"] or self.index==len(self.steps):
            item = reply(last["total"])
        else:
            j = self.steps[self.index]
            self.index += 1
            item = ResponseFunctionToolCall(type="function_call",call_id=f"read{self.index}",
                                           name=TOOLS[j],arguments=json.dumps(dict(running=last["total"])))
        return ModelResponse(output=[item],usage=Usage(),response_id=None)


def request(goal,mapping,test):
    return Request(tuple(CUES[mapping.index(j)] for j in goal),"status" if test else "")


def plan(cues,fit,naive=False):
    mapping,witness = fit
    requested = sorted(mapping[CUES.index(q)] for q in cues if q in CUES)
    return tuple(requested) if naive else sort(requested,possible(witness))


async def teach(host,key,record,goal,world,mapping,serial,flip):
    order = goal if len(goal)==1 else observe_pair(world,goal,flip)
    a = Service(goal,world,serial)
    agent = actor(Client(order),a)
    req = request(goal,mapping,False)
    watch,session = observe(host,key,unit(serial,"ordered"),"arrival",req,agent)
    try:
        ok = a.verify(await execute(agent,watch))
        check(ok and watch.finish(verified=ok,current=session)=="learned")
        check(tuple(a.calls)==order)
        # Independent reference only. The planner sees no example list.
        record.append((Request(tuple(CUES[i] for i in goal),""),order!=goal,req))
    finally:
        watch.cancel()


def reference(record):
    # Use recoded cues but exact executed action names in sdk_trial.readd.
    class Example:
        def __init__(self,target,req):
            self.cues,self.plan = req.cues,target.plan
    return [(Example(t,r),backward) for t,backward,r in record]


def state(host):
    return derived(host._store._read()[2],IDS,COLS)


async def students(case,fit,world,mapping,naive=False):
    out = []
    for i,goal in enumerate(TASKS):
        path = plan(request(goal,mapping,True).cues,fit,naive)
        service = Service(goal,world,5000+case*5+i)
        result = await execute(actor(Client(path),service))
        ok = service.verify(result)
        check(service.errors==0 and len(service.calls)<=len(goal))
        check(ok==(path is not None and respects(path,world)))
        if path is None:
            check(not service.calls)
        out.append([int(ok),int(path is None),service.blocked,len(service.calls)])
    return out


async def one(case,world):
    mapping = MAPS[case%len(MAPS)]
    with TemporaryDirectory() as folder,local(folder) as host:
        left,dup,right = (permits(host) for _ in range(3))
        record = []
        serial = 0
        async def add(key,goal,flip):
            nonlocal serial
            serial += 1
            await teach(host,key,record,goal,world,mapping,serial,flip)
        results = {}
        for goal in [*((j,) for j in ALL),*PAIRS]:
            await add(left,goal,False)
        checked(host,reference(record))
        first = state(host)
        initial = host._store._read()[2].copy()
        results["bag"] = await students(case,first,world,mapping,True)
        results["first"] = await students(case,first,world,mapping)
        for goal in PAIRS:
            await add(dup,goal,False)
        check(state(host)==first)
        results["repeat"] = await students(case,state(host),world,mapping)
        checked(host,reference(record))
        check(host.withdraw(dup[0])==2)
        del record[10:]
        check(np.array_equal(initial,host._store._read()[2]))
        asked = []
        while True:
            fit = state(host)
            p = next_pair(possible(fit[1]),asked)
            if p is None:
                break
            check(p not in asked)
            asked.append(p)
            await add(right,p,True)
        checked(host,reference(record))
        active = state(host)
        results["active"] = await students(case,active,world,mapping)
        for p in PAIRS:
            if p not in asked:
                await add(right,p,True)
        checked(host,reference(record))
        full = state(host)
        check(possible(full[1])==world)
        results["full"] = await students(case,full,world,mapping)
        check(host.withdraw(right[0])==2)
        check(state(host)==first and np.array_equal(initial,host._store._read()[2]))
        check(host.withdraw(left[0])==2)
        checked(host,[])
        clean(folder,[*left,*dup,*right])
        check(serial==22)
        def bits(f):
            return sum(1<<i for i,e in enumerate(ARCS) if e in f[1])
        return dict(case=case,lessons=serial,asked=[PAIRS.index(a) for a in asked],
                    received=[bits(f) for f in (first,active,full)],scores=results)


async def run(start,stop):
    check(version("openai-agents")=="0.30.0" and 0<=start<stop<=219)
    for case,world in enumerate(relations()):
        if start<=case<stop:
            print(json.dumps(await one(case,world),sort_keys=True,separators=(",",":")),flush=True)


if __name__=="__main__":
    offline_only()
    asyncio.run(run(*map(int,sys.argv[1:3])))
