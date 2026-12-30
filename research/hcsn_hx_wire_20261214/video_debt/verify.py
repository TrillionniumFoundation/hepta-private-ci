"""Verify actor splits and counts and summarize public, non-identifying results."""
import argparse
import json
import math
from pathlib import Path
import random
import statistics as st

ROOT=Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/(name+'.json')).read_text())


def gather(task,rows,symmetry):
    cfg=read('protocol')
    if symmetry:
        names=['raw','debt','tangent','leak']+(['clock'] if task=='order' else [])
    else:
        names=cfg['bp_models']+cfg['direct_models'][:2 if task=='video' else 3]
    row_shape={'video':1,'order':4,'take':2}[task] if not symmetry else (1 if task=='order' else .5)
    result={}
    assert len(rows)==6
    actor_scores={}
    for method in names:
        condition_scores={}
        times=[]
        ce=[]
        for fold,row in enumerate(rows):
            ids=[(i+4*fold)%24+1 for i in range(24)]
            assert row['fold']==fold and row['actors']==sorted(ids[20:])
            assert len(set(ids))==24 and set(row['models'])==set(names)
            assert row['n']==[int((4 if g in (7,18) else 8)*row_shape) for g in row['actors']]
            trials=row['models'][method]
            assert len(trials)==(1 if method in ('clock','linear','bilinear','raw') else 3)
            for tr in trials:
                assert tr['cpu']>0 and tr['wall']>0
                if not symmetry:
                    assert math.isfinite(tr['ce']) and len(tr['hash'])==64
                    ce.append(tr['ce'])
                if symmetry or method in cfg['direct_models']:
                    assert tr['choice'] in cfg['ridge']
                else:
                    assert 1<=tr['choice']<=cfg['epochs']
                times.append(tr['cpu'])
                for key,correct in tr['counts'].items():
                    scores=condition_scores.setdefault(key,{})
                    assert len(correct)==4
                    for actor,r,n in zip(row['actors'],correct,row['n']):
                        assert 0<=r<=n
                        if key in ('silent','blank') or (method=='linear' and task!='video'):
                            assert 2*r==n
                        scores.setdefault(actor,[]).append(r/n)
        assert all(len(x)==24 for x in condition_scores.values())
        actor_scores[method]={key:[st.mean(scores[i]) for i in range(1,25)]
                              for key,scores in condition_scores.items()}
        result[method]=dict(accuracy={k:round(st.mean(v),8) for k,v in actor_scores[method].items()},
                            median_cpu_s=round(st.median(times),6),runs=len(times))
        if ce:
            result[method]['mean_fold_seed_ce']=round(st.mean(ce),8)
    # Descriptive sensitivity to resampling people, conditional on fitted models.
    # Training sets overlap across folds. These are not independent fresh fits.
    rng=random.Random(730)
    sample=[[rng.randrange(24) for _ in range(24)] for _ in range(5000)]
    def contrast(a,b):
        delta=[x-y for x,y in zip(a,b)]
        stats=sorted(sum(delta[i] for i in row)/24 for row in sample)
        return dict(mean=round(st.mean(delta),8),p025=round(stats[124],8),
                    p975=round(stats[4874],8),positive=sum(v>0 for v in delta),
                    negative=sum(v<0 for v in delta))
    base=actor_scores['debt']['main']
    paired={'debt_minus_'+name:contrast(base,actor_scores[name]['main']) for name in names if name!='debt'}
    if task=='order':
        paired.update({name+'_same_minus_other':contrast(fields['main'],fields['other'])
                       for name,fields in actor_scores.items()})
    return dict(methods=result,paired=paired)


def summarize():
    if not __debug__:
        raise RuntimeError('assertions required')
    src=read('source')
    assert src['candidate_clips']==192 and src['retained']==184
    assert len(src['duplicates']['git_video'])==2 and len(src['duplicates']['git_audio'])==1
    assert len(src['arrays_sha256'])==64 and src['samples_max']/48000/2+.30<2.56
    main={name:gather(name,read(name),False) for name in ('video','order','take')}
    extra={name:gather(name,rows,True) for name,rows in read('symmetry').items()}
    return dict(primary=main,exploratory=extra)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    summary=summarize()
    if args.write:
        (ROOT/'summary.json').write_text(json.dumps(summary,allow_nan=False,indent=2)+'\n')
    elif summary!=read('summary'):
        raise ValueError('summary does not match')
    for section,tasks in summary.items():
        for task,info in tasks.items():
            print(section,task,{k:round(m['accuracy']['main'],4) for k,m in info['methods'].items()})
