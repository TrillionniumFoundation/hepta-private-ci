"""Exhaust the 24 alias permutations and integrate every authorized visible-context prefix."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import bridge as b

t,check=b.t,b.check
FILES=("PLAN.md","__init__.py","lex.py","bridge.py","run.py","test_lex.py",
       "../student_teacher_crosscell/generator.py","../student_teacher_crosscell/judge.py",
       "../student_teacher_crosscell/policy.py","../student_teacher_crosslaw/exact.py",
       "../student_teacher_crosslaw/law.json","../student_teacher_crossguard/guard.py",
       "../student_teacher_crossmix/models.json","../student_teacher_crossfield/bounds.json")


def identity():
    return {k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in FILES}


def known(summaries):
    tests={}
    subset=[tuple(k if bits&(1<<k) else None for k in range(4)) for bits in range(16)]
    for label,vectors in (("partial",subset),("wrong",t.ALL)):
        result=[]
        for row in vectors:
            frame=t.pack(t.KNOWN,row)
            lookup=t.resolve(frame)
            mapping=tuple(t.ROLES[t.VOCAB.index(lookup[word])] if word in lookup else 0 for word in t.KNOWN)
            check(mapping==tuple(t.ROLES[i] if i is not None else 0 for i in row))
            check(t.resolve(t.pack(t.KNOWN,row,True))==lookup)
            rates={name:b.score(samples,mapping) for name,samples in summaries.items()}
            result.append(dict(frame=frame.hex(),bytes=len(frame),mapping=row,hits=rates))
        tests[label]=result
    return tests


def courses(source,target,observed,summary,denom):
    choices,position=t.training(observed)
    curve={}
    count=0
    licenses=[]
    lengths={k:[] for k in t.COUNT}
    for teacher in t.ALL:
        # teacher maps each novel token to one role in the public canonical vocabulary.
        emissions=t.observations(observed,choices,teacher)
        licenses.append(len(emissions))
        records={}
        for n,states in t.stages(emissions):
            hits=Counter()
            prices=Counter()
            total=sum(states.values())
            for possible,volume in states.items():
                inferred=t.infer(possible)
                payload=t.transmitted(inferred)
                check(all(a==0 or a==t.ROLES[r] for a,r in zip(inferred,teacher,strict=True)))
                prices["all_roles"]+=volume*int(all(inferred))
                prices["both_verbs"]+=volume*int(1 in inferred and 2 in inferred)
                prices["expected_bytes"]+=volume*len(payload)
                prices["remaining_maps"]+=volume*possible.bit_count()
                normal=[inferred[teacher.index(role)] for role in range(4)]
                inverted=[normal[1],normal[0],normal[2],normal[3]]
                # The source-only slot rule identifies quantities at token position one.
                # No target case or target feedback is used when this table is registered.
                check(position=={1})
                menus=dict(unseen=(0,0,0,0),quantity=(0,0,4,4),
                           register=normal,shared=(*normal[:2],4,4),inverted=(*inverted[:2],4,4))
                for label,mapping in menus.items():
                    for i,success in enumerate(b.score(summary,mapping)):
                        hits[label,i]+=success*volume
            lengths[n].append(F(prices.pop("expected_bytes"),total))
            records[n]=dict(probabilities={k:str(F(prices[k],total)) for k in sorted(prices)},
                            scores={k:[str(F(hits[k,j],total*denom)) for j in range(4)] for k in menus})
        if count:
            check(curve==records)
        else:
            curve=records
        count+=1
    check(len(set(licenses))==1)
    for n,values in lengths.items():
        curve[n]["bytes"]=[str(min(values)),str(sum(values)/count),str(max(values))]
    return dict(source=source,target=target,permutations=count,visible_events=licenses[0],
                roles=[dict(context=k,licensed=sorted(choices[k])) for k in sorted(choices)],curve=curve)


def interval(start):
    return [process_time_ns()-start[0],perf_counter_ns()-start[1]]


def run():
    now=process_time_ns(),perf_counter_ns()
    locked=identity()
    check(all(b.e.view.r.policy.flags(word)==(0,0,0) for word in t.NEW))
    source=b.staged()
    times=dict(normalization=interval(now))
    summaries=b.summaries(source)
    tests=known(summaries)
    transfer={}
    for left,right in (b.LAYOUT,b.LAYOUT[::-1]):
        phrases=source[left][1]
        target=source[right][1]
        # Public support check for the transfer of the positional assumption.
        check(all(idx[0]==(1 if role>=2 else 0)
              for utterance in target for role,idx in t.slots(utterance,t.VOCAB)))
        transfer[left]=courses(left,right,phrases,summaries[right],sum(target.values()))
    audit={k:dict(mass=sum(p.values()),phrase_types=len(p),groups=len(rows),branches=n,grammar=ceiling)
           for k,(rows,p,n,ceiling) in source.items()}
    check(identity()==locked)
    times["total"]=interval(now)
    return dict(files=locked,services=audit,methods=b.METHODS,registered=tests,transfer=transfer),times


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,indent=2,sort_keys=True),file=f)
    print(json.dumps(result,indent=2,sort_keys=True))
