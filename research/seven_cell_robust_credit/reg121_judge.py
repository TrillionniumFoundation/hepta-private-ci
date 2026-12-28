"""A score is sent only after the requested action and the prior commitments are checked."""
from hashlib import sha256
from lineage_source import check,wire,digest
import re

WORDS=("abstain","read")


def demand(q,fixed):
    check(q==fixed)


def adjudicate(slot,items,exchange):
    check(len(items)==9 and 0<=slot<8)
    keys=[x[0] for x in items]
    check(len(set(keys))==9 and all(re.fullmatch("[0-9a-f]{64}",k) for k in keys))
    check(all(len(v)==4 and v[1]!=v[2] and set(v[1:])<={0,1} for v in items))
    tape=sha256()
    events=[]
    takes=[]
    receipts=set()

    def step(reply):
        def validate(line):
            row=reply(line)
            tape.update(wire([line,row]))
            return row
        exchange(validate)

    def initial(line):
        demand(line,f"I {slot}")
        return keys
    step(initial)

    def score(i,role,action):
        def settle(line):
            k,parent,model,truth=items[i]
            demand(line,f"S {slot} {i} {k} {role} {action}")
            decision=WORDS.index(action)
            emitted=(parent,model)[decision]
            ok=int(emitted==truth)
            events.append([i,role,decision,emitted,ok])
            return [line,str(ok)]
        step(settle)
    for i in range(3):
        for action in ("read","abstain"):
            score(i,"train",action)
    for i in range(3,8):
        for side in ("candidate","parent"):
            def notice(line):
                head,action,receipt=line.rsplit(" ",2)
                demand(head,f"O {slot} {i} {keys[i]} {side}")
                check(re.fullmatch("[a-f0-9]{64}",receipt) and receipt!="0"*64 and receipt not in receipts)
                receipts.add(receipt)
                check(action in WORDS)
                if side=="candidate":
                    takes.append(action)
                else:
                    demand(action,"abstain")
                return [line,"observed"]
            step(notice)
    check(len(receipts)==10 and len(set(takes))==1)
    proposal=takes[0]
    for i in range(3,8):
        score(i,"candidate",proposal)
        score(i,"parent","abstain")

    def verified(line):
        demand(line,f"V {slot} {keys[3]} {keys[7]} {proposal} abstain")
        return [line,"verified"]
    step(verified)
    selected=[]

    def use(line):
        prefix,action=line.rsplit(" ",1)
        demand(prefix,f"S {slot} 8 {keys[8]} use")
        check(action in WORDS)
        k,parent,model,truth=items[8]
        decision=WORDS.index(action)
        observed=(parent,model)[decision]
        ok=int(observed==truth)
        selected.append(decision)
        events.append([8,"use",decision,observed,ok])
        return [line,str(ok)]
    step(use)

    def confirm(line):
        _,j,action,total,history,ok=line.split()
        check(total in ("6","7") and j==str(slot) and history=="54")
        demand(line,f"R {slot} {WORDS[selected[0]]} {total} 54 {events[-1][-1]}")
        if total=="7":
            check(action==proposal)
        else:
            check(action=="abstain")
        selected.append(int(total))
        return ["recorded"]
    step(confirm)
    check(len(events)==17 and len(selected)==2)
    return dict(slot=slot,keys=digest(keys),proposal=WORDS.index(proposal),
                action=selected[0],receipts=selected[1],correct=events[-1][-1],
                observed=10,history=54,scored=digest(events),journal=tape.hexdigest())
