"""Real SDK Runner with local synthetic books. No provider and no online inference."""
import asyncio
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from sdk_student import (HERE,TESTS,SERVICES,VOCAB,Episode,body,models,need,observe,setup,
                         summarize,tasks)


async def exercise(owner,prefix):
    import sdk_fixture as f
    import sdk_trial as upstream
    upstream.offline_only()
    need(tuple(f.COMMAND)==VOCAB and tuple(f.COMMAND.values())==SERVICES,"tools")
    ref = json.loads((HERE/"sdk_student.json").read_bytes())["results"]

    class Student(f.Script):
        def __init__(self,policy,cues):
            super().__init__(())
            self.current = Episode(policy,tuple(cues))

        def choose(self):
            return self.current.choose()

    async def run_script(host,permits,session_id,item,i,reverse):
        ledger = f.Books(i)
        order = item.plan[::-1] if reverse else item.plan
        agent = f.actor(f.Script(order),ledger)
        watch,fresh = f.observe(host,permits,session_id,"arrival",item,agent)
        try:
            result = await f.execute(agent,watch)
            passed = ledger.verify(item,result)
            need(watch.finish(verified=passed,current=fresh)=="learned" and passed,"fit")
            need(tuple(ledger.done)==order,"actual training order")
            return tuple(item.cues),tuple(ledger.done)
        finally:
            watch.cancel()

    async def test(policy,item,n):
        # The model sees no plan, expected values, example index, or shadow proposal.
        ledger = f.Books(n)
        learner = Student(policy,item.cues)
        result = await f.execute(f.actor(learner,ledger))
        done = learner.current
        need(done.done==ledger.done and not result.interruptions and done.end,"executed calls")
        checked = ledger.verify(item,result)
        record = done.result(item.plan,checked)
        return [list(ledger.done),done.end,record]

    for p in ("fit",*TESTS):
        observed = [(tuple(r.cues),tuple(r.plan)) for r in f.problems(p)]
        need(observed==list(tasks(p)),"same fixture")
    report = {}
    run_id = 0
    teach = 0
    with TemporaryDirectory() as tmp, f.local(tmp) as host:
        grants = [f.permits(host) for _ in range(2)]
        saved = [[],[]]
        for stage,keep in (("first",[0]),("both",[0,1]),("second",[1]),("empty",[])):
            if stage in ("first","both"):
                actor = keep[-1]
                for i,item in enumerate(f.problems("fit")):
                    unit = upstream.unit(i,"teacher"+str(actor))
                    row = await run_script(host,grants[actor],unit,item,i+100*actor,actor==1)
                    saved[actor].append(row)
                    teach += 1
            else:
                actor = 0 if stage=="second" else 1
                host.withdraw(grants[actor][0])
                saved[actor].clear()
            entries = [r for i in keep for r in saved[i]]
            total = host._store._read()[2]
            need(np.array_equal(total,observe(owner,entries)),"projection")
            need(sha256(total.astype("<i8").tobytes()).hexdigest()==ref[stage]["head"],"training")
            before = host._store._read()[-1]
            policies,_ = models(owner,prefix,entries,total)
            results = {}
            for p in TESTS:
                checks = {}
                for name,policy in policies.items():
                    rows = []
                    for item in f.problems(p):
                        run_id += 1
                        rows.append(await test(policy,item,500+run_id))
                    row = [summarize([v[2] for v in rows]),sha256(body(rows)).hexdigest()]
                    need(row==ref[stage]["tally"][p][name],"trajectory mismatch "+stage+p+name)
                    checks[name] = row
                results[p] = checks
            need(results==ref[stage]["tally"] and host._store._read()[-1]==before,"frozen evaluation")
            report[stage] = dict(actions=int(total[:,64,64].sum()),sessions=len(entries),
                                 summary=sha256(body(results)).hexdigest())
            print(stage,teach,run_id,file=sys.stderr,flush=True)
        need(not host._store._read()[2].any() and saved==[[],[]],"withdrawn")
        upstream.clean(tmp,[k for group in grants for k in group])
    return dict(versions={n:version(n) for n in ("openai-agents","openai","numpy")},
                teachers=teach,students=run_id,states=report)


if __name__=="__main__":
    print(body(asyncio.run(exercise(*setup(os.environ["NEIGHBOR"])))).decode())
