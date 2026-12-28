"""Factorial contrasts with shared unknown outcomes, historical simulation only."""
from circuit import study,Path,sys,np,json,law,replay,TREAT,CUBE,Pairs
from itertools import product,combinations
from math import comb
from piecewise import R,FEES,setup,vertices,evaluate,direct

def weights(names,individual=False):
    # Population of interventions, indexed by lexicographic binary digits.
    n=len(names)
    axes=list(product([0,1],repeat=n))
    w={}
    if individual:
        for s in axes:w[''.join(map(str,s))]=[int(t==s) for t in axes]
    w['total']=[int(all(s))-int(not any(s)) for s in axes]
    for i,f in enumerate(names):
        w['sh_'+f]=[R(2*s[i]-1,n*comb(n-1,sum(s)-s[i])) for s in axes]
        w['out_'+f]=[(2*s[i]-1)*int(sum(s)-s[i]==n-1) for s in axes]
    for i,j in combinations(range(n),2):
        w['mixed_'+names[i]+names[j]]=[R((2*s[i]-1)*(2*s[j]-1),2**(n-2)) for s in axes]
    assert all(sum(w['sh_'+f][j] for f in names)==w['total'][j] for j in range(len(axes)))
    return w

def interval(x):
    return dict(lo=float(x[0]),hi=float(x[1]),sign=int(x[0]>0)-int(x[1]<0))

def part(paths,marks,fee,weights):
    A,C,S,V=setup(paths,marks,fee)
    u=set()
    count=checked=0
    for x in vertices(A,C,len(V)):
        y=evaluate(S,x)
        if count<2 or count%50==0:
            assert y==direct(paths,marks,fee,x,V)
            checked+=1
        u.add(tuple(y))
        count+=1
    assert u
    a=np.asarray(sorted(u),dtype=object)
    lo,hi=a.min(0),a.max(0)
    # Each arm separately must reproduce unconditional lower and upper replay.
    for k in [-9,9]:
        x=(k,)*len(V)
        assert evaluate(S,x)==direct(paths,marks,fee,x,V)
        assert np.array_equal(evaluate(S,x),lo if k<0 else hi)
    y=a@weights.T
    bounds=np.stack([y.min(0),y.max(0)],1)
    neg=np.minimum(0,weights)
    pos=np.maximum(0,weights)
    loose=np.stack([neg@hi+pos@lo,neg@lo+pos@hi],1)
    assert np.all(bounds[:,0]>=loose[:,0]) and np.all(bounds[:,1]<=loose[:,1])
    return bounds,loose,(len(V),count,len(u),checked)

def replay_bounds(d,paths):
    w=weights('SKQ',True)
    wt=np.array(list(w.values()),dtype=object)
    states={}
    data=d['Y_pay']
    for lag,fee in product(range(3),FEES):
        sc=str(lag)+'_'+str(fee)
        print('replay',sc,file=sys.stderr,flush=True)
        answers={}
        for n in (4,40):
            rec=[part(paths[:,i:i+n],data[i:i+n,lag],fee,wt) for i in range(120,360,n)]
            days=np.array([r[0] for r in rec]).reshape(6,-1,len(w),2).sum(1)
            sep=np.array([r[1] for r in rec]).reshape(6,-1,len(w),2).sum(1)
            for i,path in enumerate(paths):
                for j in range(6):
                    sl=slice(120+j*40,160+j*40)
                    check=replay.score(path[sl],data[sl],lag,float(fee))
                    if n==40:
                        np.testing.assert_allclose(np.array(days[j,i],float),check[1:3],atol=1e-11,rtol=0)
                    else:assert abs(float(days[j,i,0])-check[3])<1e-11
            ans={}
            for phase,sl in [('C',slice(3)),('F',slice(3,None)),('CF',slice(None))]:
                full=days[sl].sum(0)
                loose=sep[sl].sum(0)
                leave=full-days[sl]
                worst=np.stack([leave[:,:,0].min(0),leave[:,:,1].max(0)],1)
                ans[phase]={name:dict(bound=interval(pair),independent=interval(l),
                           delete_one=interval(h)) for name,pair,l,h in zip(w,full,loose,worst)}
            counts=np.array([x[2] for x in rec])
            ans['proof']=dict(blocks=len(rec),max_dimension=int(counts[:,0].max()),
                              vertices=int(counts[:,1].sum()),distinct_utility_vectors=int(counts[:,2].sum()),
                              exact_direct_checks=int(counts[:,3].sum()))
            answers['hour' if n==4 else 'day']=ans
        states[sc]=answers
    return states

def cash(d,acts):
    out={}
    for case,path in zip(TREAT,acts):
        item={}
        for phase,s in [('C',slice(120,240)),('F',slice(240,None)),('CF',slice(120,None))]:
            x=np.array([[replay.score(acts_i,y,l,f) for l,f in replay.SC]
                 for acts_i,y in zip(path[s].reshape(-1,40),d['Y_pay'][s].reshape(-1,40,3,2))])
            z=replay.aggregate(x)
            v=x.sum(0)
            z['hour_pass']=int(((v[:,4]==0)&(v[:,0]>0)&(v[:,3]>0)).sum())
            z['effective_changes']=int((path[s]!=acts[-1,s]).sum())
            item[''.join(map(str,case))+'_'+phase]=z
        out.update(item)
    return out

def loss(log,y):
    ok=y>=0
    r=log[:,ok,:]
    target=y[ok]
    m=-r[:,np.arange(r.shape[1]),target].sum(1)
    pair=Pairs(np.zeros(len(target)),target)
    margins=pair.margin(r.transpose(1,2,0))
    l=np.logaddexp(0,-margins).mean(0)
    return np.stack([m,l],axis=1)

def prediction(a,pred,names):
    # S, K and respective raw H/R interventions. Q does not enter posterior.
    if len(names)==4:
        arm=[(s,k,h,h,r,r) for s,k,h,r in product([0,1],repeat=4)]
    else:arm=list(product([0,1],repeat=6))
    log=np.log(np.stack([pred[TREAT.index((s,k,0)),CUBE.index((h,g,r,b))]
                          for s,k,h,g,r,b in arm]))
    w=weights(names,len(names)==4)
    if len(names)==4:
        for k in (0,1):
            w['train_'+str(k)]=[(h*r-(1-h)*(1-r))*int(s and t==k) for s,t,h,g,r,b in arm]
    wt=np.array(list(w.values()),float)
    reports={}
    for phase,days in [('C',a.days[3:6]),('F',a.days[6:]),('CF',a.days[3:])]:
        known=[];nd=nn=0;uncertain=[];nways=1
        for day in days:
            it=a.day==day
            y=a.y[it].copy()
            nn+=int(it.sum())
            nd+=int((y>=0).sum())
            known.append(wt@loss(log[:,it],y))
            mask=y<0
            values=[]
            for fill in product(range(7),repeat=int(mask.sum())):
                y[mask]=fill
                values.append(wt@loss(log[:,it],y))
            nways*=len(values)
            uncertain.append(np.stack([np.min(values,axis=0),np.max(values,axis=0)],2))
        means=np.sum(known,axis=0)/np.array([nd,len(days)])
        bounds=np.sum(uncertain,axis=0)/np.array([nn,len(days)])[:,None]
        reports[phase]=dict(labels=nd,inputs=nn,joint_assignments=nways,
            effects={name:dict(known=m.tolist(),complete=b.tolist()) for name,m,b in zip(w,means,bounds)})
    return reports

def export(out,folder):
    folder.mkdir(parents=True,exist_ok=True)
    paths={}
    for lag in range(3):
        filename=f"utility_{lag}.json"
        rows={k:v for k,v in out['utility'].items() if k.startswith(str(lag)+'_')}
        assert len(rows)==4
        (folder/filename).write_text(json.dumps(rows,allow_nan=False,separators=(',',':'))+'\n')
        paths[str(lag)]=filename
    (folder/'effects.json').write_text(json.dumps({**out,'utility':paths},allow_nan=False,indent=1)+'\n')

def main(path):
    _,a,d,t,p=study(path)
    out=dict(scores=prediction(a,p,'SKHR'),split=prediction(a,p,'SKabcd'),cash=cash(d,t),
             utility=replay_bounds(d,t))
    if len(sys.argv)>2: export(out,Path(sys.argv[2]))
    else: print(json.dumps(out,allow_nan=False,indent=1))

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    main(Path(sys.argv[1]))
