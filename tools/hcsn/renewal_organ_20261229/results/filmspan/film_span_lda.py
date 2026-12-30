"""Cross-entity stress test of a one-step linear correction.
Only the calibration side supplies a subject label. No test or position labels."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_span_rank import *

def attributes(data,width):
    f=lambda k:data[k][:,:width].astype('f8')
    n=f('lengths');a=f('rawa');b=f('rawb')
    z=[f('raw'),f('coarse'),f('renew'),f('delta'),f('wide'),f('flex'),
       1/np.sqrt(n),variable_span(a,b,n),
       np.minimum(np.minimum(a,data['question_length'][:,None]-b)/12.,1)]
    for k in ('renew','delta','wide','flex'):
        u,v=f(k+'a'),f(k+'b')
        z.extend((iou_defect(a,b,u,v),variable_span(u,v,n)))
    return np.stack(z,axis=-1)


def estimate(x,ids,labels):
    match=ids==labels[:,None]
    pos=x[match]
    neg=x[~match]
    require(len(pos)>16,'insufficient known matches')
    within=(np.cov(neg.T)+np.cov(pos.T))/2
    # Half diagonal shrinkage, symmetric positive definite under positive ridge.
    S=(within+np.diag(np.diag(within)))/2+1e-8*np.eye(x.shape[-1])
    d=neg.mean(axis=0)-pos.mean(axis=0)
    w=np.linalg.solve(S,d)
    require(np.linalg.norm(S@w-d)<1e-7,'linear solve')
    return w


def evaluate(training,voice,cache):
    truth,_=topics(training,voice)
    with np.load(cache,allow_pickle=False) as z:data={k:z[k] for k in z.files}
    groups=segments(truth,data['gallery_lengths'])
    old=order(measure(data,160,False)['original'])
    before=flags(data,old,truth)
    seen=np.flatnonzero(groups['prior']);novel=np.flatnonzero(groups['novel'])
    index={q:j%5 for j,q in enumerate(sorted(set(truth)))}
    fold=np.asarray([index[q] for q in truth])
    results={}
    for width in (160,640):
        x=attributes(data,width)
        ids=data['ids'][:,:width]
        cap=(ids==truth[:,None]).any(axis=1)
        pred=np.zeros(ids.shape,dtype='f8')
        for j in range(5):
            fitting=fold!=j;excluded=~fitting
            require(set(truth[fitting]).isdisjoint(set(truth[excluded])),'speaker overlap')
            w=estimate(x[fitting],ids[fitting],truth[fitting])
            pred[excluded]=x[excluded]@w
        w=estimate(x[seen],ids[seen],truth[seen])
        transfer=x@w
        model={}
        for label,values in [('grouped5',pred),('prior_only',transfer)]:
            valid=(np.ones(len(ids),bool) if label=='grouped5' else np.arange(len(ids))>=288)
            use=order(values)
            for r in (0,4):
                chosen=retain(old,use,r)
                after=flags(data,chosen,truth)
                model[label+'_reserve'+str(r)]={k:summarize(truth,before,after,m&valid,cap)
                       for k,m in groups.items() if (m&valid).any()}
        results[str(width)]=model
    return dict(groups=5,features=17,diagonal_shrinkage=.5,results=results)

if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
