"""Compile paired HIA implementations and run the unchanged ETT numerical trial plus boundary cases."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_qpair_20261229'
sys.path.insert(0,str(HERE))
from qpair import Coupled,Q,SIGN,check

SOURCE='7cce0d4b26272627ed360e261d59a284d29431acce17f4df7f76bce5901c5bf1'


def vectors():
    initial=[Q//2,Q//2-10]+[1]*10
    for h in [-SIGN,0,SIGN]:
        yield initial,[h]*12
    for i in range(12):
        w=[1]*12
        w[i]=Q-11
        v=[SIGN if k%2 else -SIGN for k in range(12)]
        yield w,v
    for value in range(-11,12):
        for offset in [-1,0,1]:
            yield [Q//2+offset,Q//2-10-offset]+[1]*10,[value+1]+[value]*11
    for i in range(12):
        for bad in (0,Q+1):
            w=initial.copy()
            w[i]=bad
            yield w,[0]*12
        h=[0]*12
        h[i]=SIGN+1
        yield initial,h
    yield [1]*12,[0]*12
    yield [Q]*12,[0]*12


def traps(api):
    from hepta.hia_program_runtime import HIAProgramBudgetExceeded,HIAProgramTrap
    params=[Q//2,Q//2-10]+[1]*10+[0,1]*12
    checks=[(api.host(12,12),'row_host',params,key,code) for key,code in
        [(dict(max_steps=744),'steps'),(dict(max_heap_bytes=335),'heap'),(dict(max_call_depth=1),'calls'),
         *[(dict(allocation_fail_at=k),'allocation') for k in [1,2,3]]]]
    checks.extend((api.writer,'edit_mass',args,{},'overflow') for args in [(0,0),(SIGN-1,1)])
    out=[]
    for program,fn,args,limits,code in checks:
        try:
            api.execute(program,fn,args,**limits)
        except (HIAProgramBudgetExceeded,HIAProgramTrap) as exc:
            check(exc.code==code,'unexpected failure')
            out.append(dict(fn=fn,limits=limits,reason=code,tick=exc.report['steps'],
                            live_at_stop=exc.report['resources']['live_bytes']))
        else:
            raise ValueError('expected VM refusal')
    return out


def measure(repo,compiler,ett):
    path=ett/'qhia.py'
    check(sha256(path.read_bytes()).hexdigest()==SOURCE,'trial code')
    sys.path[:0]=[str(ett),str(compiler),str(repo)]
    import qhia
    check(Path(qhia.__file__).resolve()==path.resolve(),'trial origin')
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        api=Coupled(repo,Path(tmp),qhia)
        diagnostic=qhia.trial(api)
        test=api.evidence()
        for w,h in vectors():
            api.raw(w,h)
        probes=traps(api)
        modules={k:sha256(Path(v.__file__).read_bytes()).hexdigest() for k,v in sys.modules.copy().items()
                 if k.startswith('hepta.') and getattr(v,'__file__',None)}
        return dict(diagnostic=diagnostic,trial=test,combined=api.evidence(),vm_only=probes,
                    trial_source=SOURCE,modules=modules,external_data=False,training=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    cli.add_argument('compiler',type=Path)
    cli.add_argument('--ett',type=Path)
    args=cli.parse_args()
    print(json.dumps(measure(args.repo.resolve(),args.compiler.resolve(),args.ett or
                             args.repo.resolve()/'tools/hcsn/learn_ett_20261229'),sort_keys=True,indent=2))
