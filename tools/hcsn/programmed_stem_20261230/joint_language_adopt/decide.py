"""Only observation, gate and old validation scores enter these decisions."""
from pathlib import Path
import sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import adopt as a


def decide(work,k,ref,clock):
    hia,direct,observed=a.branches(k,clock,work)
    validation=a.chapter(work,clock,ref,'validation')
    approve={name:a.batch(clock,a.select(work,name,'approve'))[0] for name in a.NAMES}
    result={}
    for seed in ref['edits']:
        root=a.parent(work,seed,ref)
        base=a.Model(root,clock)
        joined=a.Model(a.pooled(k,root,hia),clock)
        previous=base.assess(validation)['kn8']
        pooled=joined.assess(validation)['kn8']
        local={}
        for name in a.NAMES:
            data=approve[name]
            old=base.assess(data,k=k)
            expected=a.raw_join(root,direct[name])
            candidate=k.combine(root,hia[name],59392)
            assert candidate==expected
            child=a.Model(candidate,clock)
            new=child.assess(data,k=k)
            xx,yy,nn,_=data
            control=a.Model(expected,clock).assess((xx,yy,nn,a.radix.direct(xx.reshape(-1,64))))['kn8']
            assert control==new['kn8']
            full=joined.assess(data)['kn8']
            delta=a.difference(new['kn8'],old['kn8'])
            integer=a.difference(new['native'],old['native'])
            local[name]=dict(image=child.identity,prior=old,candidate=new,same_direct=True,
                             delta=delta,approved=a.local(delta),native_approved=a.local(integer),
                             pooled=full,pool_delta=a.difference(full,old['kn8']))
        drift=a.difference(pooled,previous)
        gates=a.global_decision([v['pool_delta'] for v in local.values()],drift)
        result[seed]=dict(parent=base.identity,books=local,pooled=joined.identity,
            validation=dict(before=previous,after=pooled,delta=drift),policy=gates)
        print('sealed',seed,file=sys.stderr,flush=True)
    return dict(observed=observed,models=result)


def run(work):
    ref=a.setup(work)
    code,identity=a.v.measure(work,ref)
    clock=a.radix.Clock(code)
    with tempfile.TemporaryDirectory(dir=a.D) as target:
        k=a.na.Native(work,Path(target),code)
        data=decide(work,k,ref,clock)
        return dict(**data,program=k.identity,projection=identity,
                    files={p:a.sha((a.D/p).read_bytes()) for p in a.FILES})


if __name__=='__main__':
    sys.stdout.buffer.write(a.blob(run(Path(sys.argv[1]).resolve())))
