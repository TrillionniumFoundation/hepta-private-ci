"""Refit the training vocabulary after every purge until projected inputs are disjoint."""
from sweeps import *
from solve import cross,schur
from prefix import canonical,norm

def word_keys(corpus,tr):
    a,b=corpus.by_word
    freq=np.asarray(((a[tr]+b[tr])>0).sum(axis=0)).ravel()
    chosen=[]
    for mask,k in ((corpus.unigram,384),(~corpus.unigram,128)):
        ids=np.flatnonzero(mask & (freq>0))
        assert len(ids)>=k
        chosen.extend(ids[np.argsort(-freq[ids],kind='stable')[:k]])
    keys=[]
    for m in (a,b):
        counts=m[:,chosen].toarray().astype(np.int32)
        keys.append(canonical(counts))
    return keys

def converge(corpus,starts,tr,te):
    sizes=[]
    while True:
        sizes.append(len(tr))
        now,old=word_keys(corpus,tr)
        past=corpus.masks[1][1]
        clash=np.isin(now,now[te]) | (past & np.isin(old,old[te[past[te]]]))
        latest=np.maximum.accumulate(np.where(clash,ALL,-1))
        keep=tr[latest[tr]<starts[tr]]
        if len(keep)==len(tr):
            visible=np.unique(np.concatenate([np.arange(starts[j],j+1)for j in tr]))
            assert not np.intersect1d(now[visible],now[te]).size
            assert not np.intersect1d(old[visible[past[visible]]],old[te[past[te]]]).size
            return tr,sizes,corpus.lexical(tr)
        assert 0<len(keep)<len(tr)
        tr=keep

def fit_words(tr,te,f,L):
    output={k:np.zeros((len(te),27))for k in ('wsp','words','words_now','average','average_now','joint','joint_now')}
    for bit in (0,1):
        r=tr[d.X[tr,47]==bit]
        q=np.flatnonzero(d.X[te,47]==bit)
        groups=[np.flatnonzero(d.source[r]==s)for s in range(4)if s!=f//5]
        assert min(map(len,groups))>0
        ids=d.choose(sum(selector(r[j])for j in groups),256)
        a=d.feat(d.X[r],ids);x=d.feat(d.X[te[q]],ids);y=d.Y[r]
        b=L[r];z=L[te[q]]
        h=reg(cross(groups,a,a));g=reg(cross(groups,b,b))
        t=cross(groups,a,b);c=cross(groups,a,y);e=cross(groups,b,y)
        base=x@invmul(h,c)
        output['wsp'][q]=base
        for suffix,m in (('',1024),('_now',512)):
            block=t[:,:m]
            u,v=schur(h,g[:m,:m],block,c,e[:m])
            score=x@u+z[:,:m]@v
            center=np.column_stack((a,b[:,:m]))
            w=invmul(reg(center.T@center),center.T@y)
            ref=np.column_stack((x,z[:,:m]))@w
            assert np.max(abs(np.vstack((u,v))-w))<1e-8 and np.max(abs(score-ref))<1e-8
            assert np.array_equal(score.argmax(1),ref.argmax(1))
            it=block[61:62]
            wb=invmul(np.block([[h[61:62,61:62],it],[it.T,g[:m,:m]]]),np.vstack((c[61],e[:m])))
            lang=wb[0]+z[:,:m]@wb[1:]
            output['words'+suffix][q]=lang
            output['average'+suffix][q]=(base+lang)/2
            output['joint'+suffix][q]=score
    assert np.max(abs(output['wsp']-d.scores(d.rebuild(tr),te)))<1e-8
    return output

def run_words(tau):
    pins={k:sha((HERE/k).read_bytes())for k in ('words.py','words.md','sweeps.json')}
    prior=json.loads((HERE/'sweeps.json').read_bytes())
    assert all(sha((HERE/k).read_bytes())==v for k,v in prior['pins'].items())
    starts=endpoints(tau);corpus=Corpus(tau)
    sizes=[];pred={};rows=[]
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        assert len(tr)==prior['train'][f]
        tr,history,L=converge(corpus,starts,tr,te)
        sizes.append(history)
        scores=fit_words(tr,te,f,L)
        for k,v in scores.items():
            p=pred.setdefault(k,np.full(N,-1))
            assert np.all(p[te]==-1)
            p[te]=v.argmax(1)
            rows.append(dict(fold=f,method=k,train=len(tr),**metrics(p,te)))
        print(f,history,flush=True)
    assert all((p>=0).all()for p in pred.values())
    strata={'all':ALL,**{k:np.flatnonzero(DOMAIN==i)for i,k in enumerate(DOMAINS)}}
    record=dict(pins=pins,sizes=sizes,matched_central=['joint','joint_now'],
                metrics={s:{k:metrics(p,r) for k,p in pred.items()}for s,r in strata.items()},
                comparisons={b+'_vs_'+a:bootstrap(pred[a],pred[b],ALL)for a,b in (
                    ('wsp','joint'),('wsp','joint_now'),('wsp','average'),('wsp','average_now'),
                    ('words','joint'),('words_now','joint_now'),('average','joint'),
                    ('average_now','joint_now'),('joint','joint_now'),('average','average_now'))})
    assert all(sha((HERE/k).read_bytes())==v for k,v in pins.items())
    return {'words.json':(json.dumps(record,sort_keys=True,indent=2)+'\n').encode(),
            'words.csv':encode(rows)}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for name,b in run_words(Path(sys.argv[1])).items():
        if sys.argv[2:]==['--write']:(HERE/name).write_bytes(b)
        assert (HERE/name).read_bytes()==b,name
        print(name,sha(b))
