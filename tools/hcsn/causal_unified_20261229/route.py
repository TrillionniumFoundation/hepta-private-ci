"""Pure-Python or native HIA mode, typed role lookup with per-candidate budgets."""
from pathlib import Path
import sys,struct,json,hashlib
C=Path(__file__).resolve().parent.parent/'causal_control_20261229'
for file,expected in (('run.py','1d518348fdc43a8cc4a725339da8d8fe7881f6de3ab2ef0b6448171a17f52b34'),
    ('generate.py','11964d56039c12d2f277a6869187261aed8af9efeedd51a589516e7f41b0892d'),
    ('control.hepta','30386d91e179140e31c3e67388295b10f8f023d3e833b0fe4214cbae0bd3a048')):
    if hashlib.sha256((C/file).read_bytes()).hexdigest()!=expected:
        raise ValueError('control source')
sys.path.insert(0,str(C))
from run import Control,request,oracle,parse,TAG,NAMES,ROLES
from stem import check
from bridge import BINDINGS


def dispatch(engine,key,q,x):
    tag=hashlib.sha256(json.dumps(key).encode()).digest()
    scope=(1,1,key[1],*struct.unpack('<4Q',tag))
    frame=(*scope,TAG,*q.ravel().tolist())
    # Four independent budgets, compared directly in the original F32 domain.
    # Cost-to-budget eligibility is encoded as a binary cost with a zero shared budget.
    costs=tuple(int(a>b) for a,b in zip(x[12:16],x[28:32],strict=True))
    avail=sum(int(v)<<i for i,v in enumerate(x[16:20]))
    outcome=None
    for name,role in sorted(BINDINGS):
        req=request(scope,NAMES.index(name),ROLES.index(role),available=avail,cost=costs,
                    budget=0,now=key[1],expiry=key[1])
        a=oracle(frame,req) if engine is None else parse(engine.route(frame,req).raw)
        check(a[0]==0 and a[1]==1 and a[3:7]==tuple(q[a[2]]),'control role')
        if role=='ActionProposal':
            outcome=dict(candidate=a[8],eligible=a[7],reason=a[9],authority='DENY_ALL')
            i=a[8]
            check(i==4 or (i<4 and not costs[i] and x[16+i] and q[4,i]>0),'candidate veto')
    check(outcome is not None,'missing role')
    return outcome
