"""Independent check of the recorded public actions, support flags and student updates."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from massive_cached_check import independent, verify_store, withdraw
from massive_data import KEYS, N, ROOT
from massive_live import PANEL,TEXT
from massive_online import fixed, streams
from massive_panel import body,digest,require
from massive_prior import SECOND
from massive_step import records


def check(folder):
    doc = json.loads((folder/"complete.json").read_bytes())
    task,bank,state = fixed(ROOT, True)
    log = records(task,bank)
    batches = streams(task)
    require(len(doc["results"])==3 and doc["schema"]=="public-offline-q4-observation-v1"
            and doc["panel"]==PANEL and doc["prior"]==SECOND and
            doc["rounds"]==len(list(folder.glob("round-*")))==534,"panel or length")
    images = {
        "implementation/engine.so":"81ede3851966429a9c7130b2ecdafd4084a9984b3de432189184b002b2252a84",
        "biased.so":"b1c9fa56bb9768f5893b476eac54d9947359dd2dcf761c07b0052b937232bb0f",
    }
    head = digest([doc["schema"],PANEL,SECOND,TEXT,KEYS,N,images])
    mask = 0
    results = []
    for j,item in enumerate(doc["results"]):
        who = 1<<j
        state.grant(who,learn=True,steps=True)
        totals = np.zeros((4,2),dtype=int)
        counts = Counter()
        tally = np.zeros(3,dtype=int)
        changes = [0,0]
        trace = sha256()
        order = []
        elapsed = 0
        for step, indices in enumerate(batches):
            index = j*len(batches)+step
            raw = (folder/f"round-{index:04}.json").read_bytes()
            row = json.loads(raw)
            require(body(row)+b"\n"==raw and row["parent"]==head and
                    row["position"]==index and row["schema"]==doc["schema"] and
                    row["source"]==KEYS[j] and row["rows"]==list(indices) and
                    sorted(e[0] for e in row["events"])==sorted(indices) and
                    row["peak"]==4 and row["observation_ns"]>0,"round")
            head = sha256(raw[:-1]).hexdigest()
            # Determine both choices independently from a frozen pre-batch readout.
            features = state.x[list(indices)]
            scores = (features@state.leaf.fit.w) - np.arange(60)*1.e-10
            route = (features@state.route.fit.w) - np.arange(18)*1.e-10
            best = scores.argmax(axis=1)
            separate = np.where(task.owner[None,:]==route.argmax(axis=1)[:,None],scores,-np.inf).argmax(axis=1)
            listed = np.column_stack((best,separate)).tolist()
            require(row["predictions"]==listed,"pre-batch actions")
            singles = 0
            for i,s,a in row["events"]:
                require(int(log.proposed[i,j])==a and int(task.owner[a])==s,"public match")
                front = bool(log.prefixes[i]&who)
                ok = bool(log.actions[i]&who)
                expected = "complete" if ok else "prefix" if front else "reject"
                dr = int(front and not state.route.bits[i])
                da = int(ok and not state.leaf.bits[i])
                t = state.begin(who,i)
                answer = state.deliver(t,s,a,route_ok=front,complete=ok)
                require(answer==(expected,dr,da),"step")
                choice = listed[indices.index(i)]
                trace.update(body([i,*choice,s,a,front,ok,expected,dr,da])+b"\n")
                totals[task.peer[i]] += np.array(choice)==task.action[i]
                counts[expected] += 1
                changes[0]+=dr
                changes[1]+=da
                order.append(i)
                singles += int(len(task.groups[s])==1)
            require(row["calls"]==[4,4-singles,singles],"reported call count")
            tally+=row["calls"]
            elapsed+=row["observation_ns"]
        mask |= who
        members = verify_store(state,log,mask)
        expected_weights = independent(task,state.x,state.leaf.fit.base,log,mask)
        delta = max(float(np.max(abs(g.fit.w-h))) for g,h in
                    zip((state.route,state.leaf),expected_weights,strict=True))
        require(delta<1e-10 and item["source"]==who and item["key"]==KEYS[j] and
                item["order"]==order and sorted(order)==list(range(N)) and
                item["status"]==counts and item["edits"]==changes and
                item["events"]==trace.hexdigest() and item["forwards"]==tally.tolist() and
                item["hits"]==totals.tolist() and item["max_error"]<1e-8 and item["peak"]==4 and
                item["observation_ns"]==elapsed,"summary")
        results.append(dict(teacher=KEYS[j],calls=tally.tolist(),edits=changes,dual=delta,
                            events=item["events"],hits=totals.sum(axis=0).tolist(),
                            support=members,status=counts,observation_ns=elapsed))
    require(head==doc["head"],"final evidence")
    return dict(scope="public SDK replay only", round_head=head, sources=results,
                removed=withdraw(state,log,doc),record=digest(doc))


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))
