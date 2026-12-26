"""Exercise HIA corrections at every synchronization and HIA choice at every decision."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from time import process_time_ns as cpu

import numpy as np

from interval_runtime import PAIR,OFFSET,CAP,Kernel,proposal,selection,check
from online_run import TEST,panel_cases
from ticket_env import STOP,Session,body,expert,play,runtime
from ticket_fit import SEEDS
from ticket_online import HERE,PairMap,WIDTHS,STREAMS,setup,stream_cases,descriptor,name
from ticket_proof import local,types
from ticket_run import bits,complete


def load(n):
    return json.loads((HERE/(n+".json")).read_bytes())


def scorebook(api):
    """Only synthetic, observable candidate rows. No test traces or host data."""
    _,mapper,bench = setup(api)
    rows = {}
    for g,old,eq in types():
        for dirty,loaded,failure in product((False,True),repeat=3):
            x = local(g,old,eq,dirty,loaded,failure)
            for r in x:
                raw = r.tobytes()
                rows[raw] = [int(bench[s](r[None,:])[0]) for s in SEEDS]
    def code(raw):
        return int.from_bytes(np.packbits(np.frombuffer(raw,np.uint8),bitorder="little").tobytes(),"little")
    values = [[code(k),*v] for k,v in rows.items()]
    check(len({v[0] for v in values})==len(values),"packing")
    check(all(-OFFSET<=x<OFFSET for r in values for x in r[1:]),"range")
    return dict(seeds=list(SEEDS),keys=sorted(mapper.keys),scores=sorted(values))


class Bridge:
    def __init__(self,folder,book,seed,stats):
        self.join = Kernel(folder,"join_interval")
        self.choose = Kernel(folder,"select_interval")
        self.seed = seed
        self.stats = stats
        check(book["seeds"]==list(SEEDS) and book["keys"]==load("online_lock")["keys"],"basis")
        self.mapper = PairMap(book["keys"])
        self.base = {np.unpackbits(np.frombuffer(k.to_bytes(8,"little"),dtype=np.uint8),
                                   bitorder="little").tobytes():v[SEEDS.index(seed)]+OFFSET
                     for k,*v in book["scores"]}
        # This is a replay of the two directions discovered by the upstream online run.
        self.active = sorted({item[0] for group in load("online_sources").values()
                              for items in group for item in items})
        check(len(self.active)==2,"profile")
        self.slot = {k:j+1 for j,k in enumerate(self.active)}
        self.basis = self.merge([])

    def merge(self,records,margin=1):
        self.stats["merges"] += 1
        data = proposal(self.seed,2,margin,records)
        return self.join.once(data,32,32)

    def state(self):
        return {k:z[0] for k,z in zip(self.active,PAIR.iter_unpack(self.basis),strict=True) if z[0]}

    def columns(self,x):
        keys = self.mapper.encode(x)
        check(all(len(r)<=1 for r in keys),"separable")
        return [(self.base[row.tobytes()],self.slot[r[0]] if r else 0)
                for row,r in zip(x,keys,strict=True)]

    def decide(self,pairs):
        self.stats["choices"] += 1
        data = selection(self.basis,pairs)
        index,value = PAIR.unpack(self.choose.once(data,16,0))
        check(index<len(pairs),"choice range")
        return index

    def action(self,x):
        return self.decide(self.columns(x))


def episode(api,case,bridge):
    session = Session(api,case)
    record = None
    query = []
    for _ in range(3+8*len(case.requests)):
        choices = session.view.candidates()
        x = session.view.features(choices)
        pairs = bridge.columns(x)
        j = bridge.decide(pairs)
        if j==STOP and any(i for _,i in pairs):
            y = choices.index(expert(session.view,case.style))
            query.append(y)
            a,k = pairs[y]
            b,c = pairs[STOP]
            check(k and not c and b>=a,"one unseen active row")
            record = (bridge.seed,k-1,1,a,b)
        session.apply(choices[j])
        if session.stopped:
            break
    metrics = session.evaluate()
    return metrics,record,sha256(body([query,session.actions,complete(metrics)])).hexdigest()


def train(api,bridge,groups,ledgers):
    seen = None
    for width in WIDTHS:
        for i in range(STREAMS):
            expected = groups[f"active_{width}"][i]
            source = ledgers[f"{bridge.seed}_{width}_{i}"]
            records = []
            bridge.basis = bridge.merge([])
            completed = []
            history = sha256()
            for j,case in enumerate(stream_cases(i)):
                result,record,trace = episode(api,case,bridge)
                change = {}
                completed.append(result["success"])
                bridge.stats["stream_episodes"] += 1
                if record is not None:
                    records.append(record)
                    change[bridge.active[record[1]]] = record[4]-record[3]+1
                    bridge.stats["proposals"] += 1
                check([list(t) for t in change.items()]==source[j],"retained correction")
                history.update(body([case.public_key(),trace,change]))
                if (j+1)%width==0:
                    bridge.basis = bridge.merge(records)
                    bridge.stats["barriers"] += 1
            check(history.hexdigest()==expected[4] and bits(completed)==expected[1],"training trace")
            check(name(descriptor(bridge.seed,False,bridge.state()))==expected[5],"training result")
            check(bridge.merge(list(reversed(records))+records)==bridge.basis,"replicas")
            check(seen is None or bridge.basis==seen,"common policy")
            seen = bridge.basis
            for j,record in enumerate(records):
                remaining = records[:j]+records[j+1:]
                reduced = bridge.merge(remaining)
                bridge.stats["withdraw_changes"] += int(reduced!=bridge.basis)
                bridge.stats["withdrawals"] += 1
                check(bridge.merge(remaining+[record])==bridge.basis,"reinsert")
            for k in range(2):
                reduced = bridge.merge([r for r in records if r[1]!=k])
                bounds = list(PAIR.iter_unpack(reduced))
                check(bounds[k]==(0,CAP) and bounds[1-k][0]>0,"coordinate withdrawal")
                bridge.stats["whole_withdrawals"] += 1
            bridge.stats["streams"] += 1
    return records


def boundary(bridge,records):
    original = bridge.basis
    report = []
    for g in (1,2):
        x = local(g)
        pairs = bridge.columns(x)
        targets = [i for i,pair in enumerate(pairs) if pair[1]]
        check(len(targets)==1 and bridge.decide(pairs)==targets[0],"positive decision")
        j = targets[0]
        pos = pairs[j][1]-1
        adjusted = list(PAIR.iter_unpack(original))
        level,cap = adjusted[pos]
        check(level+pairs[j][0]==pairs[STOP][0]+1,"strict unit")
        adjusted[pos] = (level-1,cap)
        bridge.basis = b"".join(PAIR.pack(*a) for a in adjusted)
        check(bridge.decide(pairs)==STOP,"one-tick tie")
        opposite = (bridge.seed,pos,2,pairs[j][0],pairs[STOP][0])
        code,_ = bridge.join.checked(proposal(bridge.seed,2,1,records+[opposite]),32,32)
        check(code==3,"opposing")
        report.append([g,level,code])
        bridge.basis = original
    return report


def test(api,bridge):
    key = name(descriptor(bridge.seed,False,bridge.state()))
    results = {}
    for panel in TEST:
        tally = Counter()
        history = sha256()
        passed = []
        cases = panel_cases(panel)
        observed = load("online_"+panel)
        check(sha256(body([c.public_key() for c in cases])).hexdigest()==observed["ids"],"paired inputs")
        for c in cases:
            z,actions,_ = play(api,c,bridge.action)
            history.update(body([actions,complete(z)]))
            tally.update(z)
            passed.append(z["success"])
        row = [complete(tally),bits(passed),history.hexdigest()]
        check(row==observed["summary"][key],"held execution")
        results[panel] = row
    return results


def replay(api,folder,book):
    stats = Counter()
    result = {}
    ledger = load("online_sources")
    for seed in SEEDS:
        b = Bridge(folder,book,seed,stats)
        supplied = load("online_sessions_"+str(seed))
        records = train(api,b,supplied,ledger)
        limits = boundary(b,records)
        results = test(api,b)
        result[seed] = dict(boundary=limits,panels=results)
    return dict(models=result,stats=dict(stats),book=sha256(body(book)).hexdigest(),rows=len(book["scores"]))


if __name__=="__main__":
    api = runtime(sys.argv[1])
    if sys.argv[2]=="book":
        print(body(scorebook(api)).decode())
    else:
        book = json.loads(Path(sys.argv[3]).read_bytes())
        t = cpu()
        report = replay(api,Path(sys.argv[2]).resolve(),book)
        print(body(report).decode())
        print(cpu()-t,file=sys.stderr)
