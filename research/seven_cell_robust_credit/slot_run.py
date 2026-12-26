"""Validate each candidate position by live reads before committing the new memory state."""
from collections import Counter
from pathlib import Path
import json
import sys

from slot_model import ENVIRONMENTS,N,PLAN,Q,Native,Stream,bound,check,digest,dump,layout,pin
from tele_driver import groups
from tele_fit import HERE,assess,bill,bits,read
from tele_policy import Ops,Reader,Ticket,decide
from tele_read import DETAIL,LOOKUP,Simulator,disclosed


def inputs(repo,root):
    tasks,train,b = groups(repo,"B")
    tasks,_,c = groups(repo,"C")
    ids = [*train,*b,*c]
    check(len(set(ids))==len(ids)==2226,"partitions")
    answers = []
    for phase,keys in (("B",b),("C",c)):
        log = root/(phase+".log")
        check(digest(log)==read("tele_run_"+phase+".json")["digest"],"known trajectory")
        saved = json.loads(log.read_bytes())
        for _,item in saved:
            action,calls,_,_,error = item["line"]
            check(not error,"control")
            answers.append([action,calls])
        check(len(saved)==len(keys),"log length")
    return tasks,ids,[None]*len(train)+answers


def issue(sim,control,task,order,physical):
    number,away,reason = disclosed(task)
    case = sim.open(task["initial_state"])
    gate = Ticket(case)
    positions = {}
    def invoke(name,**args):
        value = gate.invoke(name,**args)
        if name==LOOKUP:
            codes = value.line_ids
            check(len(codes)==3 and len(set(codes))==3,"three entries")
            visible = [codes[k] for k in physical]
            positions.update({line:k for k,line in enumerate(visible)})
            return value.model_copy(update={"line_ids":[visible[k] for k in order]})
        if name==DETAIL:
            check(value.line_id==args["id"] and value.line_id in positions,"scoped read")
        return value
    client = Reader(invoke,number)
    output = decide(control,client,reason.startswith("Your phone"),int(away),0)
    position = positions[client.lid]
    check(order.index(position)+1==case.audit.count(DETAIL),"paid rank")
    return position,output,case.audit


class Budget:
    def __init__(self,initial):
        self.minimum = min(initial)
        self.total = [0]*N
        self.once = [0]*N
        self.count = self.drawn = self.mean = 0
        self.peak = [-float("inf")]*2

    def append(self,loss,weights,chosen):
        prior = min(self.total)
        for i,x in enumerate(loss):
            self.once[i] = min(self.once[i],prior)+x
            self.total[i] += x
        self.count += 1
        self.drawn += loss[chosen]
        self.mean += sum(p*x for p,x in zip(weights,loss,strict=True))
        for j,base in enumerate([self.total,self.once][:min(self.count,2)]):
            gap = self.mean/Q-min(base)
            self.peak[j] = max(self.peak[j],gap)
            check(gap<=bound(self.count,j,self.minimum)+1e-9,"prefix regret")

    def show(self):
        return dict(n=self.count,start_minimum=self.minimum,extra=self.drawn,expected_numerator=self.mean,experts=self.total,
                    best_static=min(self.total),best_single_switch=min(self.once),peak_gap=self.peak,
                    bound=[round(bound(self.count,j,self.minimum),8) for j in range(2)])


def run(repo,tele,slots,root,env):
    api = Native(slots)
    client = Ops(tele)
    try:
        data,ids,saved = inputs(repo,root)
        sim = Simulator(repo)
        check(sim.snapshot.names==read("tele_checks.json")["bindings"],"snapshot")
        current = Stream(api)
        all_steps = Budget(current.weights)
        outputs = []
        actual = Counter()
        history = []
        indexed = 0
        intervals = {}
        for phase,n in (("A",55),("B",543),("C",1628)):
            counter,counts,labels = Counter(),Counter(),Counter()
            stage = Budget(current.weights)
            start = indexed
            for _ in range(n):
                t = indexed
                indexed += 1
                task = data[ids[t]]
                action = current.propose()
                pos,z,log = issue(sim,client,task,action,layout(env,t))
                loss,weights,chosen = current.finish(pos)
                check(action.index(pos)==loss[chosen],"selected position")
                gold,unknown = bits(task)
                f,h,cost,net,status = assess(z,gold,unknown,bill(log))
                check(not status and h==1,"unchanged tool set")
                if saved[t] is not None:
                    answer,prior = saved[t]
                    check(answer==z and prior.count(DETAIL)==2 and
                          [u for u in prior if u!=DETAIL]==[u for u in log if u!=DETAIL],"frozen control")
                    check(net-(f-bill(prior))==64*(1-loss[chosen]),"net saving")
                stage.append(loss,weights,chosen)
                all_steps.append(loss,weights,chosen)
                counter.update(net=net,cost=cost,hits=h)
                counts.update(log)
                actual.update(log)
                labels[pos] += 1
                outputs.append([pos,z,loss,weights,chosen,log])
                history.append(pos)
            check(counts[DETAIL]==n+stage.drawn,"call count")
            # Exhaustive split check, independent of the prefix recurrence.
            prefix = [0]*N
            best = sum(stage.total)
            for row in outputs[start:]:
                best = min(best,min(prefix)+min(t-p for t,p in zip(stage.total,prefix,strict=True)))
                prefix = [a+b for a,b in zip(prefix,row[2],strict=True)]
            check(best==min(stage.once),"one change")
            intervals[phase] = dict(stage.show(),paid=dict(counter),calls=dict(counts),positions=dict(labels))
        return dict(environment=env,groups=intervals,all=all_steps.show(),calls=dict(actual),
                    history=pin(bytes(history)),steps=pin(dump(outputs)),ids=pin(dump(ids)),plan=PLAN,
                    code={k:digest(HERE/k) for k in ("slot_run.py","slot_model.py","slot_check.json",
                        "tele_driver.py","tele_read.py","tele_policy.py","tele_run_B.json","tele_run_C.json")})
    finally:
        api.close()
        client.close()


if __name__=="__main__":
    env = sys.argv[5]
    check(env in ENVIRONMENTS,"scenario")
    print(json.dumps(run(*map(Path,sys.argv[1:5]),env),sort_keys=True,indent=2))
