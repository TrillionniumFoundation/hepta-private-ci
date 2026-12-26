"""Exercise the public-only driver, including observation failures and timing."""
import sys
sys.dont_write_bytecode = True
import agent
import service as s
import time
import statistics
from pathlib import Path
import json
from hashlib import sha256
from fractions import Fraction as F

def exercise():
    data=json.loads(Path(__file__).with_name("results.json").read_bytes())
    assert agent.ETA==F(data["frozen_eta"])
    proposals=s.worlds.sample(s.core.SEED1,s.core.N,"risk_test")
    times=[]
    checks=0
    rejection=0
    for p in proposals[:10]:
        t=time.process_time()
        table=agent.compile_plan(p)
        times.append(time.process_time()-t)
        g=s.build(p,s.OWN)
        a=s.service_policy(g,agent.ETA)
        original=s.ex
        states=sorted(original.ENUM(original.CTX,p,True,5461).values(),key=lambda x:x["tick"])
        for n,(i,c) in enumerate(g.aug["keys"]):
            assert table[s.context.canonical(states[i]),c]==a[n]
            checks+=1
        # No full graph or posteriors are sent back to the streaming consumer.
        for signal in ("failure",0,1):
            it=agent.stream(p)
            step=next(it)
            count=1
            while not step["terminal"]:
                event=None
                if step["due"] is not None:
                    event={"observation_tick":step["due"]}
                    if signal=="failure":
                        event["failure"]=True
                    else:
                        event["observation"]=signal
                count+=1
                step=it.send(event)
            assert count<=7 and step["action"] in (4,5)
            assert next(it,None) is None
        it=agent.stream(p)
        node=next(it)
        try:
            it.send({"observation":True,"observation_tick":node["tick"]+3})
        except ValueError:
            rejection+=1
        else:
            raise AssertionError("out-of-order input accepted")
    print(json.dumps(dict(worlds=len(times),plans_checked=checks,unexpected_rejected=rejection,
                          cpu_seconds_per_new_world=times,median_cpu_seconds=statistics.median(times),
                          driver_sha256=sha256(Path(agent.__file__).read_bytes()).hexdigest(),
                          eta=str(agent.ETA)),indent=2,sort_keys=True))


if __name__=="__main__":
    exercise()
