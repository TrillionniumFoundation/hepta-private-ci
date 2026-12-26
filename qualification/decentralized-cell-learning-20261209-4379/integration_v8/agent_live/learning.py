"""Local authorization, reversible sufficient statistics and exact independent refit."""
import importlib.util
from hashlib import sha256
from pathlib import Path
import sys,os
D=Path(__file__).resolve().parent
BASE=D.parent/'adapter'
for name,pin in {'local_owner.py':'2841ac272c5cac424e5ed491f7e795a2054ebcd6d4b4f247df987efad15c5c71',
                 'ridge.py':'74ae1bce29f337f4043292d13d928032cff16da067c7696dac7cab6836e24cdf'}.items():
    if sha256((BASE/name).read_bytes()).hexdigest()!=pin:raise ValueError('adapter version')
sys.path.insert(0,str(BASE))
from local_owner import Store,Epoch,Q,Propensity,digest,need,Inadmissible
from ridge import fit,nearest_even,forward
sys.path.pop(0)
TARGET=Path(os.environ['HEPTA_ACTION_IDENTITY']) if 'HEPTA_ACTION_IDENTITY' in os.environ else next(
    (p/'action_edit'/'cell_head_identity.py' for p in D.parents if (p/'action_edit'/'cell_head_identity.py').is_file()),None)
need(TARGET is not None,'point HEPTA_ACTION_IDENTITY to prior qualification/action_edit/cell_head_identity.py')
need(sha256(TARGET.read_bytes()).hexdigest()=='f884d851bb01a467684c9f3661fe15f13fcbf028d29eee9b077a5e5eb564d5d9','identity pin')
spec=importlib.util.spec_from_file_location('cell_identity',TARGET)
identity=importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)

ROSTER=('twice','power')
EPOCH=Epoch('sdk:visible','local-deterministic-v1',digest('bounded-integer-2n-minus-11-over-8'),
            1,1,ROSTER,digest('sdk-demo-v1-scalar-candidate'), 'simulated_teacher')
PROBE=(1,4,7,10)
def feature(n):
    need(type(n)==int and 1<=n<=10,'bounded visible input')
    return ((2*n-11)*(Q//8),)

def exact(action,n):
    return n+n if action=='twice' else sum(n for _ in range(n))

class Edited:
    def __init__(self):
        self.rows={}
        self.n=self.s=self.t=0
        self.counts=[0,0]
        self.sums=[0,0]
        self.head=None
        self.cut=None
        self.checks=0
        self.added=self.removed=0
    def apply(self,sample,direction):
        x,=sample.features
        j=sample.action_index
        self.n+=direction
        self.s+=direction*x
        self.t+=direction*x*x
        self.counts[j]+=direction
        self.sums[j]+=direction*x
        self.added+=int(direction==1)
        self.removed+=int(direction==-1)
    def synchronize(self,store):
        # Observer owns all reads. Each edit and comparison is checked against the same live cut.
        current=store.current()
        return store.apply_current(current,self.edit)
    def edit(self,cut):
        need(all(r.propensity is Propensity.UNKNOWN for r in cut.rows),'behavior probability')
        rows={r.decision:r for r in cut.rows if r.verified}
        for k in self.rows.keys()&rows.keys():need(self.rows[k]==rows[k],'immutable sample')
        for k in sorted(self.rows.keys()-rows.keys()):self.apply(self.rows[k],-1)
        for k in sorted(rows.keys()-self.rows.keys()):self.apply(rows[k],1)
        self.rows=rows
        self.cut=cut
        self.head=None
        need(self.n==len(rows),'active count')
        if not self.n:
            need(self.s==self.t==sum(self.counts)==sum(self.sums)==0,'zero residual')
            return
        # Closed-form one-dimensional primal ridge with unpenalized intercept.
        u=self.t+2*Q*Q
        det=self.n*u-self.s*self.s
        need(det>0,'regularization')
        weights=[nearest_even(Q*Q*(self.n*z-self.s*c),det) for c,z in zip(self.counts,self.sums)]
        bias=[nearest_even(Q*(u*c-self.s*z),det) for c,z in zip(self.counts,self.sums)]
        head=dict(cell_id='cell:local-observation-qualification',input_width=1,action_width=2,
                  weights_q24=weights+[0,0],bias_q24=bias+[0,0],abstain_threshold_q24=0)
        head['expected_head_digest']=identity.canonical_cell_head_digest_v1(head,EPOCH.encoder,EPOCH.generation)
        identity.verify_cell_head_identity(head,EPOCH.encoder,EPOCH.generation)
        cold=fit(cut,EPOCH,identity,verified=True)
        need(cold['head']==head,'dual cold refit difference')
        self.checks+=1
        self.head=head
    def probe(self,store):
        def check(cut):
            hits=abstain=0
            for n in PROBE:
                if self.head is None:abstain+=1;continue
                scores,skip=forward(self.head,feature(n))
                if skip or scores[0]==scores[1]:abstain+=1
                else:hits+=int(scores.index(max(scores))==int(n>=6))
            return dict(trials=len(PROBE),correct=hits,abstain=abstain)
        return store.apply_current(self.cut,check)
    def snapshot(self,store):
        return dict(rows=self.n,head=self.head['expected_head_digest'] if self.head else None,
                    heldout=self.probe(store))
