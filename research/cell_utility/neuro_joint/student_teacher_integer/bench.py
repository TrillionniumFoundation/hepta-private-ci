"""Stage-specific coordinator CPU and wall measurements. Run all paths in one process."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns,process_time_ns

from prefix import encoded
from ..student_teacher_dynamic import bench as sim,control
from . import table as t

HERE = Path(__file__).parent
check,q = sim.check,control.q
METHODS = ("full","rational","integer")
REPEATS = 3
PHASES = ("decode","maintain","request","models","total")
FILES = ("PLAN.md","bench.py","table.py","test_table.py","../student_teacher_dynamic/results.json",
         "../student_teacher_dynamic/bench.py","../student_teacher_dynamic/control.py",
         "../student_teacher_equivalence/classes.py","../student_teacher_withdraw/bench.py",
         "../student_teacher_stream/ledger.py","../student_trigger/router.py","../student_batches/selector.py")


class Original:
    def __init__(self):
        self.bank = t.l.Ledger(())

    def add(self,i,packets):
        for p in packets:
            self.bank.allowed.add((i,p.source))
            check(self.bank.receive(p))

    def remove(self,i):
        self.bank.withdraw([k for k in self.bank.active if k[0]==i])

    def ask(self,i):
        return control.request(self.bank,i)

    def models(self):
        return t.l.model(self.bank.tables())

    def snapshot(self):
        b = self.bank
        return encoded([1,sorted((k,n) for k,n in b.n.items() if n),
            [[s,k,b.present[s,k],[str(x) for x in row]] for (s,k),row in sorted(b.values.items())],
            [[i,s,1,[[k,[str(x) for x in row]] for k,row in sorted(p.states)]]
                for (i,s),p in sorted(b.active.items())]])


def step(algorithm,op,slot,raw,active,classes):
    # Each measured process gets its own decoding, validation, inventory and integer conversion.
    clocks = []
    def tick():
        clocks.append((perf_counter_ns(),process_time_ns()))
    tick()
    packets = [control.packet(slot,json.loads(frame)) for frame in raw]
    tick()
    if op=="join":
        algorithm.add(slot,packets)
    else:
        algorithm.remove(slot)
    tick()
    requests = {i:algorithm.ask(i) for i in active}
    canonical = {i:q.index(v,classes) for i,v in requests.items()}
    tick()
    models = algorithm.models()
    tick()
    costs = {}
    for axis,name in enumerate(("wall","cpu")):
        data = {k:clocks[j+1][axis]-clocks[j][axis] for j,k in enumerate(PHASES[:-1])}
        data["total"] = clocks[-1][axis]-clocks[0][axis]
        costs[name] = data
    return (requests,canonical,models),costs


def cold(algorithms,packets,active,answers,reference):
    old = algorithms["full"]
    b = old.bank
    check(answers["rational"]==answers["full"]==answers["integer"])
    check(answers["full"][2]==reference.fit(set(active)))
    check(old.snapshot()==algorithms["rational"].snapshot())
    for mode in ("rational","integer"):
        alg = algorithms[mode]
        check(alg.present==b.present and alg.n==b.n and set(alg.totals)==set(b.values))
        for k,row in alg.totals.items():
            check([F(v,alg.denominator) for v in row]==b.values[k])
        independent = t.Table(mode=="integer")
        for i in reversed(active):
            independent.add(i,[v for (who,_),v in packets.items() if who==i])
        check(independent.snapshot()==alg.snapshot() and independent.keys==alg.keys)
    # A separate archive fit of each fold verifies both the original table and all lookups.
    for i,expected in answers["full"][0].items():
        owners = [p for (slot,_),p in packets.items() if slot==i]
        check(t.m.projection(owners,reference.fit(set(active)-{i}))==expected)


def describe(epoch,op,algorithms,answers,previous,actual,raw):
    table = algorithms["integer"]
    requests,canonical,models = answers["full"]
    changed = sum(new!=previous.get(i) for i,new in canonical.items())
    check(actual["epoch"]==epoch and actual["operation"]==op and actual["active"]==len(canonical)
          and actual["requests"]==changed)
    return dict(epoch=epoch,operation=op,active=len(canonical),contacts=changed,reused=len(canonical)-changed,
                packets=sum(table.n.values()),source_states=len(table.totals),
                local_states=sum(len(v) for v in requests.values()),update_bytes=sum(map(len,raw)),
                queries=4*sum(len(v) for v in requests.values()),policy_states=sum(map(len,models.values())),
                denominator_bits=table.denominator.bit_length(),
                scaled_sum_bits=max((abs(x).bit_length() for v in table.totals.values() for x in v),default=0),
                state_bytes={k:len(a.snapshot()) for k,a in algorithms.items()})


def digest(costs):
    totals = {axis:{k:{p:[0]*REPEATS for p in PHASES} for k in METHODS} for axis in ("cpu","wall")}
    history = []
    for epoch,samples in enumerate(costs,1):
        step = {}
        for label in METHODS:
            step[label] = {}
            for axis in totals:
                for phase in PHASES:
                    readings = [v[label][axis][phase] for v in samples]
                    for j,value in enumerate(readings):
                        totals[axis][label][phase][j] += value
                    if phase=="total":
                        step[label][axis+"_ms"] = round(median(readings)/1e6,5)
        history.append(dict(epoch=epoch,**step))
    report = {}
    for axis,by_method in totals.items():
        report[axis+"_ms"] = {k:dict(median={p:round(median(v)/1e6,5) for p,v in data.items()},
                                     totals=[round(x/1e6,5) for x in data["total"]])
                              for k,data in by_method.items()}
    return dict(versions=history,**report)


def run(repo):
    prior = json.loads((HERE/"../student_teacher_dynamic/results.json").read_bytes())
    devices,packets,_,reference,_ = sim.old.collect(repo)
    slots = sorted(devices)
    common,_ = q.universal()
    states = [dict(full=Original(),rational=t.Table(False),integer=t.Table(True)) for _ in range(REPEATS)]
    ledger,clock,previous = [],[],{}
    active = set()
    for epoch,(op,slot) in enumerate(sim.schedule(slots),1):
        (active.add if op=="join" else active.remove)(slot)
        raw = [p.wire() for (i,_),p in packets.items() if i==slot] if op=="join" else []
        costs = []
        results = []
        for j,algorithms in enumerate(states):
            answers,times = {},{}
            shift = (epoch+j)%len(METHODS)
            for k in METHODS[shift:]+METHODS[:shift]:
                answers[k],times[k] = step(algorithms[k],op,slot,raw,sorted(active),common)
            results.append(answers)
            costs.append(times)
        check(all(answers==results[0] for answers in results))
        cold(states[0],packets,sorted(active),results[0],reference)
        record = describe(epoch,op,states[0],results[0],previous,prior["versions"][epoch-1],raw)
        previous = results[0]["integer"][1]
        ledger.append(record)
        clock.append(costs)
        print(f"checked {epoch} revisions",file=sys.stderr,flush=True)
    for family in states:
        check(not family["integer"].totals and family["integer"].denominator==1)
    for dev,ticket in devices.values():
        dev.revoke(ticket)
    check(not previous and len(ledger)==40 and len(reference.memo)==prior["fold_sets"])
    report = dict(versions=ledger,methods=METHODS,repeats=REPEATS,fold_sets=len(reference.memo),
                  contacts=sum(v["contacts"] for v in ledger),lookups=sum(v["queries"] for v in ledger),
                  discrepancies=0,empty=True,
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return report,digest(clock)


if __name__=="__main__":
    report,costs = run(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with open(sys.argv[2],"x") as out:
            print(json.dumps(costs,sort_keys=True,indent=2),file=out)
    print(json.dumps(report,sort_keys=True,indent=2))
