"""Direct sparse HIA edits with two drawdown accounts. External benchmark fixtures never imported."""
from pathlib import Path
from hashlib import sha256
import sys,json,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
def pin(name,h):
    raw=(HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=h:raise ValueError(name)
    return raw
pin('paid_gate.py','4160db3bd3aa3adb39db6ac589b20e75893f599c996d49b2ce0441fbf4f79810')
import paid_gate as p
from paid_gate import g,need,Q,S
ID=tuple(range(7))
TABLE=None
def install():
    global TABLE
    raw=pin('meter_ranges.json','ada49d8346c892f3c1c628ee7fa5c7b2675ce56a91ee73086e6496f5bda8f27a')
    TABLE=dict(zip(itertools.permutations(ID),json.loads(raw)['bounds'],strict=True))

def floor(d,b,parent,child,y):
    if d=='level':return 14 if not b else 4 if y else 16
    if not b:return TABLE[child][0]
    rev=[0]*7
    for i,j in enumerate(parent):rev[j]=i
    return TABLE[tuple(rev[j] for j in child)][2]

def row(k):
    return (0,0,k*(S//8),0,0)
ENC=tuple(row(k) for k in range(7))
UNIT=(Q,)+(0,)*31
ZERO=(0,)*20
def verify(rows,hia):
    y,r=hia.step(UNIT,tuple(rows),ZERO)
    need(not any(r) and all(y[i]*S==w[2]*Q and w in ENC for i,w in enumerate(rows)),'counter HIA')

class Meter:
    """begin -> chosen binary learner -> finish. No task phase, family, future or unchosen arm charges."""
    def __init__(self,d,parent,method='bank',limit=50_000_000):
        need(method in ('prior','react','learn','bank','clock'),'method')
        need(d in ('icons','level') and limit>0,'domain')
        if d=='icons' and method in ('bank','clock'):need(TABLE is not None,'load structural table')
        self.d=d
        self.parent=g.valid(parent) if d=='icons' else parent
        self.method=method
        self.pending=None
        self.index=0
        self.b=1
        self.r=0
        self.rows=[ENC[0]]*20
        self.balance=48
        self.risk=(27,21) if d=='icons' else (5,11)
        self.bound=max(self.risk)
        self.room=[self.bound]*16
        self.blocked=self.veto=self.writes=0
        self.limit=limit
        self.spend=[0]*16
        self.tail=[0]*16
        self.csum=[0]*4
        self.cnt=[0]*4
        self.last=0

    def begin(self):
        if self.pending is not None:raise ValueError('previous call pending')
        b,r=self.b,self.r
        a=b
        key=(r<<1)+b
        if r>=2 and (self.method=='react' or self.rows[r][2]>=S//4):
            a=1-b
            if self.method in ('bank','clock'):
                if min(self.balance,self.room[key])<self.risk[b]:
                    self.blocked+=1
                    a=b
                elif self.method=='clock':
                    # Estimate using only completed services of the same certified class.
                    j=2*b+a
                    k=2*a+a
                    if self.spend[key]>=self.limit or (min(self.cnt[j],self.cnt[k])>=2
                         and self.csum[j]*self.cnt[k] <= self.csum[k]*self.cnt[j]):
                        self.veto+=1
                        a=b
        self.pending=a
        return a

    def finish(self,child,calls,ns=0):
        """ns is measured aggregate selected service time, never an unselected comparator."""
        b,r,a=self.b,self.r,self.pending
        if a is None or not 0<=ns or not p.MIN[self.d][a]<=calls<=p.MAX[self.d][a]:
            raise ValueError('transaction')
        y=p.local(self.d,self.parent,child)
        if self.method=='clock':
            k=2*a+y
            self.csum[k]+=ns
            self.cnt[k]+=1
        if a!=b and self.method in ('bank','clock'):
            key=2*r+b
            credit=floor(self.d,b,self.parent,child,y)-calls
            self.balance=min(48,self.balance+credit)
            self.room[key]=min(self.bound,self.room[key]+credit)
            if self.balance<0 or self.room[key]<0:raise ValueError('query contract broken')
            if self.method=='clock':
                self.spend[key]+=ns
                self.tail[key]=ns
                if self.spend[key]-ns>=self.limit:raise ValueError('overdraft')
        if self.method!='prior':
            if r>=2 and self.method!='react':
                prev=self.rows[r]
                score=prev[2]>>35
                after=ENC[min(6,score+1) if y!=b else max(0,score-2)]
                if prev!=after:
                    self.rows[r]=after
                    self.writes+=1
            self.r=min(7,r+1) if self.index and b!=y else 0
        self.parent=child
        self.b=y
        self.pending=None
        self.index+=1
        return y

def drive(d,parent,a,reply):
    """Certified service using replies to selected questions only."""
    trial=p.launch(d,parent,a)
    while (q:=trial.next_query()) is not None:
        trial.observe(reply(q))
    result=trial.mapping()
    if d=='icons' and trial.candidate_count()!=1:raise ValueError('certificate')
    return result,trial.calls
