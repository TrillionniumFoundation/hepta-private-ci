"""Historical upper and lower bounds with full future knowledge. No deployable selection."""
from verify import *
from fractions import Fraction as F
from scipy.optimize import linprog,milp,LinearConstraint,Bounds
from scipy.sparse import csr_matrix
from collections import Counter
S=2**80
def unit(f):
    n,d=float(f).as_integer_ratio()
    assert S%d==0
    return n*(S//d)
def gains(y,a):
    # Integer arithmetic on dyadic quoted input words. Fees are fixed at the largest rate.
    out=[]
    for lag in range(3):
        value=0;cash=0
        for t in (3,2,1,0):
            if a[t]:
                g,c=y[t,lag]
                r=unit(g)*a[t]-unit(c)-S//2
            else:r=0
            assert value%16==0
            value=max(-4*S,min(4*S,r+15*(value//16)));cash+=r
        out.extend((cash,value))
    return tuple(out)
def choices(k,form):
    ts,ix,days,_,_=panel(k);idx,days0,feat,b,p,y=inputs(k)
    assert np.array_equal(ix,idx)
    old,_,a=score(ix,feat,b,p,y,V['parent'])
    new,_,c=score(ix,feat,b,p,y,V['candidate'])
    sched={'parent':a,'edited':c}
    ok=np.isfinite(y).all((1,2))
    gate=np.zeros(len(ts),bool);gate[ix]=(p>=.9)
    has=np.zeros(len(ts),bool);has[ix]=True
    if form in sched:mask=abs(sched[form])>0
    else:mask=(has if form=='free' else gate)&ok
    d=ts[::4]//DAY
    base=dict(panel=k,scope=form,hours=len(d),candidate_slots=mask.sum(),dates=np.unique(d[mask.reshape(-1,4).any(1)]).size,
              unavailable=(mask&~ok).sum())
    if (mask&~ok).any():return base,None,None,None
    sign=np.zeros((len(ts),2),int);sign[ix]=np.where(new>=0,1,-1)
    groups=[];total=1
    for h in range(len(ts)//4):
        allow=[]
        for t in range(4):
            j=h*4+t
            allow.append(((-1,1)if form in sched else (0,1,-1)) if mask[j] else (0,))
        pts={}
        for u in itertools.product(*allow):
            if sum(map(abs,u))>2:continue
            if form=='gate_edited_sign':
                r=2
                for t,a in enumerate(u):
                    if a and a!=sign[h*4+t,r-1]:break
                    r-=abs(a)
                else:
                    pts.setdefault(gains(y[h*4:h*4+4],u),u)
                continue
            pts.setdefault(gains(y[h*4:h*4+4],u),u)
        # Componentwise dominated options cannot increase the worst objective.
        nd=[(v,u) for v,u in pts.items()if not any(w!=v and all(i>=j for i,j in zip(w,v))for w in pts)]
        assert nd
        total*=len(nd);groups.append(nd)
    cuts=[tuple(int(i)for i in np.flatnonzero(~np.isin(d,omit)))for omit in itertools.combinations(np.unique(d),2)]
    return base,groups,cuts,total
def solve(group,cuts,total):
    # One option per hour. Time-slot choice and remaining-right logic were already enforced.
    active=[i for i,g in enumerate(group)if len(g)>1];idx={h:i for i,h in enumerate(active)}
    all_scenes=list(itertools.product(cuts,range(6)))
    def exact(sel):
        return min(F(sum(group[h][sel[h]][0][v]for h in keep),S*len(keep))for keep,v in all_scenes)
    if not active:
        selected=[0]*len(group);g=exact(selected)
        return selected,g,g,'dominance',{}
    options=[(h,j)for h in active for j in range(len(group[h]))]
    fixed={i for i in range(len(group))if i not in idx}
    offsets=[]
    mat=[]
    for keep,v in all_scenes:
        offsets.append(sum(group[h][0][0][v]for h in keep if h in fixed)/(S*len(keep)))
        mat.append([group[h][j][0][v]/(S*len(keep)) if h in keep else 0. for h,j in options])
    M=np.asarray(mat);Q=np.array([[int(i==h)for h,j in options] for i in active])
    HH=np.c_[-M,np.ones(len(M))];EQ=np.c_[Q,np.zeros(len(active))]
    c=np.r_[np.zeros(len(options)),-1.]
    lp=linprog(c,A_ub=HH,b_ub=offsets,A_eq=EQ,b_eq=np.ones(len(active)),bounds=[(0,None)]*len(options)+[(None,None)],method='highs-ds')
    assert lp.success
    d=np.maximum(np.rint(-lp.ineqlin.marginals*1e12),0).astype(int)
    support=[(int(j),int(w))for j,w in enumerate(d)if w>0]
    den=sum(w for j,w in support)
    assert den
    # The dual weights are a probability distribution over scenarios. Recompute the upper bound exactly.
    val=F()
    for h,g in enumerate(group):
        costs=[]
        for v,u in g:
            costs.append(sum(F(w*v[all_scenes[j][1]],den*S*len(all_scenes[j][0]))for j,w in support if h in all_scenes[j][0]))
        val+=max(costs)
    if total<=4096:
        best=max((exact(z),z)for z in itertools.product(*(range(len(g))for g in group)))
        assert best[0]<=val
        return list(best[1]),best[0],best[0],'exact_enumeration',{}
    ip=milp(c,integrality=np.r_[np.ones(len(options)),0],bounds=Bounds(np.r_[np.zeros(len(options)),-np.inf],np.r_[np.ones(len(options)),np.inf]),
            constraints=[LinearConstraint(csr_matrix(EQ),1,1),LinearConstraint(csr_matrix(HH),-np.inf,offsets)],
            options={'time_limit':15.,'mip_rel_gap':1e-9})
    assert ip.x is not None
    z=[0]*len(group)
    for (h,j),flag in zip(options,ip.x[:-1]):
        if flag>.5:z[h]=j
    low=exact(z)
    assert low<=val
    return z,low,val,('milp_feasible'if ip.success else 'milp_partial'),dict(support=support,den=den)
def run():
    results=[];evidence={}
    for k in 'NDYWXZ':
        for form in ('parent','edited','gate_edited_sign','gate','free'):
            base,g,cuts,total=choices(k,form)
            if g is None:
                results.append(dict(**base,nontrivial_hours='',method='blocked_missing',trades='',lower='',upper='',positive_witness=0))
                continue
            sel,low,high,kind,dual=solve(g,cuts,total)
            schedule=[g[h][j][1]for h,j in enumerate(sel)]
            results.append(dict(**base,nontrivial_hours=sum(len(h)>1 for h in g),method=kind,
                 trades=sum(sum(map(abs,a))for a in schedule),lower=float(low),upper=float(high),positive_witness=int(low>0)))
            evidence[k+'_'+form]=dict(schedule=schedule,lower=str(low),upper=str(high),method=kind,**dual)
    write('timing_oracle',results)
    (D/'timing_witnesses.json').write_text(json.dumps(evidence,indent=1)+'\n')
if __name__=='__main__':run()
