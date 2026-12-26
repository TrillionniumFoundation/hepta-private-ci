"""Reconstruct the score-only protocol independently of the peer and the HIA router."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from cache_review import HERE,TEST
from scale_audit import ARCHIVES,check,choose,source

NEW = ("codex-hepta-agentd::learning_runtime learning_fit::cache::deferred::"
       "deferred_task_and_score_identity")


def wire(item):
    return (json.dumps(item,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")


def tag(t):
    stamp,x,y = t
    return sha256(wire(["hepta-cache-uci275-v1",ARCHIVES["washington"],stamp,x,20])).hexdigest()


def replay(path,mode):
    (a,b,c),_ = source(path,"washington")
    if mode=="value":
        observed = sorted(x for row in a for _,x,y in row)
        cuts = [observed[j*len(observed)//8-1] for j in range(1,8)]
        def route(groups):
            result = [[] for j in range(8)]
            for stamp,x,y in sorted(t for row in groups for t in row):
                result[sum(k<x for k in cuts)].append((stamp,x,y))
            return result
        a,b,c = map(route,(a,b,c))
    else:
        check(mode=="clock")
    transcript = sha256()
    assignments = []
    words = ("abstain","read")
    calls,hits,loss,reads = [[0]*3 for _ in range(4)]
    slots = []
    def write(message,payload):
        transcript.update((message+"\n").encode("ascii"))
        transcript.update(wire(payload))
    def label(t):
        return int(abs(t[2]-t[1])>20)
    for slot in range(8):
        train,held = choose(a[slot],3),choose(b[slot],5)
        rows = train+held+[c[slot][0]]
        ids = list(map(tag,rows))
        assignments.append(ids)
        write(f"I {slot}",ids)
        events = []
        def score(phase,i,role,action):
            t = rows[i]
            hit = int(label(t)==action)
            message = f"S {slot} {i} {ids[i]} {role} {words[action]}"
            write(message,[message,str(hit)])
            calls[phase] += 1
            reads[phase] += action
            loss[phase] += 20 if action else abs(t[2]-t[1])
            hits[phase] += hit
            events.append([action,hit])
            return hit
        for j in range(3):
            score(0,j,"train",1)
            score(0,j,"train",0)
        candidate = int(sum(map(label,train))>1)
        margin = 0
        for j in range(3,8):
            margin += score(1,j,"candidate",candidate)-score(1,j,"parent",0)
        chosen = int(margin>2)
        hit = score(2,8,"use",chosen)
        write(f"R {slot} {words[chosen]} {6+chosen} 34 {hit}",["recorded"])
        slots.append(dict(slot=slot,events=events,receipts=6+chosen))
    previous = "sensor_owner.json" if mode=="value" else "cache_owner.json"
    old = json.loads((HERE/previous).read_bytes())
    check((calls,hits,loss,reads)==tuple(old[k] for k in ("calls","correct","loss","reads")))
    for item,prior in zip(slots,old["slots"],strict=True):
        check(item["events"][6][0]==prior["candidate"] and item["receipts"]==prior["receipts"])
        check(item["events"][-1]==[prior["selected"],prior["use_correct"]])
    return dict(assignment=sha256(wire(assignments)).hexdigest(),archive=ARCHIVES["washington"],
                calls=calls,hits=hits,loss=loss,reads=reads,bytes=4*sum(reads),mode=mode,
                slots=slots,transcript=transcript.hexdigest())


def verify(path,clock,value,legacy,clock_log,value_log,legacy_log,full):
    from host_selection import extract
    from panel_use_check import names
    reports = {}
    for m,f in (("value",value),("clock",clock)):
        calc = replay(path,m)
        check(f.read_bytes()==(HERE/f"deferred_{m}.json").read_bytes()==wire(calc))
        reports[m] = calc["transcript"]
    check(legacy.read_bytes()==(HERE/"cache_owner.json").read_bytes())
    for f in (clock_log,value_log,legacy_log):
        logs = f.read_text().splitlines()
        tests = [s.split(") ",1)[-1] for s in logs if re.match(r"^\s*PASS\s+\[",s)]
        summary = [s for s in logs if s.strip().startswith("Summary [")]
        check(tests==[TEST] and len(summary)==1 and summary[0].endswith("1 test run: 1 passed, 23 skipped"))
    cases = set(extract(full,408,0,13))
    prior = json.loads((HERE/"panel_use_check.json").read_bytes())["names"]
    check(NEW in cases and TEST not in cases and names(cases-{NEW})==prior)
    return dict(added=NEW,prior=prior,names=names(cases),passed=len(cases),skipped=13,
                legacy=sha256(legacy.read_bytes()).hexdigest(),external=TEST,transcripts=reports)


if __name__=="__main__":
    if len(sys.argv)==3:
        sys.stdout.buffer.write(wire(replay(Path(sys.argv[1]),sys.argv[2])))
    else:
        print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
