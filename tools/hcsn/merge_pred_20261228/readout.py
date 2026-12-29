"""Disjoint-leaf readout experiments. Never alter the physical checkpoint."""
import json
from assets import np,module,require,QR,MERGE,DIRECT,U,digest

qr=module(QR/'mergeable_readout.py',MERGE)
direct=module(QR/'observable_readout.py',DIRECT)
TRAIN=12
BALANCED=(3,3,3,3)
UNEQUAL=(1,2,4,5)
LARGE=.99


def tag(x):
    return digest(json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False).encode())


def peak(x):
    return float(np.abs(x).max())


def center(z):
    return z-z.mean(axis=1,keepdims=True)


def pair(y):
    return np.column_stack((y*.5,-y*.5))


def probability_map(z):
    # A numerical comparison map; native PRED channels are not a categorical distribution.
    a=z-z.max(axis=1,keepdims=True)
    return a-np.log(np.exp(a).sum(axis=1,keepdims=True))


def quantized(h,w):
    qi=np.rint(w.astype(float)*U).astype('<i8')
    a=qi[:,:-1]; b=qi[:,-1]
    bound=max(sum(abs(x) for x in row)*8*U+abs(bias)*U for row,bias in zip(a.tolist(),b.tolist()))
    require(bound<2**63 and peak(h)<=8*U,'Q24 accumulator')
    v=h@a.T+b*U
    return np.sign(v)*(np.abs(v)//U)


def readout(h,w,mode):
    if mode=='q24':
        return quantized(h,w)/U
    dot=(h/U) @ w[:,:-1].astype(float).T
    if mode=='f32':
        return (dot.astype('<f4')+w[:,-1].astype('<f4')).astype(float)
    require(mode=='linear','unknown arithmetic')
    return dot+w[:,-1].astype(float)


def groups(lengths):
    require(all(x>0 for x in lengths) and sum(lengths)==TRAIN,'roster sizes')
    offset=0
    for n in lengths:
        yield tuple(range(offset+1,offset+1+n))
        offset+=n


def leaves(x,d,scope,widths=BALANCED):
    require(len(x)==len(d)==TRAIN,'only the prefix')
    return [qr.leaf(x[np.subtract(ids,1)],d[np.subtract(ids,1)],ids,scope) for ids in groups(widths)]


def assemble(items,scope,widths,balanced):
    # Pinned observation roster. As with the upstream module, this assumes honest leaf computation.
    require(len(items)==len(widths)==4,'incomplete roster')
    for item,ids in zip(items,groups(widths),strict=True):
        require(item.coordinate_id==scope and tuple(item.row_ids)==ids,'invalid leaf assignment')
    a,b,c,d=items
    left=qr.merge(a,b)
    ans=qr.merge(left,qr.merge(c,d)) if balanced else qr.merge(qr.merge(left,c),d)
    require(ans.row_ids==tuple(range(1,TRAIN+1)),'non-exact coverage')
    return ans


def rejected(fn):
    try:
        fn()
    except ValueError:
        return True
    raise ValueError('accepted malformed leaves')


def negatives(x,d,scope,wrong):
    items=leaves(x,d,scope)
    a,b,c,e=items
    clash=qr.leaf(x[3:6],d[3:6],[4,5,6],wrong)
    other=qr.leaf(x[:3],d[:3],[13,14,15],scope)
    fake=qr.leaf(x[:3],d[:3],[4,5,6],scope)
    generic=qr.merge(a,other)
    impersonated=assemble([a,fake,c,e],scope,BALANCED,True)
    require(len(generic.row_ids)==6 and len(impersonated.row_ids)==12,'control not represented')
    return dict(overlap=rejected(lambda:qr.merge(a,a)),
                sibling=rejected(lambda:qr.merge(a,clash)),
                unassigned_block=rejected(lambda:assemble([a,b,c,other],scope,BALANCED,True)),
                incomplete=rejected(lambda:assemble([a,b,c],scope,BALANCED,True)),
                invalid_cutoff=rejected(lambda:qr.recover(a,rcond=1.0)),
                uncentered=rejected(lambda:qr.leaf(x[:3],d[:3]+.125,[1,2,3],scope)),
                relabeled_duplicate_accepted_by_unpinned_merge=True,
                false_contents_accepted_with_valid_roster=True)


def fit(x,score,prior,scope,stress=False):
    # No reference weights enter this routine. Only supplied scores, known features and a fixed parent.
    require(len(x)==len(score)==TRAIN,'prefix length')
    lp=probability_map(score)
    d=center(lp)
    root=assemble(leaves(x,d,scope),scope,BALANCED,True)
    fold=assemble(leaves(x,d,scope,UNEQUAL),scope,UNEQUAL,False)
    w,diag=qr.recover(root,prior)
    w2,info=qr.recover(fold,prior)
    single=direct.solve_observable_readout(x,lp,prior=prior,require_consistent=False)
    require(info['rank']==diag['rank']==single.diagnostics['numerical_rank'],'rank')
    err=peak(w-single.field)
    alt=peak(w-w2)
    require(max(err,alt)<=2e-9,'central agreement')
    def loss(field):
        return float(np.square(x@(field-field.mean(axis=0)).T-d).sum())
    zero=np.zeros_like(prior)
    gap=max(abs(qr.objective(root,a)-loss(a)) for a in (prior,w,zero))
    require(gap<1e-9,'summary objective')
    out=dict(coordinate=scope,rank=diag['rank'],condition=diag['condition_number'],
             observable=diag['observable_dimensions'],unobserved=diag['remaining_dimensions'],
             summary_bytes=diag['summary_numeric_bytes'],root_residual_squared=root.residual_squared,
             squared_objective=diag['squared_objective'],objective_gap=gap,central_max=err,fold_max=alt,
             within_default_consistency=single.diagnostics['consistent_at_tolerance'])
    if stress:
        truncated,high=qr.recover(root,prior,rcond=LARGE)
        out['truncated']=dict(rcond=LARGE,rank=high['rank'],loss=high['squared_objective'],
                              max_error=peak(center(x@truncated.T)-d))
    return w,out


def words(a,b):
    return int(np.count_nonzero(a.astype('<f4').view('<u4')!=b.astype('<f4').view('<u4')))


def assessment(h,w,parent,row):
    require(w.shape==row.shape and w.dtype==np.dtype('<f4'),'F32 candidate row')
    expected=quantized(h,row[None,:])[:,0]
    actual=quantized(h,w[None,:])[:,0]
    de=actual-expected
    return dict(different_words=words(w,row),different_from_parent=words(w,parent[0]),
                row_max_error=peak(w.astype(float)-row),row_digest=digest(w.tobytes()),
                prefix_q24_max=int(peak(de[:TRAIN])),later_q24_max=int(peak(de[TRAIN:])),
                later_q24_mismatch=int(np.count_nonzero(de[TRAIN:])))


def adjacent(row):
    # Two distinct F32 payloads that are the exact same Q24 table, for every possible input.
    adj=np.nextafter(row,np.float32(np.inf))
    a=np.rint(row.astype(float)*U)
    b=np.rint(adj.astype(float)*U)
    j=int(np.flatnonzero((a==b)&(row!=0))[0])
    second=row.copy()
    second[j]=adj[j]
    require(words(row,second)==1 and np.array_equal(a,np.rint(second.astype(float)*U)),'ambiguity')
    return dict(index=j,source_u32=int(row.view('<u4')[j]),other_u32=int(second.view('<u4')[j]),
                integer=int(a[j]),distinct_payload=digest(second.tobytes()))


def scalar_features(x,parent):
    return np.column_stack([x[:,:-1] @ parent[0,:-1].astype(float),np.ones(len(x))])


def audit(h,parent,row,scope,sibling):
    x=np.column_stack([h/U,np.ones(len(h))])
    full=parent.copy()
    full[0]=row
    old=parent.astype(float)
    teacher=full.astype(float)
    scores=readout(h,full,'linear')
    rawscope=tag([scope,'four','linear'])
    unrestricted,open_diag=fit(x[:TRAIN],scores[:TRAIN],old,rawscope,True)
    share=teacher.mean(axis=0)-old.mean(axis=0)
    centered=center(scores)
    offset=(x@share)[:,None]
    gauge=peak(center(scores-offset)-centered)
    require(gauge<1e-12 and peak(unrestricted.mean(axis=0)-old.mean(axis=0))<1e-12,'centering')
    open_diag.update(common_shift_centered_max=gauge,common_shift_raw_max=peak(offset),
                     unavoidable_frobenius=float(2*np.linalg.norm(share)),
                     actual_frobenius=float(np.linalg.norm(unrestricted-teacher)),
                     protected_words_changed=words(unrestricted[1:],parent[1:]),
                     prefix_centered_max=peak(center(x[:TRAIN]@unrestricted.T)-centered[:TRAIN]),
                     later_centered_max=peak(center(x[TRAIN:]@unrestricted.T)-centered[TRAIN:]),
                     later_raw_max=peak((x[TRAIN:]@unrestricted.T)-scores[TRAIN:]))
    # Recover one editable row by subtracting a protected row, then adding its known absolute score.
    ref=readout(h,parent,'linear')[:,1]
    target=centered[:,0]-centered[:,1]+ref
    anchored,closed_diag=fit(x[:TRAIN],pair(target[:TRAIN]),pair(old[0]).T,
                             tag([scope,'protected','linear']),True)
    first=anchored[0]-anchored[1]
    ambiguity=teacher[0]-first
    gap=peak(x[:TRAIN]@ambiguity)
    require(gap<1e-9 and peak(ambiguity)>1e-8,'incomplete observations')
    closed_diag.update(null_vector_norm=float(np.linalg.norm(ambiguity)),
                       prefix_null_max=gap,later_null_max=peak(x[TRAIN:]@ambiguity),
                       row=assessment(h,first.astype('<f4'),parent,row))
    z=scalar_features(x,parent)
    reduced={}
    for mode in ['linear','f32','q24']:
        native=readout(h,full,mode)
        obs=center(native)
        y=obs[:,0]-obs[:,1]+readout(h,parent,mode)[:,1]
        w,info=fit(z[:TRAIN],pair(y[:TRAIN]),pair(np.asarray([1.,old[0,-1]])).T,
                   tag([scope,'two',mode]),True)
        a,b=w[0]-w[1]
        fit_row=np.r_[old[0,:-1]*a,b].astype('<f4')
        info.update(scale=float(a),bias=float(b),prefix_score_max=peak((z@np.array([a,b])-y)[:TRAIN]),
                    later_score_max=peak((z@np.array([a,b])-y)[TRAIN:]),
                    row=assessment(h,fit_row,parent,row))
        reduced[mode]=info
    malformed=negatives(x[:TRAIN],centered[:TRAIN],rawscope,tag([sibling,'four','linear']))
    return dict(open=open_diag,protected=closed_diag,two_coordinates=reduced,
                q24_collision=adjacent(row),leaf_controls=malformed)
