"""Explore uniform-screen failures without conflating them with collisions."""
from study_input import *


def common(a,b):
    y=(a+b)//2
    disputed=np.flatnonzero(abs(a-b)>2)
    if len(disputed)>3:return None
    keep=np.ones(len(y),bool)
    if len(disputed)>0:
        keep[disputed[0]]=False
        y[disputed[0]]=0
    if len(disputed)>1:y[disputed[1]]=a[disputed[1]]
    if len(disputed)>2:y[disputed[2]]=b[disputed[2]]
    assert all(np.count_nonzero(keep&(abs(y-q)>1))<=1 for q in (a,b))
    return Tap(y,keep,20)


def main():
    diagnostics=json.loads((HERE_I/'diagnostics.json').read_bytes())
    results={}
    q,x,_=choose(make_parent(0)[0],8)
    with tempfile.TemporaryDirectory(dir=HERE_I)as path:
        exe=build(path)
        for index,k in enumerate(NAMES):
            ref,_=make_parent(index)
            plans=probes(SEEDS[0],52)
            data=inputs(ref,plans)
            obs=noisy(data,measure(ref,plans,data),SEEDS[1]+index,24)
            for mode in SCHEMA:
                if diagnostics[k]['modes'][mode]['20']['all_noise']:continue
                faulty,taps,expected,clean=variant(ref,index,mode)
                actual,pristine=record(emit(ref,q,x,taps)[-1],index,20)
                sols,counts=infer(exe,faulty['network'],x,pristine,uniform=True)
                candidate=next(s for s in sols if s!=expected)
                model=reload_cfg(dict(faulty,network=apply(faulty['network'],candidate)))
                code=encode(emit(model,q,x,taps)[-1],20)
                common_record=common(pristine.code,code)
                detail=dict(alternate=candidate,delta=(code-pristine.code).tolist(),
                            incompatible=int(np.sum(abs(code-pristine.code)>2)))
                if common_record is not None:
                    answers,stats=infer(exe,faulty['network'],x,common_record)
                    detail.update(record=common_record.code.tolist(),kept=common_record.kept.tolist(),
                                  survivors=stats['solutions'])
                    assert stats['solutions']>=2
                # 'None' here excludes an alternative on the fixed output
                # records. Passing does not establish exact feasibility.
                alt,_=recover(model,obs,None)
                detail['output_screen']=alt is not None
                results[k+'/'+mode]=detail
    print(len(results),sum('record'in x for x in results.values()))
    save('floor.json',results)


if __name__=='__main__':main()
