"""Fixed source and direction sequence. Only release derived directions and digest chains."""
from pathlib import Path
from datetime import datetime,timedelta
from decimal import Decimal
from hashlib import sha1,sha256
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'q'))
from series import canonical,sha,PLAN as QPLAN,SCRIPT
from score import score,Q,encode
PLAN='0ab6a707e93e06efa606efb6a8ae855da1fc28af085dfa9e55a599ba7f450411'
SHA=['f18de3ad269cef59bb07b5438d79bb3042d3be49bdeecf01c1cd6d29695ee066',
     'a3dc2c597b9218c7ce1cd55eb77b283fd459a1d09d753063f944967dd6b9218b']
GIT=['a52c4925778c07c1ef1a2cf6fd01594919717d9e','6e3760778598fdee5208213d3fce122637307eec']
def check():
    if not __debug__:raise ValueError('assertions required')
    assert sha((HERE/'PLAN_ZH.md').read_bytes())==PLAN
    assert sha((HERE.parent/'q/PLAN_ZH.md').read_bytes())==QPLAN
    assert sha((HERE.parent/'q/score.py').read_bytes())==SCRIPT

def features(signs):
    return [encode([signs[j-k] for k in range(16)]) for j in range(63,572,4)]

def counts(signs):
    return [sum(u>0 for u in signs[j+1:j+5]) for j in range(63,572,4)]

def extract(root):
    check()
    outputs=[]
    for i in range(2):
        b=(root/f'ETTh{i+1}.csv').read_bytes()
        assert sha(b)==SHA[i] and sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==GIT[i]
        h,*rows=b.splitlines()
        assert len(rows)==17420 and h.decode('utf-8-sig').split(',')[-1]=='OT'
        x=[]
        for j,r in enumerate(rows[:576]):
            t,*f=r.decode('ascii').split(',')
            try:current=datetime.fromisoformat(t)
            except ValueError:current=datetime.strptime(t,'%Y/%m/%d %H:%M')
            if j:assert current-previous==timedelta(hours=1)
            previous=current
            val=Decimal(f[-1])
            assert len(f)==7 and val.is_finite()
            x.append(val)
        direction=[0]+[int(a>b)-int(a<b) for a,b in zip(x[1:],x)]
        assert len(features(direction))==len(counts(direction))==128
        outputs.append(dict(source=SHA[i],directions=''.join('0+-'[v] for v in direction[48:]),
                     input_hash=sha(canonical(features(direction))),count_hash=sha(canonical(counts(direction)))))
    return dict(plan=PLAN,rows=outputs)

def unpack():
    check()
    packet=json.loads((HERE/'WINDOW.json').read_bytes())
    assert packet['plan']==PLAN and len(packet['rows'])==2
    result=[]
    for i,row in enumerate(packet['rows']):
        v=[0]*48+[{'+':1,'0':0,'-':-1}[c] for c in row['directions']]
        assert len(v)==576 and row['source']==SHA[i]
        assert sha(canonical(features(v)))==row['input_hash'] and sha(canonical(counts(v)))==row['count_hash']
        result.append(v)
    return result

if __name__=='__main__':
    print(json.dumps(extract(Path(sys.argv[1])),sort_keys=True,indent=2))
