"""LP with constraint generation. The active set is determined by the chosen training rows only."""
from states import *
from itertools import combinations
import warnings

MARGIN=.05
ROW_CHUNK=384
ALL=list(range(7))

def head(p):
    return np.column_stack([p[HEAD],p[BIAS]]).astype('f8')

def assign(base,w):
    p=dict(base)
    p[HEAD]=np.ascontiguousarray(w[:,:128],dtype='f4')
    p[BIAS]=np.ascontiguousarray(w[:,128],dtype='f4')
    assert np.isfinite(head(p)).all()
    return p

def blocks(H,rows):
    for start in range(0,len(rows),ROW_CHUNK):
        idx=rows[start:start+ROW_CHUNK]
        if idx[-1]-idx[0]+1==len(idx):
            raw=H[idx[0]:idx[-1]+1]
        else:raw=H[idx]
        yield idx,raw.reshape(-1,128)

def score(X,W):
    return X@W[:,:128].T+W[:,128]

def quantify(H,rows,y,W,margin,graph=False):
    assert np.all(y[rows]>=0)
    worst=1e100
    count=0
    violations=[]
    witnesses={}
    slots=mistakes=0
    for idx,X in blocks(H,rows):
        target=y[idx].ravel()
        scores=score(X,W)
        decoded=scores.astype('f4')
        top=decoded.argmax(1)
        wrong=(top!=target)
        slots+=int(wrong.sum())
        mistakes+=int(wrong.reshape(-1,48).any(1).sum())
        base=scores[np.arange(len(X)),target]
        gap=base[:,None]-scores
        gap[np.arange(len(X)),target]=np.inf
        worst=min(worst,float(gap.min()))
        ii,jj=np.nonzero(gap<margin-1.e-7)
        count+=len(ii)
        if graph:
            # Gather all rivals outranking the target under the actual float32 tie order.
            bad=np.flatnonzero(wrong)
            for z in bad:
                t=int(target[z])
                v=decoded[z]
                for j in np.flatnonzero((v>v[t])|((v==v[t])&(np.arange(7)<t))):
                    k=tuple(sorted((int(j),t)))
                    if k not in witnesses:
                        witnesses[k]=dict(row=int(idx[z//48]),position=int(z%48),
                                true=t,higher=int(j),true_score=float(v[t]),higher_score=float(v[j]))
        if len(ii):
            values=gap[ii,jj]
            chosen=np.argsort(values,kind='stable')[:512]
            violations.extend((float(values[j]),int(idx[ii[j]//48]*48+ii[j]%48),int(jj[j])) for j in chosen)
    violations.sort()
    return dict(bad_slots=slots,bad_rows=mistakes,min_margin=worst,violations=count),[(i,j) for _,i,j in violations[:1024]],witnesses

def covers(witness):
    for width in range(8):
        valid=[list(s) for s in combinations(ALL,width) if all(a in s or b in s for a,b in witness)]
        if valid:return dict(n=width,masks=valid,edges=[witness[k] for k in sorted(witness)])
    raise AssertionError()

def solve(H,labels,rows,W,active,margin):
    from scipy.optimize import linprog,OptimizeWarning
    from scipy.sparse import csr_matrix,hstack
    ids=np.array(sorted(active),dtype='i8')
    X=H.reshape(-1,128)[ids[:,0]]
    target=labels.ravel()[ids[:,0]]
    other=ids[:,1]
    assert (target>=0).all() and (other!=target).all()
    coeff=(target[:,None]==rows).astype('f8')-(other[:,None]==rows)
    directions=np.column_stack([X,np.ones(len(X))])
    # Matrix shape [constraints, number of editable rows * 129].
    A=csr_matrix((coeff[:,:,None]*directions[:,None,:]).reshape(len(X),-1))
    logits_=score(X,W)
    b=logits_[np.arange(len(X)),target]-logits_[np.arange(len(X)),other]-margin
    if ((np.abs(coeff).sum(1)==0)&(b<0)).any():return None,'fixed-pair'
    C=hstack([-A,A],format='csr')
    n=A.shape[1]
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='Unrecognized options detected.*',category=OptimizeWarning)
        result=linprog(np.ones(2*n),A_ub=C,b_ub=b,bounds=(0,None),method='highs-ds',
                options=dict(threads=1,dual_feasibility_tolerance=1e-8,
                             primal_feasibility_tolerance=1e-8,presolve=True))
    if not result.success:return None,str(result.status)
    U=W.copy()
    U[rows]+=(result.x[:n]-result.x[n:]).reshape(len(rows),129)
    assert np.all(A@(U-W)[rows].ravel()>=-b-1.e-6)
    return U,'solved'

def optimize(H,Y,indices,W,rows,initial,margin=MARGIN):
    U=W.copy()
    active=set(initial)
    steps=[]
    if not initial:return U,steps,'unchanged'
    if not rows:return None,steps,'no-free-rows'
    for p in range(40):
        U,status=solve(H,Y,rows,W,active,margin)
        if U is None:return None,steps,status
        diag,viol,_=quantify(H,indices,Y,U,margin)
        steps.append(dict(active=len(active),l1=float(np.abs(U-W).sum()),**diag))
        if not viol:return U,steps,'feasible'
        before=len(active)
        active.update(viol)
        if len(active)==before:return None,steps,'unresolved'
    return None,steps,'limit'

def receipt(a,b):
    before=head(a).astype('<f4').view('<u4')
    after=head(b).astype('<f4').view('<u4')
    i,j=np.nonzero(before!=after)
    words=np.column_stack([i,j,before[i,j],after[i,j]]).astype('i8').tolist()
    return dict(parent=canonical(a),model=canonical(b),rows=np.unique(i).tolist(),count=len(i),words=words)

def replay(patch,p,reverse=False):
    expected=patch['model' if reverse else 'parent']
    target=patch['parent' if reverse else 'model']
    assert canonical(p)==expected
    raw=head(p).astype('<f4').view('<u4')
    used=set()
    for i,j,before,after in patch['words']:
        if reverse:before,after=after,before
        assert 0<=i<7 and 0<=j<129 and (i,j) not in used
        assert before!=after and raw[i,j]==before
        used.add((i,j))
        raw[i,j]=after
    assert len(used)==patch['count']
    restored=assign(p,raw.view('<f4'))
    assert canonical(restored)==target
    return restored

def labels(d,mode):
    assert mode in ('free','check','select','protected')
    maximum={'check':2,'select':3,'protected':4,'free':4}[mode]
    allowed=d['split']<=maximum
    Y=np.full((len(allowed),48),-1,dtype='i8')
    Y[allowed]=d['truth' if mode=='free' else 'forced'][allowed]
    return Y,np.flatnonzero(allowed)

def attempt(H,d,teacher,parent,mode):
    t=time.process_time()
    Y,indices=labels(d,mode)
    W=head(teacher)
    initial,pairs,w=quantify(H,indices,Y,W,MARGIN,True)
    graph=covers(w)
    plan=list(graph['masks'])
    if ALL not in plan:plan.append(ALL)
    trials=[]
    models=[]
    for rows in plan:
        U,trace,status=optimize(H,Y,indices,W,rows,pairs)
        record=dict(allowed=rows,status=status,path=trace)
        if U is not None:
            m=assign(teacher,U)
            checked,_,_=quantify(H,indices,Y,head(m),0.)
            assert checked['bad_slots']==0 and checked['min_margin']>0.
            patch=receipt(teacher,m)
            assert set(patch['rows'])<=set(rows)
            restored=replay(patch,teacher)
            assert canonical(replay(patch,restored,True))==canonical(teacher)
            record.update(actual=checked,patch=patch,total_words=support(parent,m))
            models.append(m)
        trials.append(record)
        print(mode,rows,status,len(trace),record.get('patch',{}).get('count'),flush=True,file=sys.stderr)
        if models and rows!=ALL:break
    assert models,mode
    _,_,parent_edges=quantify(H,indices,Y,head(parent),MARGIN,True)
    return dict(mode=mode,n=len(indices),initial=initial,lower=graph,
                original_output_lower=covers(parent_edges),trials=trials,
                cpu_seconds=round(time.process_time()-t,6))

def run(a):
    H,d=cached(a.work)
    parent,teacher,*_=inputs(a.archive,a.index)
    results={}
    for mode in ('check','select','protected','free'):
        results[mode]=attempt(H,d,teacher,parent,mode)
    return results

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    out=run(a)
    if a.verify:
        ref=json.loads((HERE/'separation.json').read_text())
        for pack in [ref,out]:
            for row in pack.values():row.pop('cpu_seconds')
        assert out==ref
        print('verified active-set selections, linear programs and exact edit words')
    else:print(json.dumps(out,sort_keys=True,separators=(',',':')))
