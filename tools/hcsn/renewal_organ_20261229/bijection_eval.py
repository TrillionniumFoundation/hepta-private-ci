"""Enumerate 7! assignments, every reachable single wrong-feedback location, no services.
The hidden permutation is visible only to the response generator and post-hoc checks.
"""
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import bijection as b

PIN='fd0d6c0e304887513e51b334b53bc2f061c4e6123457d6cd71c0ba665f2fe167'


def need(ok,msg):
    if not ok:raise ArithmeticError(msg)


def cell(oracle,lies):
    model=b.Learner(lies)
    while True:
        q=model.next_query()
        if q is None:break
        model.observe(oracle(*q))
    return model.mapping(),model


def baseline(oracle,mode):
    # Only this procedure chooses questions. The hidden truth is not an argument.
    choices=list(range(7))
    mapping=[]
    clean=False
    for i in range(7):
        answer=choices[-1]
        for j in choices[:-1]:
            first=oracle(i,j)
            if mode=='triple':
                first=(first+oracle(i,j)+oracle(i,j)>=2)
            elif mode=='double' and not clean:
                other=oracle(i,j)
                if other!=first:
                    clean=True
                    first=oracle(i,j)
            if first:
                answer=j
                break
        mapping.append(answer)
        if mode!='independent':choices.remove(answer)
    return tuple(mapping),None


def trial(mode,target,flip):
    log=[]
    def oracle(i,j):
        value=int((target[i]==j)^(len(log)+1==flip))
        log.append((i,j,value))
        return value
    if mode in ('constraint','correcting'):
        answer,s=cell(oracle,int(mode=='correcting'))
    else:
        answer,s=baseline(oracle,mode)
    need(not flip or len(log)>=flip,'unreachable injection')
    if s is not None:
        need(s.history==log and s.calls==len(log) and len(s.edits)==7,'model trace')
        need(s.candidate_count()==1 and s.counts() in ((1,0),(0,1)),'unique final hypothesis')
        if mode=='correcting':
            need(s.counts()==((0,1) if flip else (1,0)),'identified error budget')
            need(bool(s.syndrome)==bool(flip),'all single flips diagnosed')
        if not flip or mode=='correcting':
            need(all(target[i]==j for _,i,j in s.edits),'invalid committed weight')
            need(rows_for(target)==s.hia_rows(),'permutation matrix')
    return answer,log,s


def rows_for(t):
    return tuple((t.index(j),t.index(j),1<<38,0,0) for j in range(7))+((0,0,0,0,0),)*13


class Stats:
    def __init__(self):
        self.costs=Counter()
        self.correct=self.bijections=0
        self.location=Counter()
        self.by_bit=Counter()
        self.syndromes=Counter()
        self.maxlen=0
        self.witness=None

    def add(self,target,answer,trace,flip,model):
        n=len(trace)
        self.costs[n]+=1
        self.correct+=answer==target
        self.bijections+=len(set(answer))==7
        if flip:
            self.location[flip]+=1
            self.by_bit['false_yes' if trace[flip-1][2] else 'false_no']+=1
            if model and model.syndrome:self.syndromes[model.syndrome[0]]+=1
        if n>self.maxlen:
            self.maxlen=n
            self.witness=dict(target=target,flip=flip,queries=trace,answer=answer)

    def dump(self):
        total=sum(self.costs.values())
        calls=sum(k*n for k,n in self.costs.items())
        return dict(trials=total,exact=self.correct,valid_permutations=self.bijections,calls=calls,
            mean_per_trial=calls/total,worst=max(self.costs),minimum=min(self.costs),
            histogram=self.costs,flip_positions=self.location,flip_kind=self.by_bit,
            syndromes=self.syndromes,worst_witness=self.witness)


def evaluate(mode):
    honest,wrong=Stats(),Stats()
    worst_for_target=Counter()
    one_hot=n=0
    robust=mode in ('correcting','triple','double')
    for target in permutations(range(7)):
        answer,clean,s=trial(mode,target,0)
        need(answer==target,'honest failure')
        honest.add(target,answer,clean,0,s)
        if mode=='correcting':
            # Every robust run with the same truth checks the matrix against these rows.
            for i in range(7):
                out=b.replay_integer(s.hia_rows(),i)
                need(out==tuple(b.Q*int(j==target[i]) for j in range(20)),'readout')
                one_hot+=1
        local=0
        # Before the first flip the experiment equals the truthful path. Every possible
        # first flip has a unique position here. There is no second flip after a branch.
        for k in range(1,len(clean)+1):
            result,script,learner=trial(mode,target,k)
            need(clean[:k-1]==script[:k-1] and clean[k-1][:2]==script[k-1][:2]
                 and clean[k-1][2]!=script[k-1][2],'incorrect prefix')
            need((result==target)==robust,'unexpected single-error behavior')
            wrong.add(target,result,script,k,learner)
            local=max(local,len(script))
        worst_for_target[local]+=1
        n+=1
    a=honest.dump()
    z=wrong.dump()
    need(n==5040 and a['calls']==z['trials'],'error location denominator')
    expected={'independent':(27,32),'constraint':(21,21),'triple':(63,63),
              'double':(42,43),'correcting':(27,28)}
    need((a['worst'],z['worst'])==expected[mode],'worst case')
    return dict(honest=a,one_flip=z,worst_one_flip_by_target=worst_for_target,
                distinct_integer_readouts=one_hot)


def main():
    need(sha256((ROOT/'bijection.py').read_bytes()).hexdigest()==PIN,'learner pin')
    result={}
    for mode in ('independent','constraint','triple','double','correcting'):
        result[mode]=evaluate(mode)
    return dict(learner_sha256=PIN,test_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                service_actions=0,methods=result)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
