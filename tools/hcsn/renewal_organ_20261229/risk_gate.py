"""Opt-in simulation gate. No external IO, no target labels and no partial edits."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from risk_reserve import Reserved,reserve
import track as t
import risk_model as r


class Chain:
    def __init__(self,parent,*,cap=256,full=False,static_bijections=False,
                 local=False,conditional_upper=None):
        a,b=parent
        self._rows=(t.rows_for(a),t.rows_for(b))
        self.cap=cap
        self.count=0
        self.calls=0
        self._pending=None
        self.status='ready'
        self.last=None
        if not (full is True and static_bijections is True and local is True):
            self.status='refuse_contract'
        elif not isinstance(conditional_upper,F) or not (0<=conditional_upper<=F(3,100)):
            self.status='refuse_noise'
        elif type(cap)!=int or cap<reserve(40,40) or cap>r.BUDGET:
            self.status='refuse_budget'

    @property
    def weights(self):return self._rows

    def begin(self):
        if self.status!='ready':return False
        arm='adaptive' if self.cap>=reserve(40,66)+32 else 'wald'
        self._pending=Reserved(tuple(map(t.from_rows,self._rows)),arm,self.cap)
        self.status='poll'
        return True

    def next_query(self):return self._pending.next_query() if self.status=='poll' else None

    def observe(self,bit):
        if self.status!='poll':raise RuntimeError('inactive')
        s=self._pending
        s.observe(bit)
        self.calls+=1
        if s.next_query() is not None:return
        self._pending=None
        self.count+=1
        self.last=dict(status=s.status,calls=s.calls,patches=s.patches)
        if s.mapping() is None:
            self.status='refuse_reanchor'
            return
        self._rows=s.memory
        self.status='ready' if self.count<r.STEPS else 'complete'


def main():
    from risk_cases import stream
    old=t.ID,t.ID
    contract=dict(full=True,static_bijections=True,local=True,conditional_upper=F(3,100))
    denied=[]
    for diff in [dict(full=False),dict(local=False),dict(static_bijections=False),
                 dict(conditional_upper=F(4,100)),dict(conditional_upper=None),
                 dict(cap=193),dict(cap=441)]:
        s=Chain(old,**{**contract,**diff})
        t.need(not s.begin() and s.calls==0,'unsafe admission')
        denied.append(s.status)
    s=Chain(old,**contract)
    before=s.weights
    t.need(s.begin() and not s.begin(),'exclusive')
    while s.next_query() is not None:s.observe(s.calls%2)
    t.need(s.weights==before and not s.begin() and s.status=='refuse_reanchor','rollback')
    reject=dict(calls=s.calls,status=s.status)
    run=[]
    for step,prev,child,noise in stream('blocks',500,3):
        if not step:s=Chain(prev,**contract)
        t.need(s.begin(),'horizon')
        check=s.weights
        start=s.calls
        while s.next_query() is not None:
            t.need(s.weights==check,'premature commit')
            e,i,j=s.next_query()
            s.observe((child[e][i]==j)^noise[s.calls-start])
        run.append((s.last['status'],s.last['calls'],tuple(map(t.from_rows,s.weights))==child))
        if s.status=='refuse_reanchor':break
    t.need(not s.begin(),'after halt')
    return dict(denied=denied,forced_rejection=reject,steps=len(run),end=s.status,
                correct=sum(x[-1] for x in run),calls=s.calls,steps_receipt=run,
                code=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
