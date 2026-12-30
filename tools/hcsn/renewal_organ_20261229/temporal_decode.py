"""One-hot TemporalTraceConfigV2 head. The decoder receives only two Q24 reads and timing.
No previous internal Q61 state or true action is available to this module.
"""
import json,sys
from hashlib import sha256
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
if sha256((ROOT/'hia_q38.py').read_bytes()).hexdigest()!='98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268':
    raise ValueError('HIA reference')
import hia_q38 as h

Q=1<<24
T=1500000
C=T+1
P=1<<22
S=1<<38
LIMIT=4*T+2
DEN=6*C**3
ZERO=(0,)*20


def need(ok,msg):
    if not ok:raise ValueError(msg)


def coefficients():
    signed=[[-T*int(k==i)+C*int(k==8+i) for k in range(16)] for i in range(8)]
    native=[[i,i+8,T*(S//P),C*(S//P),0] for i in range(8)]+[[0]*5 for _ in range(12)]
    return dict(tau_us=T,Q=Q,read_shift=37,threshold=LIMIT,signed=signed,positive_q38=native,
                inputs=['Q-x[0:8]','y[0:8]','zero[0:16]'],carry=0)


def emit(path):
    with Path(path).open('x') as f:json.dump(coefficients(),f,sort_keys=True,indent=1);f.write('\n')


def unique(values):
    a=max(values)
    return values.index(a) if values.count(a)==1 else None


def vector(values,eps):
    z=tuple(values)
    need(len(z)==8 and all(type(v) is int and 0<=v<=Q for v in z),'eight Q24 integers')
    need(Q-8-8*eps<=sum(z)<=Q+8*eps,'incompatible state mass')
    return z


def retention_lower(n):
    """Integer numerator of the cubic lower bound for (T/(T+1))**n."""
    return max(0,DEN-6*n*C*C+3*n*(n-1)*C-n*(n-1)*(n-2))


def margins(x,y,dmax,eps):
    """Positive means 'cannot be a non-final coordinate', even with hidden steps."""
    a=retention_lower(dmax)
    return tuple((max(0,v-eps)-Q)*DEN+(Q-min(Q,u+eps+1))*a+Q*(DEN//C)
                 for u,v in zip(x,y))


def guarantee(d,eps):
    """Worst-case unknown-split certificate slack, scaled by DEN*(T+d).
    Valid here for known total d and one actual update.
    """
    need(type(d) is int and d>0 and type(eps) is int and eps>=0,'time or error')
    a=retention_lower(d)
    return Q*(DEN//C)*(T+d)-Q*(T*DEN-a*(T+d))-(1+2*eps)*(a+DEN)*(T+d)


def reliable_step(eps):
    """A sufficient dt lower bound for a time-dependent signed head with complete updates."""
    need(type(eps) is int and eps>=0 and Q-1-2*eps>0,'epsilon')
    num=2*T*(1+2*eps)-1
    den=Q-1-2*eps
    return (num+den-1)//den


class Head:
    def __init__(self,path=ROOT/'temporal_weights.json'):
        spec=json.loads(Path(path).read_bytes())
        need(spec==coefficients(),'direct weight inventory')
        self.rows=tuple(tuple(r) for r in spec['positive_q38'])
        self.signed=tuple(tuple(r) for r in spec['signed'])
        self.limit=spec['threshold']
        self.engine=h.CarryAssembly()

    def decide(self,x,y,dt,eps=0,jitter=0,complete=False,require_raw=False):
        """dt is the positive elapsed microseconds between the supplied observations.
        jitter bounds its absolute error. complete=True asserts one update or one constant
        symbol across every hidden update. The default allows arbitrary missing steps.
        """
        need(type(eps) is int and 0<=eps<=2,'fixed head certified only for eps 0,1,2')
        need(type(dt) is int and dt>=1 and type(jitter) is int and jitter>=0,'timing')
        need(type(complete) is bool and type(require_raw) is bool,'policy flags')
        before,after=vector(x,eps),vector(y,eps)
        inp=tuple(Q-z for z in before)+after+(0,)*16
        out,r=self.engine.step(inp,self.rows,ZERO)
        scores=out[:8]
        # Independent signed reference. The returned decision uses the HIA rows.
        source=before+after
        signed=tuple(sum(a*t for a,t in zip(row,source)) for row in self.signed)
        need(all((T*Q+v)*(S//P)==scores[i]*S+r[i] for i,v in enumerate(signed)),
             'Q38 projection')
        instant=unique(scores)
        if sum(s>=self.limit for s in scores)!=1:instant=None
        raw=unique(after)
        raw_gap=sorted(after)[-1]-sorted(after)[-2]
        evidence=margins(before,after,dt+jitter,eps)
        forced=[i for i,v in enumerate(evidence) if v>0]
        protected=instant if complete or forced==[instant] else None
        permitted=protected
        if require_raw and (raw!=protected or raw_gap<=2*eps):permitted=None
        return dict(instant=instant,certified=protected,decision=permitted,raw=raw,raw_gap=raw_gap,
             hia_scores=scores,raw_agrees=(protected is not None and raw==protected and raw_gap>2*eps),
             split_certificate=forced,complete=complete,error=eps,max_us=dt+jitter,
             signed=signed,service_actions=0)


if __name__=='__main__':
    head=Head()
    print(json.dumps(head.decide([Q]+[0]*7,[Q-12,11]+[0]*6,1),sort_keys=True))
