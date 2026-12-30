"""Offline finite preservation gate for direct prototype writes.
Frozen Q24 score selector. Compilation sees only its own training rows."""
from collections import Counter
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_factor_audio import (check,matrices,parse,quantize,np,compile_bank,centroid)


def rank_scores(scores,labels):
    which=np.argmax(scores,axis=1)
    best=scores[np.arange(scores.shape[0]),which]
    unique=np.count_nonzero(scores==best[:,None],axis=1)==1
    tags=np.asarray([labels[i] if u else '' for i,u in zip(which,unique,strict=True)])
    return best,tags


def margins(xs,old,new):
    m=np.stack([quantize(x) for x in xs])
    a,b=zip(*old.items())
    c,d=zip(*new.items())
    old_values,old_preds=rank_scores(m@np.stack(b).T,a)
    new_values,new_preds=rank_scores(m@np.stack(d).T,c)
    return new_values-old_values,old_preds,new_preds


def compile_child(words,xs,tags,arm='half'):
    means=centroid(xs,tags)
    candidate=compile_bank(words,means,arm)
    old={p:k for p,k in candidate.items() if p in means}
    new={p:k for p,k in candidate.items() if p not in means}
    check(bool(old),'no labelled prototype')
    if not new:return old,new,dict(none=0,correct=0,all=0)
    diff,old_tags,new_tags=margins(xs,old,new)
    eligible=new_tags!=''
    preserve=old_tags==np.asarray(tags)
    def fit(mask):
        b=max(0,int(np.max(diff[mask],initial=0)))
        check(not np.any(mask&(diff>b)),'finite preservation')
        if b>0:check(np.any(mask&(diff>b-1)),'minimum integer bias')
        return b
    return old,new,dict(none=0,correct=fit(preserve&eligible),all=fit(eligible))


def choose(old,new,bias,x):
    """Literal old priority on ties. Empty strings denote abstention."""
    if not new:
        labels,bank=zip(*old.items())
        return str(rank_scores(quantize(x)[None,:]@np.stack(bank).T,labels)[1][0])
    diff,a,b=margins([x],old,new)
    return str(b[0] if b[0] and int(diff[0])>bias else a[0])


def frozen(book,sound,src,arm='half'):
    book,sound,src=map(Path,(book,sound,src))
    exact,rows=parse(book,sound,src)
    h=matrices(src,sound)['renewal']
    return compile_child(set(exact.values()),h,[p for x,t,p in rows],arm)


def audit(book,sound,voice,src):
    exact,rows=parse(book,sound,src)
    tags=[p for _,_,p in rows]
    words=set(exact.values())
    fold={p:j%5 for j,p in enumerate(sorted(words))}
    bank=matrices(src,sound)
    results={}
    for kind,arr in bank.items():
        analyses={}
        for arm in ['signed','half']:
            old,new,beta=compile_child(words,arr,tags,arm)
            diff,a,b=margins(arr,old,new)
            check(len(new)==2 and len(old)==45,'child')
            info=dict(beta=beta,old_training_correct=int(np.count_nonzero(a==tags)),
                strict_improvements_in_new_logit=int(np.count_nonzero((b!='')&(diff>0))),
                old_training_harm=int(np.count_nonzero((a==tags)&(b!='')&(diff>0))))
            for grouping,group in [
                ('whole_route',[fold[p] for p in tags]),
                ('whole_entity',[x for x,t,p in rows])]:
                report=Counter()
                for group_id in sorted(set(group)):
                    held=[i for i,c in enumerate(group) if c==group_id]
                    fit=[i for i,c in enumerate(group) if c!=group_id]
                    old,new,bias=compile_child(words,arr[fit],[tags[i] for i in fit],arm)
                    gap,base,extra=margins(arr[held],old,new)
                    report['episodes']+=1
                    report['queries']+=len(held)
                    report['positive_correct_bias']+=int(bias['correct']>0)
                    report['positive_all_bias']+=int(bias['all']>0)
                    for i,oldtag,newtag,d in zip(held,base,extra,gap,strict=True):
                        truth=tags[i]
                        report['baseline_correct']+=int(oldtag==truth)
                        report['unseen_target_class']+=int(truth not in old)
                        for key,penalty in bias.items():
                            changed=bool(newtag) and d>penalty
                            out=newtag if changed else oldtag
                            report[key+'_correct']+=int(out==truth)
                            report[key+'_changed']+=int(changed)
                            report[key+'_gained']+=int(changed and out==truth)
                            report[key+'_lost']+=int(changed and oldtag==truth)
                info[grouping]=report
            analyses[arm]=info
        results[kind]=analyses
    return dict(scope='training projection cross checks only; no unobserved outputs',
                variants=results)

if __name__=='__main__':
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
