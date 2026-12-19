"""Characterize what gate was learned, with no token strings or row keys in output."""
from learn import *
from quant import selected_term
from collections import Counter

def run_alias(tau):
    pins={p.name:sha(p.read_bytes()) for p in [D/'alias.md',D/'alias.py',D/'quant.py',D/'report.json']}
    report=json.loads((D/'report.json').read_bytes())
    starts=endpoints(tau);corpus=Corpus(tau)
    token=sorted(set().union(*(b.keys()for b in corpus.now+corpus.past)))
    records=[];counter=Counter()
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        tr,sizes,L=converge(corpus,starts,tr,te)
        ref=report['folds'][f]
        assert len(tr)==ref['train']
        def view(r):return np.column_stack((d.X[r]>0,L[r,:512]>0))
        a=view(tr);b=view(te)
        match=(a.sum(0)==ref['split_train'])&(b.sum(0)==ref['split_test'])
        h=[int(i) for i in np.flatnonzero(match) if gate_type(i)==ref['selector']['learned']]
        assert len(h)==1
        j=h[0]
        term=selected_term(corpus,tr,j)
        counter[term]+=1
        kind=term[0]
        if kind=='unigram':
            word=token[term[1]]
            if word in ('?','!'):kind='punctuation'
            elif word in ('_number_','_email_','_empty_'):kind='placeholder'
            else:kind='regular'
        x=a[:,:61];q=b[:,:61]
        tr_err=(x!=a[:,j,None]).sum(0)
        te_err=(q!=b[:,j,None]).sum(0)
        invert=2*tr_err>len(a)
        tr_err=np.where(invert,len(a)-tr_err,tr_err)
        te_err=np.where(invert,len(b)-te_err,te_err)
        best=tr_err.argmin()
        label=np.unique(q,axis=0,return_inverse=True)[1].ravel()
        pos=np.bincount(label,weights=b[:,j])
        neg=np.bincount(label)-pos
        record=dict(fold=f,kind=kind,compatible=len(h),n=len(te),
            nearest_train_errors=int(tr_err[best]),nearest_test_errors=int(te_err[best]),
            confirm_test_errors=int(te_err[47]),mixed_groups=int(((pos>0)&(neg>0)).sum()),
            all_state_test_floor=int(np.minimum(pos,neg).sum()))
        records.append(record)
        print(f,kind,len(counter),file=sys.stderr,flush=True)
    return dict(pins=pins,folds=records,frequencies=sorted(counter.values(),reverse=True))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run_alias(Path(sys.argv[1])),sort_keys=True,indent=2))
