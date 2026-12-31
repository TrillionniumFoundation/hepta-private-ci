"""Check serialized CPU edits independently of the optimizer and its reported status."""
from fractions import Fraction as F
import sys,json,math,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inputs import read,sha,check,np
def q(x):return F.from_float(float(x))
def dot(u,v):
    check(len(u)==len(v))
    return sum(a*b for a,b in zip(u,v))
def away(r,sign):
    t=float(r)
    return math.nextafter(t,math.inf*sign) if sign*(q(t)-r)<0 else t

def verify(rows,name,prior,plan,field,lam):
    old=prior.astype(float)
    previous=[q(v)-q(u) for u,v in zip(*old)]+[F(0)]
    belief=np.array([r['scores']['unknown_bayes'] for r in rows])
    rms=plan['rms']+[float(np.sqrt(max(np.mean(belief*belief),1e-12)))]
    scales=list(map(q,rms))
    M=np.array([r['features'][name]+[r['scores']['unknown_bayes']] for r in rows],'<f8')
    idx=plan['constraint_row_indices']
    mu=list(map(q,plan['required_margins']))
    y=plan['constraint_signs']
    check(len(idx)==len(set(idx))==len(y)==len(mu)==len(lam)==354)
    check(M.shape==(384,25) and field.shape==(2,25) and (field[0]==-field[1]).all())
    check(min(scales)>0 and len(scales)==25 and all(s in (-1,1) for s in y))
    check(np.isfinite(M).all() and np.isfinite(field).all() and np.isfinite(lam).all())
    check(max(abs(M).ravel())<=1.000000000002)
    V=[list(map(q,row)) for row in M]
    signed=[[s*v for v in V[i]] for i,s in zip(idx,y)]
    u=[max(F(0),q(v)) for v in lam]
    c=[dot(column,u) for column in zip(*signed)]
    scale=max([F(1)]+[abs(v)/k for v,k in zip(c,scales)])
    dual=[v/scale for v in u]
    check(min(dual)>=0 and all(abs(dot(col,dual))<=cap for col,cap in zip(zip(*signed),scales)))
    lower=dot(dual,[m-dot(row,previous) for m,row in zip(mu,signed)])
    buffered=lower+dot(dual,mu)*(q(1.1)-1)
    classes=[[q(v) for v in row] for row in field]
    w=[b-a for a,b in zip(*classes)]
    spent=dot(scales,[abs(v-v0) for v,v0 in zip(w,previous)])
    # Dot accumulation for each class, followed by subtraction. Allow gradual underflow.
    unit=F(1,2**53)
    g=53*unit/(1-53*unit)
    tiny=F(104,2**1074)
    actual=M@field.astype(float).T
    actual=actual[:,1]-actual[:,0]
    exact=[dot(row,w) for row in V]
    radius=[g*dot(list(map(abs,row)),[abs(a)+abs(b) for a,b in zip(*classes)])+tiny for row in V]
    check(all(abs(q(t)-v)<=r for t,v,r in zip(actual,exact,radius)))
    gaps=[s*exact[i]-radius[i]-m for s,i,m in zip(y,idx,mu)]
    if min(gaps)>=0:check(spent>=lower)
    decision='impossible' if lower>4 else ('witness' if spent<=4 and min(gaps)>=0 else 'inconclusive')
    def count(values):
        predict=[1 if v>0 else -1 for v in values]
        old=[1 if dot(r,previous)>0 else -1 for r in V]
        return dict(static_correct=sum(int(k==t['label']) for k,t in zip(predict,rows) if t['kind']=='static'),
             changed_dynamic=sum(int(k!=k0) for k,k0,t in zip(predict,old,rows) if t['kind']!='static'),
             selected_errors=sum(int(predict[i]!=rows[i]['label']) for i in plan['selected_target_row_indices']),
             failed_named_margins=sum(int(s*q(values[i])<m)for i,s,m in zip(idx,y,mu)))
    old_scores=M[:,:24]@old.T
    return dict(decision=decision,belief_rms=rms[-1],scale=str(scale),positive_multipliers=sum(v>0 for v in dual),
        exact_lower=str(lower),lower=away(lower,-1),buffered_lower=away(buffered,-1),
        exact_cost=str(spent),cost=away(spent,1),excess_min=away(min(gaps),-1),certified=sum(v>=0 for v in gaps),
        max_error=away(max(radius),1),belief_weight=float(w[-1]),field_sha=sha(field.tobytes()),
        prior=count(old_scores[:,1]-old_scores[:,0]),belief_only=count(belief),candidate=count(actual))

def audit(folder,package):
    rows,priors,plans=read(folder)
    result={}
    solver=json.loads((package/'SOLVER.json').read_bytes())
    for name in ['hcsn','ewma']:
        def opened(key,dt):
            file=package/(name+'.'+key)
            if file.exists():data=file.read_bytes()
            else:data=base64.b64decode(file.with_suffix('.'+key+'.b64').read_text().strip(),validate=True)
            check(sha(data)==solver[name][key])
            return np.frombuffer(data,dt)
        result[name]=verify(rows,name,priors[name],plans[name],opened('field','<f4').reshape(2,25),opened('multipliers','<f8'))
    return result
if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
