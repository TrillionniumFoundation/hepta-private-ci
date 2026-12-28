"""Local messages for exact-or-expand gate selection, fixed public simulated split."""
from learn import *
from scipy.linalg import cholesky,solve_triangular

def moments(x,err,bits,l):
    b=csr_matrix(bits,dtype=float)
    r=np.stack([2*(b.T@x.multiply(t[:,None])).toarray() for t in err.T],axis=-1)
    r-=(x.T@err)[None,:,:]
    width=x.shape[1]
    rhs=r.transpose(1,0,2).reshape(width,-1)
    ans=solve_triangular(l,rhs,lower=True,check_finite=False)
    return ans.reshape(width,-1,K).transpose(1,0,2)

def squares(q):
    return (q*q).sum(axis=(1,2))

def select(loc,k):
    n,width,r=loc[0].shape
    upfront=len(loc)*8*(k*r+1)*n
    carry=sum(q[:,:k] for q in loc)
    fixed=squares(carry)
    radius=sum(np.sqrt(squares(q[:,k:])) for q in loc)
    ub=fixed+radius**2
    full=squares(sum(loc)) # independent audit only
    assert np.max(full-ub)<1e-8
    selected=[]
    best=-1.
    who=-1
    for i in np.argsort(-ub,kind='stable'):
        if ub[i]<best-1e-8:break
        actual=fixed[i]+norm(sum(q[i,k:] for q in loc))
        assert abs(actual-full[i])<1e-8
        selected.append(i)
        if actual>best or (actual==best and i<who):who=int(i);best=actual
    assert who==full.argmax()
    sent=upfront+len(selected)*len(loc)*8*((width-k)*r)
    return who,dict(candidates=n,exact=len(selected),initial=upfront,total=sent)

def run_channel(tau):
    pins={p.name:sha(p.read_bytes()) for p in [D/'channel.md',D/'learn.py',D/'channel.py']}
    prior=json.loads((V/'words.json').read_bytes())
    starts=endpoints(tau);corpus=Corpus(tau)
    logs=[]
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        tr,sizes,L=converge(corpus,starts,tr,te)
        assert sizes==prior['sizes'][f]
        x=csr_matrix(np.column_stack((d.X[tr],np.ones(len(tr)),L[tr,:512])))
        y=d.Y[tr]
        bits,ok,sz=feasible(x,d.owner[tr])
        g,c=stats(x,y)
        w=apply(factor(plus(g,2)),c)
        l=cholesky(plus(g,32),lower=True,check_finite=False)
        err=y-x@w
        ref=score(x,err,bits,g)
        loc=[]
        for u in sorted(set(d.source[tr])):
            mask=d.source[tr]==u
            loc.append(moments(x[mask],err[mask],bits[mask],l))
        assert len(loc)==3 and np.max(abs(squares(sum(loc))-ref))<1e-8
        row=dict(fold=f,gain=round(float(ref.max()),6),
                 dense=3*8*len(ok)*P*K,gate=gate_type(ok[ref.argmax()]))
        for k in (0,62):
            winner,summary=select(loc,k)
            assert winner==ref.argmax()
            row['prefix_'+str(k)]=summary
        logs.append(row)
        print(f,len(ok),row['prefix_0']['exact'],row['prefix_62']['exact'],file=sys.stderr,flush=True)
    return dict(pins=pins,folds=logs,
                bytes_per_fold=dict(gram_targets_up=3*8*(P*(P+1)//2+P*K),
                                    global_W_down=3*8*P*K,
                                    additional_triangular_down=3*8*P*(P+1)//2,
                                    chosen_gram_targets_up=3*8*(P*(P+1)//2+P*K)))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run_channel(Path(sys.argv[1])),sort_keys=True,indent=2))
