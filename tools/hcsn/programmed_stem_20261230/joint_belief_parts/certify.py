"""Check serialized CPU edits independently of the optimizer and its reported status."""
from fractions import Fraction as F
import sys,json,math,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from parts import sha,check,np,training,get,field
def q(x):return F.from_float(float(x))
def dot(u,v):
    check(len(u)==len(v))
    return sum(a*b for a,b in zip(u,v))
def away(r,sign):
    t=float(r)
    return math.nextafter(t,math.inf*sign) if sign*(q(t)-r)<0 else t

def verify(rows,prior,plan,field,lam,M,rms):
    n=field.shape[1]
    old=prior.astype(float)
    previous=[q(v)-q(u) for u,v in zip(*old)]
    scales=list(map(q,rms))
    idx=plan['constraint_row_indices']
    mu=list(map(q,plan['required_margins']))
    y=plan['constraint_signs']
    check(len(idx)==len(set(idx))==len(y)==len(mu)==len(lam)==354)
    check(M.shape==(384,n) and field.shape==(2,n) and (field[0]==-field[1]).all())
    check(min(scales)>0 and len(scales)==n and all(s in (-1,1) for s in y))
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
    g=(2*n+3)*unit/(1-(2*n+3)*unit)
    tiny=F(4*n+4,2**1074)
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
    old_scores=M@old.T
    return dict(decision=decision,width=n,scale=str(scale),positive_multipliers=sum(v>0 for v in dual),
        exact_lower=str(lower),lower=away(lower,-1),buffered_lower=away(buffered,-1),
        exact_cost=str(spent),cost=away(spent,1),excess_min=away(min(gaps),-1),certified=sum(v>=0 for v in gaps),
        max_error=away(max(radius),1),nonzero=sum(v!=0 for v in w),field_sha=sha(field.tobytes()),
        prior=count(old_scores[:,1]-old_scores[:,0]),candidate=count(actual))


def audit(folder,package):
    rows,plans,tasks,err=training(folder)
    raw=package.read_bytes()
    check(sha(raw)=='849b488607c24cde55ea0b90a0deb252a5283b3fcd491e6e743bae831d0df67b')
    results=json.loads(raw)
    check(np.array_equal(get(results['bank'],'<f8').reshape(12,2),field()))
    check(set(tasks)==set(results['cases']))
    out={}
    for k,p in tasks.items():
        rec=results['cases'][k]
        check(sha(p['rms'].tobytes())==rec['scales'] and sha(p['H'].tobytes())==rec['design'])
        v=get(rec['stored'],'<f4').reshape(2,rec['width'])
        lam=get(rec['dual'],'<f8') if rec['dual'] else np.zeros(354)
        out[k]=verify(rows,p['prior'],plans[k.split('_')[0]],v,lam,p['H'],p['rms'])
        out[k]['terms']={j:float((a-b)-(x-y)) for j,(a,b,x,y) in enumerate(zip(v[1].astype(float),v[0],p['prior'][1],p['prior'][0])) if a!=x or b!=y}
    return out
if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
