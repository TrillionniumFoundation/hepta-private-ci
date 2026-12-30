"""Fixed mixture oracle, missing-reward witnesses, and independent event checks."""
from dataclasses import replace
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
from editor import Editor, Receipt, check, decide, digest, votes, loss, ZERO
from replay import HERE, read_panel, unpack, rollout, evaluate


@lru_cache(None)
def policies():
    # Nonnegative weighted majorities in dimension four. See determinant argument.
    signs=[tuple(2*a-1 for a in votes(code)) for code in range(16)]
    rules={}
    for weights in product(range(17), repeat=4):
        if not any(weights):
            continue
        a,b,c,d=weights
        out=tuple(int(a*i+b*j+c*k+d*l>=0) for i,j,k,l in signs)
        rules.setdefault(out,weights)
    return rules


def oracle(code,y):
    costs={}
    for rule,w in policies().items():
        c=sum(loss(rule[z],t) for z,t in zip(code,y,strict=True))
        costs[w]=c
    minimum=min(costs.values())
    return dict(minimum=minimum, maps_at_min=sum(v==minimum for v in costs.values()),
                exhaustive_map_count=len(costs),integer_vectors=17**4-1)


def disagreements(code,y,speaker):
    # No lookup of unrequested labels in this controller.
    expected,log,full=rollout(code,y,speaker,"truth")
    editor=Editor()
    asked=extra=0
    received=[]
    for i in range(27):
        if i>=2:
            ticket=editor.pending[i-2]
            rows=[]
            for j,z in enumerate(ticket.patterns):
                if z not in (0,15):
                    asked+=1
                    extra+=1-ticket.hard[j]
                    rows.append((j,y[10*ticket.step+j],1))
            # Emulate independent worker shards joined in the opposite order.
            rows=rows[1::2]+rows[::2]
            editor.apply(i,Receipt(i-2,ticket.key,i,tuple(rows)))
        if i<25:
            t=editor.issue(i,code[10*i:10*i+10])
            check(t==log[i])
            received.extend(t.hard)
    final=editor.close()
    check(tuple(received)==expected and final["journal_digest"]==full["journal_digest"])
    return dict(queried=asked, skipped=len(y)-asked, queried_while_rejected=extra,
                queried_while_accepted=asked-extra, identical_batches=25,
                same_journal_and_rollback=True,total_loss=evaluate(received,y)["loss"])


def selection_witness(code,y,speaker):
    hard,log,old=rollout(code,y,speaker,"accepted")
    hidden=[i for i,flag in enumerate(hard) if not flag]
    count=sum(y[i] for i in hidden)
    sign=[votes(z)[0]-votes(z)[3] for z in code]
    result={}
    for name,descending in [("low",True),("high",False)]:
        indices=set(sorted(hidden,key=sign.__getitem__,reverse=descending)[:count])
        alt=tuple(v if hard[i] else int(i in indices) for i,v in enumerate(y))
        check(sum(alt)==sum(y) and all(v==alt[i] for i,v in enumerate(y) if hard[i]))
        same,steps,end=rollout(code,alt,speaker,"accepted")
        check(same==hard and steps==log and end==old)
        diff=sum(s*(9-10*r) for s,r in zip(sign,alt))
        result[name]=dict(loss_00_minus_11=diff,hidden_assignment=digest(alt))
    result.update(observed=sum(hard),hidden=len(hidden),preserved_positive_count=sum(y),
                  hidden_positive_count=count,identical_observed_trajectory=True)
    return result


def delay_check(code,y,speaker):
    hard,steps,_=rollout(code,y,speaker,"truth")
    prefixes=changed=0
    for k in range(25):
        alt=tuple((1-y[i]) if i//10==k else y[i] for i in range(250))
        h,s,_=rollout(code,alt,speaker,"truth")
        cutoff=min(25,k+2)
        check(s[:cutoff]==steps[:cutoff] and h[:10*cutoff]==hard[:10*cutoff])
        prefixes+=10*cutoff
        changed+=int(h!=hard)
    # Independent snapshot by summing all eligible old rewards from scratch.
    for t, ticket in enumerate(steps):
        cut=max(0,10*(t-1))
        costs=[sum(loss(votes(code[i])[j],y[i]) for i in range(cut)) for j in range(4)]
        expected=tuple(v-costs[0] for v in costs)
        check(expected==ticket.state)
    return dict(recomputed_weight_states=len(steps),perturbed_batches=25,
                prefix_decisions_checked=prefixes,changed_later_decisions_in_runs=changed)


def rejected():
    e=Editor()
    a=e.issue(0,(1,)*10)
    b=e.issue(1,(15,)*10)
    receipt=Receipt(0,a.key,2,((0,0,1),))
    second=Receipt(1,b.key,3,())
    refused=0
    def expect(fn,*args):
        nonlocal refused
        before=(e.state,e.issued,e.pending.copy(),e.journal.copy())
        try:
            fn(*args)
        except ValueError:
            refused+=1
        else:
            raise AssertionError("malformed event was accepted")
        check(before==(e.state,e.issued,e.pending,e.journal))
    expect(e.apply,1,receipt)
    expect(e.apply,3,second)
    expect(e.issue,2,(1,)*10)
    expect(e.apply,2,replace(receipt,key=b.key))
    expect(e.apply,2,replace(receipt,rows=((0,0,1),(0,1,1))))
    expect(e.apply,2,replace(receipt,rows=((1,1,2),)))
    expect(e.apply,2,replace(receipt,rows=((3,2,1),)))
    expect(e.apply,2,replace(receipt,rows=((10,0,1),)))
    e.apply(2,receipt)
    expect(e.apply,2,receipt)
    expect(e.rollback)
    e.apply(3,second)
    honest=e.state
    e.state=(8,0,0,0)
    expect(e.rollback)
    e.state=honest
    e.close()
    check(e.state==ZERO)
    # Exact ties at 1/2 are accepted, unanimous negatives are not.
    for z in range(16):
        check(decide(ZERO,z)==int(sum(votes(z))>=2))
    return dict(invalid_events_rejected_without_mutation=refused,zero_weight_patterns=16,
                complete_rollback=True)


def main():
    prior=json.loads((HERE/"RESULTS.json").read_bytes())
    for key,h in prior["sources"].items():
        check(sha256((HERE/key).read_bytes()).hexdigest()==h)
    results={}
    for scenario,speakers in read_panel().items():
        rows={}
        allcodes,truth=(),()
        for s,entry in speakers.items():
            code,y=unpack(entry)
            allcodes+=code
            truth+=y
            r=dict(oracle=oracle(code,y),targeted=disagreements(code,y,s),
                   fixed_count_witness=selection_witness(code,y,s),delay=delay_check(code,y,s))
            check(r["targeted"]["total_loss"]==prior["results"][scenario]["speakers"][s]["feedback"]["truth"]["loss"])
            rows[s]=r
        results[scenario]=dict(speakers=rows,pooled_static=oracle(allcodes,truth))
    return dict(scope="additional fixed-policy and observation diagnostics",policies=results,
                validation=rejected(),source={k:sha256((HERE/k).read_bytes()).hexdigest()
                                      for k in ("RESULTS.json","audit.py","AUDIT_PROTOCOL_ZH.md")})


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=1,allow_nan=False))
