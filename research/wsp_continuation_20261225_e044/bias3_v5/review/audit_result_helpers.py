"""Read-only checkpoint and exact PMF helpers shared by independent result audits."""
import copy,gzip,hashlib,json,struct
from fractions import Fraction as F
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
def flat(value):
    if isinstance(value,list):
        for x in value:yield from flat(x)
    else:yield float(value)
def words(value):return b''.join(struct.pack('<d',v) for v in flat(value))
def protected(model):
    m=copy.deepcopy(model)
    for i in range(3):m['network']['b2'][i]='editable'
    return json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False)
def scalar(value):return F(value['exact'])
def exact_metrics(rows):
    mixture={};n=len(rows);means=F(0);calls=F(0)
    for row in rows:
        total=sum((F(p) for x,p in row['payoff']),F(0))
        assert total==1 and all(F(p)>=0 for x,p in row['payoff'])
        mean=sum((F(x)*F(p) for x,p in row['payoff']),F(0));assert mean==F(row['mean'])
        assert 1<=F(row['calls'])<=7
        means+=mean/n;calls+=F(row['calls'])/n
        for x,p in row['payoff']:mixture[F(x)]=mixture.get(F(x),F(0))+F(p)/n
    remaining=F(1,20);tail=F(0)
    for payoff,mass in sorted(mixture.items()):
        amount=min(remaining,mass);tail-=amount*payoff;remaining-=amount
        if remaining==0:break
    assert remaining==0
    cvar=20*tail;j=means-cvar/4-calls/100
    support=means-F(1,4)-5*sum((max(-x-1,F(0))*p for x,p in mixture.items()),F(0))-calls/100
    return {'mean':means,'calls':calls,'pooled_CVaR95':cvar,'J':j,'F_eta':support,'eta_gap':j-support}

