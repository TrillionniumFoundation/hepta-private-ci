"""Direct two-task write with bounded lexical address space."""
from core import *
from deploy import build
import base64

UNIT=2**16
LAM=.5

def corpus(tau):
    text,i,j,yy=panel(Suite(tau))
    x=np.stack([encode(s) for s in text])
    _,ids=np.unique(x,axis=0,return_inverse=True)
    train=(i<74)&~np.isin(ids,ids[i>=74])
    test=i>=74
    seq=np.array([' '.join(re.sub('[^ -~]',' ',s).split())[:250] for s in text])
    assert train.sum()==200 and test.sum()==640
    train &= ~np.isin(seq,seq[test])
    assert train.sum()==191
    t=target(yy[train])
    t=(t[:,[1,2,4]]-t[:,[0,0,3]]).astype(int)
    return x[train],t,j[train],x[test],yy[test],i[test]-74

def greedy(g,t):
    # Compute each increment via Schur complement from aggregate integer moments.
    r=g+LAM*np.eye(len(g))
    u=t.astype(float)
    used=[len(g)-1]
    for _ in range(39):
        j=used[-1]
        col=r[:,j]/r[j,j]
        u-=np.outer(col,u[j])
        r-=np.outer(col,r[j])
        d=r.diagonal().copy()
        d[used]=1
        score=(u**2).sum(1)/d
        score[used]=-np.inf
        k=int(score.argmax())
        assert k not in used
        used.append(k)
    return used

def fit(g,t,cols):
    return np.rint(UNIT*np.linalg.solve(g[np.ix_(cols,cols)]+LAM*np.eye(len(cols)),t[cols])).astype(np.int64)

def decide(s):
    return np.column_stack([np.zeros(len(s)),s[:,:2]]).argmax(1)*2+(s[:,2]>0)

def install_both(root,arm,matrix,x,y,ids,projection,emit=False):
    t=Tiny(root,arm)
    assert t.check()==41760
    g,n,truth,base=device_math(t)
    if projection=='random':
        # Equal capacity, no information from pretrained feature directions.
        u=np.linalg.qr(np.random.default_rng(149).normal(size=(32,32)))[0]
        g,n=u[:,:22],u[:,22:]
        base=g@truth
    blocks=matrix.reshape(4,10,3)
    code=np.column_stack([*blocks,np.zeros((10,2))])
    probes=[]
    for factor in [1,2,4,8,16,32]:
        w=base+n@code*(factor/UNIT)
        z,rel,record=floor_readback(root,t,w,g,truth)
        recovered=np.rint(n.T@rel*(UNIT/factor)).astype(np.int64)
        max_steps=float(abs(n.T@rel*(UNIT/factor)-code).max())
        differences=int((recovered!=code).sum())
        probes.append(dict(factor=factor,max_units=max_steps,mismatch=differences,domain_bound=record['domain_bound']))
        if differences==0 and record['domain_bound']<.25:break
    assert record['domain_bound']<.25
    got=np.rint(2*g.T@rel).astype(np.int64)
    assert np.array_equal(got,2*truth)
    profile,source=build(got)
    assert source==(R/'telecom/evidence/merged.hia').read_bytes()
    assert profile==read('telecom/evidence/merged.json')
    record.update(factor=factor,probes=probes)
    assert differences==0
    emitted=np.vstack([recovered[:,3*i:3*i+3] for i in range(4)])
    assert np.array_equal(emitted,matrix)
    # Real four reads in double and single precision. Device is not called here.
    scores=[]
    full=x@matrix
    for dt in [np.float64,np.float32]:
        e=z.embedding[ALL].astype(dt)
        d=(e[:-1]-e[-1]).T
        a=sum(x[:,10*i:10*i+10].astype(dt)@n.T.astype(dt)@d[:,3*i:3*i+3] for i in range(4))
        scores.append(dict(changed=int((decide(a)!=decide(full)).sum()),abs_error=float(abs(a/record['alpha']/factor-full/UNIT).max()),
                           **rate(decide(a),y,ids)))
    record.update(device_program=sha(source),max_units=max_steps,unrecovered=differences,
                  legacy=old_tests(t,z),distribution=distribution(t,z),relative=scores)
    assert record['legacy']['changed']==0
    if emit:
        record['changed_rows']=base64.b64encode(z.embedding[ALL].astype('<f4').tobytes()).decode()
    return record

def trial(root,tau):
    x,y,s,q,t,ids=corpus(tau)
    def stats(x,y):return x.T@x,x.T@y
    g,c=map(sum,zip(*(stats(x[s==j],y[s==j]) for j in range(4))))
    assert all(np.array_equal(a,b) for a,b in zip((g,c),stats(x,y)))
    top=greedy(g,c)
    rng=np.random.default_rng(302)
    random=[512,*rng.permutation(512)[:39]]
    shuffled=rng.permutation(y)
    _,noise=stats(x,shuffled)
    corrupted=greedy(g,noise)
    methods={}
    for name,sel,coef in [('selected',top,c),('random',random,c),('shuffled',corrupted,noise),('all',list(range(513)),c)]:
        for k in ([10,20,30,40] if name!='all' else [513]):
            cols=sel[:k]
            w=fit(g,coef,cols)
            key=name+str(k)
            r=rate(decide(q[:,cols]@w),t,ids)
            r['train']=int(sum(decide(x[:,cols]@w)==decide(y)))
            methods[key]=r
    matrix=fit(g,c,top)
    dx=q[:,top]
    trials={}
    for arm in ('parent','candidate'):
        for proj in ('model','random'):
            k=arm+'_'+proj
            r=install_both(root,arm,matrix,dx,t,ids,proj,emit=(proj=='model'))
            print(k,r['max_units'],r['domain_bound'],r['relative'][1]['changed'],flush=True,file=sys.stderr)
            trials[k]=r
    return dict(controls=methods,trials=trials,columns=top,train=len(x),test=len(q),
                norm=float(np.linalg.norm(matrix/UNIT)),cells=list(map(int,np.bincount(s,minlength=4))))

if __name__=='__main__':
    print(json.dumps(trial(*sys.argv[1:]),indent=2,sort_keys=True))
