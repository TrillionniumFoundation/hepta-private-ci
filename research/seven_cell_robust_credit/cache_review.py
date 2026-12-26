"""Reconstruct the exchange transcript from the published gate and calendar.
Optionally check exact nextest names in a new run of this Agentd revision.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from cache_actor import GATE,frozen
from cache_tasks import HERE,PRICE,ref,require,sample,target,tasks

CASE = "learning_fit::cache::calendar_refresh_with_external_questions"
TEST = "codex-hepta-agentd::learning_runtime "+CASE
WORDS = ("abstain","read")


def reconstruct(path):
    a,b,c = [tasks(path,k)[0] for k in ("A","B","C")]
    cells = frozen()
    transcript = sha256()
    tally = [[0,0,0,0] for _ in range(3)]
    slots = []

    def note(stage,task,actions):
        transcript.update(ref(task).encode())
        y = target(task)
        row = tally[stage]
        for v in actions:
            row[0] += 1
            row[1] += int(v==y)
            row[2] += v
            row[3] += PRICE if v else abs(task.y-task.x)
        return WORDS[y]

    def record(query,answer):
        transcript.update((query+"\n"+json.dumps(answer,separators=(",",":"))+"\n").encode())

    for i,cell in enumerate(cells):
        train = sample(a[i],3)
        held = sample(b[i],5)
        answers = [note(0,t,[1,0]) for t in train]
        ids = [ref(t) for t in held]
        require([ref(t) for t in train]==cell["a"] and ids==cell["b"],"assignment")
        record(f"A {i}",answers+ids)
        p = int(answers.count("read")>1)
        margin = 0
        for j,t in enumerate(held):
            y = note(1,t,[p,0])
            margin += (WORDS[p]==y)-(WORDS[0]==y)
            record(f"B {i} {j} {WORDS[p]} abstain",[y])
        chosen = int(margin>2)
        require(chosen==cell["selected"] and p==cell["candidate"],"model actions")
        action = WORDS[chosen]
        y = note(2,c[i][0],[chosen])
        record(f"C {i} {action}",[y])
        record(f"R {i} {action} {6+chosen} 34",["recorded"])
        slots.append(dict(group=i,candidate=p,selected=chosen,cold_action=action,
                          use_correct=int(y==action),receipts=6+chosen))
    calls,hits,reads,loss = map(list,zip(*tally,strict=True))
    report = dict(gate=GATE,calls=calls,slot_count=len(cells),ledger_records=2*sum(calls),
                  reads=reads,paid_bytes=sum(reads)*4,correct=hits,loss=loss,
                  restarts=len(slots),transcript=transcript.hexdigest(),slots=slots)
    require(report==json.loads((HERE/"cache_owner.json").read_bytes()),"reconstruction")
    return report


def verify_host(focus,full):
    from host_selection import extract
    log = focus.read_text().splitlines()
    end = [s for s in log if s.strip().startswith("Summary [")]
    require(len(end)==1 and end[0].endswith("1 test run: 1 passed, 21 skipped"),"focus")
    cases = [r.split(") ",1)[-1] for r in log if re.match(r"^\s*PASS\s+\[",r)]
    require(cases==[TEST],"named case")
    normal = extract(full,406,0,13)
    require(TEST not in normal,"external run must be separate")
    names = sha256(("\n".join(sorted(normal))+"\n").encode()).hexdigest()
    before = json.loads((HERE/"panel_host.json").read_bytes())["tests"][-1]
    require(names==before["names"],"missing prior coverage")
    return dict(test=TEST,focused=1,default_passed=len(normal),default_skipped=13,names=names)


if __name__=="__main__":
    args = list(map(Path,sys.argv[1:]))
    require(len(args) in (1,3),"archive [focus full]")
    record = dict(reconstructed=reconstruct(args[0])["transcript"])
    if len(args)==3:
        record.update(verify_host(*args[1:]))
    print(json.dumps(record,sort_keys=True,indent=2))
