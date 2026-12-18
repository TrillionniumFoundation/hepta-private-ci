"""Calibration from only 64 old inputs. Exhaustive independent grammar evaluation."""
from common import *
from itertools import product

def clauses():
    # pair (token tuple, action tuple)
    roots=[((i,),(i-4,)) for i in range(4,8)]
    for v,d in product(range(4,9),[9,10]):
        turn=(d-5,)
        act=() if v==8 else (v-4,)
        roots += [((v,d),turn+act),((v,11,d),2*turn+act),((v,12,d),4*(turn+act))]
    return [(x+s,n*y) for x,y in roots for s,n in [((),1),((13,),2),((14,),3)]]

def enumerate_all():
    seq=clauses()
    pairs=list(seq)
    alias={}
    for (x,a),(u,b) in product(seq,repeat=2):
        alias[len(pairs)]=len(pairs)+1
        pairs.extend([(x+(15,)+u,a+b),(u+(16,)+x,a+b)])
    x=np.zeros((len(pairs),59),np.int64)
    y=np.full_like(x,-1)
    for j,(c,t) in enumerate(pairs):
        pos=len(c)+2
        x[j,:pos]=(1,)+c+(2,)
        x[j,pos:pos+48]=3
        y[j,pos:pos+48]=t+(6,)*(48-len(t))
    idx=np.arange(len(x))
    for j,k in alias.items():idx[j]=k
    require(len(pairs)==20910 and np.array_equal(y[idx],y),'grammar')
    return x,y,idx

def fit(base,source,ref):
    # No command labels or grammar enumeration, known token -> action-class alignment.
    require(source.shape==(64,59) and (source!=7).all(),'old')
    z=ref.forward(base,source).astype('f8')
    p=z.argmax(-1)
    u=(source==3)&(p<3)
    m=z[u].max(-1)-z[u,:3].mean(-1)
    b=.75*m.min()
    keys=('head.weight','head.bias','tok_emb.weight')
    model=base.copy()
    for k in keys:
        model[k]=base[k].copy()
        j=7 if k==keys[2] else 3
        model[k][j]=base[k][j-3:j].astype('f8').mean(0)+(b if k==keys[1] else 0.)
    return model,{'n':int(u.sum()),'minimum':float(m.min()),'offset':float(b)}

def summarize(y,p,ix):
    m=(y[ix]!=-1)
    err=(p[ix]!=y[ix])&m
    return {'n':len(ix),'correct':int((~err.any(1)).sum()),'wrong_slots':int(err.sum())}

def interval(y,z,idx):
    # For each selected OUT position, compute which bias shifts force the target.
    mask=y[idx]!=-1
    goal=y[idx][mask]
    f=z[idx][mask].astype(float)
    m=f[:,3].copy()
    f[:,3]=-np.inf
    tag=f.argmax(-1)
    gap=f.max(-1)-m
    return {'irreparable_positions':int(((tag!=goal)&(goal!=3)).sum()),
            'add_more_than':float(gap[goal==3].max()),
            'add_less_than':float(gap[goal!=3].min())}

def run():
    ref=reference()
    base=npz(W/'model.npz')
    old=npz(W/'evidence.npz')['x_old']
    start=time.perf_counter()
    cpu=time.process_time()
    m,info=fit(base,old,ref)
    info.update(cpu=time.process_time()-cpu,elapsed=time.perf_counter()-start)
    print(info,flush=True)
    x,y,idx=enumerate_all()
    reverse={v.tobytes():j for j,v in enumerate(x)}
    require(len(reverse)==len(x),'distinct')
    test,_=split()
    checks=npz(E/'checks.npz')
    groups={'all':np.arange(len(x)),'jump':np.flatnonzero((x==7).any(1)),'legacy':np.flatnonzero((x!=7).all(1))}
    for k in PART:
        for name,xx,yy in [('test',test[k]['x'],test[k]['y']),('check',checks[k+'_x'],checks[k+'_y'])]:
            groups[name+'_'+k]=ix=np.array([reverse[v.tobytes()] for v in xx])
            require(np.array_equal(y[ix],yy),'oracle')
    used=set(np.concatenate([ix for k,ix in groups.items() if '_' in k]))
    train={reverse[v.tobytes()] for v in old}
    require(len(used)==7137 and not (train&used),'overlap')
    groups['outside']=np.array(sorted(set(range(len(x)))-used-train))
    start=time.perf_counter()
    cpu=time.process_time()
    z=ref.forward(m,x)
    report={'calibration':info,'evaluation':{'cpu':time.process_time()-cpu,'elapsed':time.perf_counter()-start},
        'changes':sum(int(np.count_nonzero(base[k]!=m[k])) for k in m),'model':canonical(m),'queries':len(x)}
    for tag,j in [('direct',np.arange(len(x))),('rewrite',idx)]:
        p=z[j].argmax(-1)
        failed=np.flatnonzero(~rows_ok(y,p))
        a={k:summarize(y,p,ix) for k,ix in groups.items()}
        a.update(bias_diagnostic=interval(y,z,j),
                 predictions=canonical({'grammar':p}),
                 test_predictions=canonical({k:p[groups['test_'+k]] for k in PART}),
                 error_list_first_20=[x[f][x[f]>3].tolist() for f in failed[:20]],
                 n_distinct_inputs=len(np.unique(j)),
                 n_test_to_calibration=sum(i in train for k in PART for i in j[groups['test_'+k]]))
        report[tag]=a
        print(tag,a['all'],a['test_new'],a['test_old'],a['bias_diagnostic'],flush=True)
    (DIR/'transfer.json').write_text(json.dumps(report,indent=1)+'\n')
if __name__=='__main__':run()
