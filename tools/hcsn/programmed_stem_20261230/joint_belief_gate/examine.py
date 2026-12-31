"""Reload all readouts. Separately bound anchored objectives and certify the actual total budget."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from gate import *
from certify import q,dot,away,F
IDENTITY='b534db4c6e71ead0131c74234d18cd92ecb218c864d72faef06f3cba127a9ef6'

def decode(path):
    raw=path.read_bytes()
    check(sha(raw)==IDENTITY)
    records=json.loads(raw)['cases']
    check(set(records)=={name+'_'+a for name in NAMES for a in ARMS})
    return records,{k:get(r['stored'],'<f4').reshape(2,r['shape']) for k,r in records.items()}

def anchor(p,lam,arm,w):
    I=p['indices']
    y=p['y']
    mu=[q(v) for v in p['mu']]
    H=[[int(s)*q(v) for v in row] for s,row in zip(y,p['H'][I])]
    active=list(range(62) if arm=='near' else range(24,84))
    base=[q(v) for v in to_delta(p['middle'])]
    weight=[q(v) for v in to_delta(w)]
    scales=[q(v) for v in p['rms']]
    check(all(base[j]==weight[j] for j in range(len(base)) if j not in active))
    u=[q(v) for v in lam]
    check(min(u)>=0 and len(u)==354)
    cols=list(zip(*H))
    ratio=max([F(1)]+[abs(dot(cols[j],u))/scales[j] for j in active])
    dual=[v/ratio for v in u]
    check(all(abs(dot(cols[j],dual))<=scales[j] for j in active))
    lower=dot(dual,[m-dot(h,base) for m,h in zip(mu,H)])
    cost=sum(scales[j]*abs(weight[j]-base[j]) for j in active)
    return dict(lower=str(lower),lower_out=away(lower,-1),cost=str(cost),cost_out=away(cost,1))

def check_all(folder):
    records,frozen=decode(D/'FIELDS.json')
    legacy=consume(load())
    result={}
    for name,arm,g,p,rows,plan in make(folder,legacy,load_frozen()):
        k=name+'_'+arm
        r=records[k]
        check(sha(p['H'].tobytes())==r['matrix'] and sha(p['rms'].tobytes())==r['scales'])
        lam=get(r['dual'],'<f8') if r.get('dual') else np.zeros(354)
        a=verify(rows,p['prior'],plan,frozen[k],lam,p['H'],p['rms'])
        if arm in ('local','near'):
            b=anchor(p,lam,arm,frozen[k])
            if a['certified']==354:check(F(b['lower'])<=F(b['cost']))
            a['anchored']=b
        result[k]=a
    return result
if __name__=='__main__':print(json.dumps(check_all(Path(sys.argv[1])),indent=1,sort_keys=True))
