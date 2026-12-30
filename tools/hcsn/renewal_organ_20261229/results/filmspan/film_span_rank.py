"""Offline, hand-written duration and cross-view consensus scores.
No fitted labels or true alignment spans are used in forward scoring."""
from pathlib import Path
from collections import Counter
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_span_collect import np,require,topics

SHORT=24
SCALE=1<<24

def order(scores):
    return np.argsort(scores,axis=1,kind='stable')


def clip(x):
    return np.minimum(1.,np.maximum(0.,x))


def variable_span(a,b,n):
    return clip(np.abs(np.log((b.astype('f8')-a+1.)/(n+1.))))


def iou_defect(a,b,c,d):
    overlap=np.maximum(0,np.minimum(b,d)-np.maximum(a,c))
    size=(b-a)+(d-c)-overlap
    return 1-overlap/size


def measure(data,width=160,all_views=True):
    n=data['lengths'][:,:width]
    f=lambda k:data[k][:,:width]
    raw=f('raw');a=f('rawa');b=f('rawb')
    base=raw+np.float32(2.)/np.sqrt(n)
    prior=np.float32(.56)/np.sqrt(n)
    duration=variable_span(a,b,n)
    coarse=iou_defect(a,b,f('ca'),f('cb'))
    length_repaired=raw+prior
    timing=length_repaired+.2*duration
    result=dict(original=base,length=length_repaired,duration=timing,
        coarse_consistency=timing+.08*coarse)
    if all_views:
        agreement=sum(iou_defect(a,b,f(k+'a'),f(k+'b')) for k in ('renew','delta','wide','flex'))/4.
        mix=.5*raw+.25*f('renew')+.25*f('delta')
        result.update(views_only=mix+prior,agreement=timing+.08*agreement,
             reweighted=mix+prior+.2*duration+.08*agreement)
    return result


def pick(data,width=160,protect=0):
    """Copy at most sixteen from a legal, unsupervised candidate list.
    Return original column indices, ordered by new scores. Optionally keep
    old top-r inside the new set; this does not promise the same order."""
    costs=measure(data,width)
    new=order(np.rint(costs['reweighted']*SCALE).astype('i8'))
    if protect==0:return new[:,:16]
    old=order(costs['original'][:,:160])
    return retain(old,new,protect)


def retain(old,new,n):
    require(0<=n<=16,'prefix')
    selected=np.empty((len(old),16),dtype='i4')
    for i,row in enumerate(new):
        protected=set(old[i,:n].tolist())
        keep=protected.copy()
        for j in row:
            if len(keep)==16:break
            keep.add(int(j))
        selected[i]=[j for j in row if j in keep]
        require(protected<=set(selected[i]),'prefix lost')
    return selected


def flags(data,chosen,truth):
    match=np.take_along_axis(data['ids'],chosen,axis=1)==truth[:,None]
    return np.stack([match[:,0],match[:,:16].any(axis=1)],axis=1)


def segments(truth,table):
    old=np.arange(len(truth))<288
    new=~old
    novel=~np.isin(truth,truth[old])
    short=table[truth]<=SHORT
    return dict(all=old|new,prior=old,addition=new,novel=novel,short=short,
         novel_short=novel&short,long=~short,prior_short=old&short,addition_short=new&short)


def summarize(truth,old,now,mask,ceiling):
    y=truth[mask]
    addresses,ix,freq=np.unique(y,return_inverse=True,return_counts=True)
    scores=now[mask];reference=old[mask]
    record=dict(n=len(y),entities=len(addresses),ceiling=int(ceiling[mask].sum()))
    for k,lab in enumerate(('top1','top16')):
        hit=scores[:,k];base=reference[:,k]
        share=np.bincount(ix,weights=hit.astype(float))/freq
        prior=np.bincount(ix,weights=base.astype(float))/freq
        record[lab]=dict(correct=int(hit.sum()),gain=int((hit&~base).sum()),
              harm=int((~hit&base).sum()),macro_ppm=round(1e6*share.mean()) if len(share) else None,
              all_correct_subjects=int((share==1).sum()),improved_subjects=int((share>prior).sum()),
              worsened_subjects=int((share<prior).sum()))
    return record


def evaluate(training,voice,cache):
    truth,_=topics(training,voice)
    with np.load(cache,allow_pickle=False) as z:data={k:z[k] for k in z.files}
    labels=segments(truth,data['gallery_lengths'])
    base=order(measure(data,160,False)['original'])
    before=flags(data,base,truth)
    require(int(before[:,0].sum())==328 and int(before[:,1].sum())==451,'old control')
    runs={}
    for w in (160,640):
        cap=(data['ids'][:,:w]==truth[:,None]).any(axis=1)
        models=measure(data,w)
        arms={k:order(s)[:,:16] for k,s in models.items()}
        arms['Q24']=pick(data,w)
        for keep in (1,4,8):
            arms['reserved_'+str(keep)]=pick(data,w,keep)
        trials={}
        for arm,candidates in arms.items():
            ok=flags(data,candidates,truth)
            require(np.all(ok[:,1]<=cap),'address ceiling')
            trials[arm]={key:summarize(truth,before,ok,m,cap) for key,m in labels.items()}
        equal=np.all(arms['Q24']==arms['reweighted'],axis=1)
        runs[str(w)]=dict(same_quantized_order=int(equal.sum()),arms=trials)
    return dict(trials=runs,scope='previously visible training questions only',
        prior_entities=len(set(truth[:288])),added_entities=len(set(truth[288:])),
        common_entities=len(set(truth[:288])&set(truth[288:])),short_limit=SHORT)


if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
