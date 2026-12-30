"""Exhaustive deterministic feedback tests. A single flip is indexed along each honest path."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import local_edit as v1
from local_opt import Transfer
b=v1.b
ID=v1.ID
PINS={
    'bijection.py':'fd0d6c0e304887513e51b334b53bc2f061c4e6123457d6cd71c0ba665f2fe167',
    'local_edit.py':'323f4bf9c0692958da17a5ea02a7487ceeeb8105d6c14b7b97129a045e37b48d',
    'local_opt.py':'bca840b483ca3d3634601a1917f0e2bc9809a61b8bcf24f8dece362312e72873'}
PARENT=(5,1,6,0,3,2,4)


def need(ok,msg):
    if not ok:raise ArithmeticError(msg)


def verify():
    for file,digest in PINS.items():
        need(sha256((ROOT/file).read_bytes()).hexdigest()==digest,'source mismatch')


def execute(parent,actual,mode,lies,flip=0):
    if mode=='fresh':
        s=b.Learner(lies)
    elif mode=='previous':
        s=v1.Transfer(parent,lies,True)
    else:
        s=Transfer(parent,lies,mode=='guard')
    old=s.hia_rows()
    while True:
        query=s.next_query()
        if query is None:break
        i,j=query
        if mode!='fresh':need(old==s.hia_rows() and not s.edits,'staged update')
        s.observe(int((actual[i]==j)^(s.calls+1==flip)))
    if mode!='fresh':
        expected=[(s.calls,i,j) for i,j in enumerate(s.mapping()) if parent[i]!=j]
        need(expected==s.edits and len(s.edits)==sum(x!=y for x,y in zip(old,s.hia_rows())),
             'sparse edit count')
        if mode in ('guard','previous'):
            need(s.candidate_count()==1,'global certificate')
    need(s.hia_rows()==v1.rows_for(s.mapping()),'readout matrix')
    need(not flip or s.calls>=flip,'position')
    return s


class Meter:
    def __init__(self):
        self.summary=Counter()
        self.hist=Counter()
        self.flip_count=Counter()
        self.error=None
        self.maxcost=-1
        self.witness=None

    def push(self,s,parent,actual,flip):
        k=s.calls
        pred=s.mapping()
        same=actual==pred
        fixed=sum(a==p for a,p in zip(actual,parent))
        kept=sum(a==p==o for a,p,o in zip(actual,parent,pred))
        repaired=sum(a!=p and o==a for a,p,o in zip(actual,parent,pred))
        self.summary.update(dict(trials=1,exact=int(same),calls=k,fixed=fixed,kept=kept,
                                 changed=7-fixed,repaired=repaired,edits=len(s.edits),
                                 fallbacks=int(getattr(s,'fallback_at',None) is not None),
                                 waived_fallback_questions=getattr(s,'savings_from_implied',0)))
        if flip:
            self.flip_count[flip]+=1
            self.summary['false_yes' if s.history[flip-1][-1] else 'false_no']+=1
        self.hist[k]+=1
        if k>self.maxcost or (not same and self.error is None):
            record=dict(parent=parent,actual=actual,flip=flip,answers=s.history,output=pred,
                 fallback_at=getattr(s,'fallback_at',None),global_candidates=s.candidate_count())
            if k>self.maxcost:
                self.maxcost=k
                self.witness=record
            if not same and self.error is None:self.error=record

    def packed(self):
        if not self.hist:return None
        return dict(self.summary,histogram=self.hist,mean=self.summary['calls']/self.summary['trials'],
            worst=max(self.hist),first_error=self.error,max_case=self.witness,flip_positions=self.flip_count)


def run(mode,lies):
    mm={tag:[Meter(),Meter()] for tag in ['local','other']}
    for p in permutations(ID):
        actual=tuple(PARENT[x] for x in p)
        local=sum(i!=j for i,j in enumerate(p))<=2
        if mode=='previous' and not local:continue
        pair=mm['local' if local else 'other']
        clean=execute(PARENT,actual,mode,lies)
        pair[0].push(clean,PARENT,actual,0)
        if local or mode!='promise':
            need(clean.mapping()==actual,'honest mapping')
        if mode=='guard':
            need((clean.fallback_at is None)==local,'honest prior detection')
        if not lies:continue
        for k in range(1,clean.calls+1):
            r=execute(PARENT,actual,mode,lies,k)
            need(clean.history[:k-1]==r.history[:k-1] and clean.history[k-1][:2]==r.history[k-1][:2]
                 and clean.history[k-1][2]!=r.history[k-1][2],'reachable single flip')
            if local or mode!='promise':need(r.mapping()==actual,'flipped mapping')
            if mode=='guard':need((r.fallback_at is None)==local,'noisy prior detection')
            pair[1].push(r,PARENT,actual,k)
    report={}
    for key,(yes,no) in mm.items():
        if not yes.hist:continue
        if lies:need(yes.summary['calls']==no.summary['trials'],'position denominator')
        report[key]=dict(honest=yes.packed(),one_flip=no.packed())
    if mode=='guard':
        truth=report['local']['honest']
        need((truth['calls'],truth['worst'])==((190,9) if lies else (147,7)),'optimal honest cost')
        if lies:need(report['local']['one_flip']['worst']==13,'minimax cost')
    return report


def main():
    verify()
    report={}
    for mode in ('guard','promise','fresh','previous'):
        for lies in ([1] if mode=='previous' else [0,1]):
            report[mode+str(lies)]=run(mode,lies)
    return dict(pins=PINS,program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        parent=PARENT,service_actions=0,experiments=report)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
