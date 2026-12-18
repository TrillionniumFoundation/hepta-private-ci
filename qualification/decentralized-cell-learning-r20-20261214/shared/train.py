"""Two real-valued linear heads, one transferable low-rank dictionary. Offline only."""
from data import *
import csv,io,base64,zlib
from collections import defaultdict

SEEDS=(13,29,43)
BUDGETS=(1,4,12,'full')
RANKS=(4,8,12)
PRIVATE=(0,2,4,8)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rounded(x):
    return round(float(x),7)


def basis(a):
    u,s,_=np.linalg.svd(a,full_matrices=False)
    ok=s>1e-10
    assert np.all(s[ok]>1e-8) and np.all(s[~ok]<1e-12)
    return u[:,ok],s[ok]


class Local:
    def __init__(self,rows,labels=None):
        x=X[rows]
        e=Y[rows if labels is None else labels]
        self.g=x.T@x+4*np.eye(62)
        self.t=x.T@e
        self.l=np.linalg.cholesky(self.g)
        self.b=np.linalg.solve(self.g,self.t)
        self.m=np.linalg.solve(self.l,self.t)
        self.u,self.sig=basis(self.m)
        assert np.max(abs(self.l.T@self.b-self.m))<1e-10
        self.n=len(rows)

    def local(self,z):
        return np.linalg.solve(z.T@self.g@z,z.T@self.t)

    def restricted(self,z):
        return z@self.local(z)

    def rank(self,k):
        q=self.u[:,:k]
        return np.linalg.solve(self.l.T,q@(q.T@self.m))

    def anchored(self,donor):
        u,_=basis(self.l.T@donor)
        residual=self.m-u@(u.T@self.m)
        q,s=basis(residual)
        assert abs(u.T@q).max(initial=0)<1e-8
        assert np.max(abs(self.l.T@donor-u@(u.T@self.l.T@donor)))<1e-9
        def at(k):
            v=np.column_stack((u,q[:,:k]))
            z=np.linalg.solve(self.l.T,v)
            head=v.T@self.m
            target=z@head
            src=v.T@self.l.T@donor
            assert np.max(abs(z@src-donor))<1e-9
            assert np.max(abs(head-self.local(z)))<1e-8
            gap=((self.l.T@target-self.m)**2).sum()
            assert abs(gap-(s[k:]**2).sum())<1e-6
            return target,z,head,src
        return u.shape[1],at


def joint(a,b):
    # Equal importance of the two full coefficient matrices, not a claim
    # of minimizing the two empirical losses jointly.
    q,_=basis(np.column_stack((a.b,b.b)))
    def at(k):
        z=q[:,:k]
        v,w=a.local(z),b.local(z)
        return z@v,z@w,z,v,w
    return q.shape[1],at


def scores(out,rows):
    act=out.argmax(1)
    hit=act==y[rows]
    pos=y[rows]!=0
    return np.column_stack((hit,hit&pos,(act!=0)&~pos,((out-Y[rows])**2).sum(1)))


def measure(z):
    ht,act,err,loss=z.sum(0)
    return [rounded(v) for v in (ht,act,err,ht-err,loss/len(z))]


def vector(m):
    a=np.ascontiguousarray(m,dtype='<f8')
    return dict(shape=list(a.shape),sha256=sha(a.tobytes()),data=base64.b64encode(
        zlib.compress(a.tobytes(),9)).decode())


def artifact(name,t,z,t_head,s_head,test):
    heads=[t_head,s_head] if t==0 else [s_head,t_head]
    expect=[]
    for rows,h in zip(test,heads):
        ans=(X[rows]@z)@h
        expect.append(dict(count=len(rows),decisions=sha(ans.argmax(1).astype('u1').tobytes()),
                           metrics=measure(scores(ans,rows))))
    return dict(profile=name,target=DOMAIN[t],fold=0,seed=29,budget=4,dimensions=z.shape[1],
                projection=vector(z),heads={k:vector(h) for k,h in zip(DOMAIN,heads)},
                forecast=expect)


def models(t,train,test,budget,seed,f):
    rng=np.random.default_rng(seed+9973*f+53*t)
    ids=np.unique(owner[train[t]])
    rng.shuffle(ids)
    count=len(ids) if budget=='full' else budget
    assert count<=len(ids)
    rows=train[t][np.isin(owner[train[t]],ids[:count])]
    other=train[1-t]
    assert not np.intersect1d(owner[rows],owner[other]).size
    shuffled=rng.permutation(other)
    assert np.array_equal(Y[other].sum(0),Y[shuffled].sum(0))
    a=Local(rows)
    b=Local(other)
    p=Local(other,shuffled)
    pool=Local(np.concatenate((rows,other)))
    # One centralized fit with a supplied domain tag and disjoint blocks.
    diag=np.zeros((124,124))
    diag[:62,:62],diag[62:,62:]=a.g,b.g
    stacked=np.linalg.solve(diag,np.vstack((a.t,b.t)))
    assert np.max(abs(stacked-np.vstack((a.b,b.b))))<1e-10
    out,material={},{}
    def put(name,aa,bb):
        out[name]=(aa,bb) if t==0 else (bb,aa)
    wait=np.zeros((62,27))
    wait[-1,0]=1
    put('zero_wait',wait,wait)
    put('zero_donor',b.b,b.b)
    put('local',a.b,b.b)
    put('block',stacked[:62],stacked[62:])
    put('pool',pool.b,pool.b)
    rank,anchored=a.anchored(b.b)
    rank2,noise=a.anchored(p.b)
    assert rank==rank2
    random=np.linalg.qr(rng.standard_normal((62,rank)),mode='reduced')[0]
    _,randomized=a.anchored(random)
    export=(f,seed,budget)==(0,29,4)
    for k in PRIVATE:
        z,u,w,h=anchored(k)
        put('keep'+str(k),z,b.b)
        put('own'+str(k),a.rank(rank+k),b.rank(rank+k))
        put('perm'+str(k),noise(k)[0],p.b)
        # The random basis has the same rank as the donor. Only the
        # target results enter this sensitivity comparison.
        other_out,random_z,_,_=randomized(k)
        put('noise'+str(k),other_out,b.restricted(random_z))
        if export and k==2:
            material['keep2']=artifact('keep2',t,u,w,h,test)
    dim,shared=joint(a,b)
    _,perm_shared=joint(a,p)
    for r in RANKS:
        wa,wb,u,ha,hb=shared(r)
        put('shared'+str(r),wa,wb)
        put('split'+str(r),a.rank(r),b.rank(r))
        sa,sb,*_=perm_shared(r)
        put('scramble'+str(r),sa,sb)
        if export and r==8:
            material['shared8']=artifact('shared8',t,u,ha,hb,test)
    return out,dict(fold=f,seed=seed,target=DOMAIN[t],budget=budget,accounts=count,
                    rows=len(rows),donor_rows=len(other),donor_rank=rank,target_rank=len(a.sig),
                    both_rank=dim),material


def contrasts(values,t,main,names):
    rows=np.flatnonzero(domain==t)
    group=owner[rows]
    labels=np.unique(group)
    g=np.random.default_rng(12345+t).integers(len(labels),size=(10000,len(labels)))
    den=np.array([(group==x).sum() for x in labels])[g].sum(1)
    def interval(v):
        count=np.array([v[group==x].sum() for x in labels])
        return [rounded(q) for q in np.quantile(100*count[g].sum(1)/den,[.025,.975])]
    comparisons={}
    for name in names:
        z=values[main][:,rows]-values[name][:,rows]
        q=z.mean(0)
        comparisons[name]=dict(
            hit_diff=rounded(q[:,0].sum()),net_diff=rounded((q[:,0]-q[:,2]).sum()),
            hit_pp=interval(q[:,0]),net_pp=interval(q[:,0]-q[:,2]))
    return comparisons


def panel(t,budget,logs,material):
    values=defaultdict(lambda:np.full((len(SEEDS),N,4),np.nan))
    for f,tr,te in folds():
        for i,s in enumerate(SEEDS):
            heads,info,examples=models(t,tr,te,budget,s,f)
            logs.append(info)
            if examples:material[DOMAIN[t]]=examples
            for name,b in heads.items():
                for z,rows in zip(b,te):
                    values[name][i,rows]=scores(X[rows]@z,rows)
    assert all(np.isfinite(u).all() for u in values.values())
    assert np.max(abs(values['block']-values['local']))<1e-10
    other=domain!=t
    for k in PRIVATE:
        assert np.array_equal(values['keep'+str(k)][:,other],values['local'][:,other])
    metrics={}
    for name,u in values.items():
        mean=u.mean(0)
        metrics[name]=dict(target=measure(mean[~other]),donor=measure(mean[other]),
                          seed=[measure(v[~other]) for v in u],
                          source=[measure(mean[(domain==t)&(source==j)]) for j in range(4)])
    ci={
      'keep0':contrasts(values,t,'keep0',['local','own0','perm0','noise0','pool','zero_donor']),
      'shared8':contrasts(values,t,'shared8',['local','split8','scramble8','pool']),
      'keep2':contrasts(values,t,'keep2',['local','own2','perm2','noise2','keep0'])}
    return dict(metrics=metrics,contrasts=ci)


def curve():
    exact=json.loads((HERE/'rank.json').read_bytes())['folds']
    rows=[]
    values=np.zeros((32,N,5))
    for f,tr,te in folds():
        a,b=map(Local,tr)
        rank,shared=joint(a,b)
        assert rank==exact[f]['exact'][-1]
        for j,(z,ids) in enumerate(zip((a,b),te)):
            baseline=X[ids]@z.b
            values[0,ids,:4]=scores(baseline,ids)
            for r in range(1,32):
                out=X[ids]@shared(r)[j]
                values[r,ids,:4]=scores(out,ids)
                values[r,ids,4]=out.argmax(1)!=baseline.argmax(1)
                if r>=rank:
                    assert np.max(abs(out-baseline))<1e-9 and not values[r,ids,4].any()
    for r,v in enumerate(values):
        line=dict(rank=r)
        for j,name in enumerate(DOMAIN):
            selection=v[domain==j]
            a=measure(selection[:,:4])
            for label,u in zip(('hit','active','false','net','loss'),a):line[name+'_'+label]=u
            line[name+'_different']=int(selection[:,4].sum())
        rows.append(line)
    return rows


def dump(rows):
    o=io.StringIO()
    w=csv.DictWriter(o,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return o.getvalue()


def run():
    material={}
    logs=[]
    result={}
    for t,name in enumerate(DOMAIN):
        result[name]={}
        for budget in BUDGETS:
            print(name,budget,flush=True,file=sys.stderr)
            result[name][str(budget)]=panel(t,budget,logs,material)
    result['design_sha256']=sha((HERE/'design.md').read_bytes())
    result['range_sha256']=sha((HERE/'range.md').read_bytes())
    result['seeds']=SEEDS
    for t,name in enumerate(DOMAIN):
        q=result[name]['full']['metrics']
        for k in ['local','pool','shared4','shared8','shared12']:
            assert q[k]['target']==result[DOMAIN[1-t]]['full']['metrics'][k]['donor']
    return {'models.json':json.dumps(material,sort_keys=True,separators=(',',':'))+'\n',
            'scores.json':json.dumps(result,sort_keys=True,separators=(',',':'))+'\n',
            'folds.csv':dump(logs),'curve.csv':dump(curve())}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name,content in run().items():
        if '--write' in sys.argv:(HERE/name).write_text(content)
        else:assert (HERE/name).read_text()==content,name
    print('verified 480 paired fits, exact donor retention and all 31 ranks')
