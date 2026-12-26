"""Compare distributed replies with a fresh fit on exactly the surviving configuration IDs."""
from collections import Counter
from hashlib import sha256
import struct
import json
import sys
from pathlib import Path
import call_worker as w
import call_frames as cf
from calls_fit import train,validate,HERE,require
from calls_score import CUTS,PAY
from bisect import bisect_right


def receipt(folder,step,i,reply,states):
    job = states[step*4+i]
    phase = w.PHASES[step]
    require(job["i"]==i and job["stage"]==phase and job["state"]=="succeeded" and
            job["output_complete"] and job["exit_code"]==0 and not job["cancelled"] and
            not job["timed_out"] and not any(job["log_truncated"].values()),"job state")
    prefix = folder/(phase+str(i))
    script = prefix.with_suffix(".py").read_bytes()
    data = prefix.with_suffix(".json").read_bytes()
    return dict(**job,script_bytes=len(script),output_bytes=len(data),
                script=sha256(script).hexdigest(),output=sha256(data).hexdigest(),cpu_ns=reply["cpu_ns"])


def collect(root,folder,states):
    cf.history(root,folder,4)
    costs,receipts,policies,bills = {},[],{},{}
    for step,phase in enumerate(w.PHASES):
        counts = Counter()
        for i in w.ROLES:
            reply = json.loads((folder/(phase+str(i)+".json")).read_bytes())
            receipts.append(receipt(folder,step,i,reply,states))
            for d,a,src,table,selected in reply["policies"]:
                require(step==2 and src%4==i and (d,a,src) not in policies,"policy origin")
                policies[d,a,src] = table,selected
            for role,encoded in reply["mail"].items():
                frame = w.dec(encoded)
                version,kind,s,t,n,size,epoch = w.HEADER.unpack_from(frame)
                require((version,kind,s,t,size,epoch.hex())==
                        (1,step,i,int(role),len(frame)-40,reply["epoch"]),"frame")
                counts["internal" if s==t else "external"] += len(frame)
                counts["records"] += n
                if step==3:
                    require(size==12*n,"delivery size")
                    for d,a,o,j,k,wins,calls in struct.iter_unpack("<BbBBHHI",frame[40:]):
                        require(j%4==i and o%4==t and (d,a,o,j) not in bills,"duplicate billing")
                        bills[d,a,o,j] = k,wins,calls
        costs[phase] = dict(counts)
    return receipts,costs,policies,bills


def selection(a,table):
    return [-1 if ok else table[bisect_right(CUTS,num)] for ok,num in a]


def score(requests,target):
    win = attempts = charge = 0
    for j,t in enumerate(requests):
        if t!=-1:
            attempts += 1
            solved,calls = target.responses[t][j]
            win += solved
            charge += calls
    return [PAY*win-charge,attempts,win,charge]


def report(root,policies,bills):
    _,panels = validate(root)
    locked = json.loads((HERE/"calls_lock.json").read_bytes())
    prior = json.loads((HERE/"calls_summary.json").read_bytes())
    expected,expected_bills,output = {},{},{}
    for d in (0,1):
        key = "transfer_"+cf.NAMES[1-d]
        target = panels[cf.NAMES[1-d]].subset(w.IDS[1-d])
        base = locked[key]["all"]["table"]["shrink"]
        cases = {}
        for a in range(-1,4):
            keep = [i for i in w.SLOTS if i%4!=a]
            subset = panels[cf.NAMES[d]].subset([w.IDS[d][i] for i in keep])
            candidate = train(subset,tuple(range(w.N[d])))["table"]["shrink"]
            scores,reference,changed = [],[],0
            for r,i in enumerate(keep):
                table = [-1 if j==-1 else keep[j] for j in candidate[r]]
                if a==-1:
                    require(table==base[i],"distributed baseline")
                answers = target.responses[i]
                old = selection(answers,base[i])
                new = selection(answers,table)
                changed += sum(u!=v for u,v in zip(old,new))
                expected[d,a,i] = (table,w.digest(new))
                scores.append(score(new,target))
                reference.append(score(old,target))
                for j in set(new)-{-1}:
                    used = [target.responses[j][t] for t,k in enumerate(new) if k==j]
                    expected_bills[d,a,i,j] = len(used),sum(y for y,_ in used),sum(x for _,x in used)
            s,v = (list(map(sum,zip(*rows))) for rows in (scores,reference))
            if a==-1:
                require(s==prior[key]["scores"]["shrink"],"published totals")
            cases[str(a)] = dict(remaining=len(keep),selected=s,before_same_sources=v,
                                 delta=[i-j for i,j in zip(s,v)],changed=changed,
                                 score_sha256=w.digest(scores))
        output[key] = cases
    require(expected==policies and expected_bills==bills,"survivor mismatch")
    return dict(settings=output,policies=len(expected),deliveries=len(bills),
                decisions=sum(w.N[1-k[0]] for k in expected),
                applications=sum(v[0] for v in bills.values()))


def main(root,source):
    folder = Path(source)
    states = json.loads((folder/"states.json").read_bytes())
    receipts,costs,policies,bills = collect(root,folder,states)
    return dict(receipts=receipts,costs=costs,verified=report(root,policies,bills))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),indent=2,sort_keys=True))
