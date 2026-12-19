"""Sensitivity of the packet route to 64 alternative, label-blind permutations."""
from implicit import (np,ROOT,exp,params,threadpool_limits,snap,updated,pair,source_stats,speaker_fit,
                      speakers,MODELS,argparse,json,digest,HERE,Path,packet,pooled_ball,infer)


def evaluate(audio):
    (xs,ys,_),dev,(old,yo,so)=exp.load_data('audio',audio)
    rows = list(speakers(dev,'dev',audio))
    xq = np.concatenate([q for _,(q,_),_ in rows])
    yq = np.concatenate([y for _,(_,y),_ in rows])
    target=np.repeat(np.arange(4),90)
    refs = {}
    for model in MODELS:
        p=params('audio',model)
        stats=source_stats(p,xs,ys)
        qs=[updated(p,speaker_fit(p,stats,x,y,.03,4,True)) for (x,y),_,_ in rows]
        refs[model]=p,qs,snap(p,xq),snap(p,old)
    report={}
    for alpha in (.7,1.):
        rules=[]
        archive=xs
        for (x,_),_,_ in rows:
            rules.append(pooled_ball(archive,x,'mean',10,alpha))
            archive=np.concatenate((archive,x))
        samples=[]
        for seed in range(45000,45064):
            def gates(z,groups):
                a=np.zeros((len(z),len(rules)))
                for j,rule in enumerate(rules):
                    rng=np.random.default_rng(seed)
                    for s in np.unique(groups):
                        sel=groups==s
                        a[sel,j]=packet(z[sel],rule,'mean',10,rng)
                return a
            ao,an=gates(old,so),gates(xq,target)
            rec=[int((ao.max(1)>0.).sum())]
            for m in MODELS:
                p,qs,ref,oldref=refs[m]
                z,msg,_=infer(p,qs,xq,an)
                zo,mo,_=infer(p,qs,old,ao)
                damage=pair(zo,mo,oldref,yo)
                rec.extend([pair(z,msg,ref,yq)['hits'],damage['hits'],damage['flips']])
            samples.append(rec)
        report[str(alpha)]=dict(fields=['old_touched','active_new','active_old','active_flips',
                                          'adam13_new','adam13_old','adam13_flips'],
                                min_med_max=np.quantile(samples,[0,.5,1],axis=0).tolist(),
                                means=np.mean(samples,axis=0).tolist(),
                                none_touched=sum(r[0]==0 for r in samples),
                                rows=samples)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=parser.parse_args()
    with threadpool_limits(1):
        r=evaluate(args.audio)
        r.update(code=digest(Path(__file__)),common=digest(HERE/'implicit.py'))
        print(json.dumps(r,allow_nan=False,indent=1))
