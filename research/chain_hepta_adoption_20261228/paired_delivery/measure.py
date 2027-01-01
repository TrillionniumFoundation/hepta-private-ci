"""Paired CPU measurements for a fixed two-study catalog, with no data transfer in the timer."""
import hashlib
import json
from pathlib import Path
import sys
import time
import resource
import torch
import numpy as np

root=Path(sys.argv[1])
sys.path.insert(0,str(root))
import consumer as impl


def need(ok,label):
    if not ok:raise ValueError(label)


def h(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def file(p):
    return h(p.read_bytes())


def load(src,anchor):
    plan=read(src/'catalog.json')
    fields=('heads.npz','schema.json','seed0.npz','seed1.npz','seed2.npz')
    table=[]
    for i,state in enumerate(('initial','selected')):
        parts=[(src/state/name).read_bytes()for name in fields]
        for f,b in zip(fields,parts):
            need(plan['files'][i][f]=={'bytes':len(b),'sha256':h(b)},'bundle member')
        wire=h(b''.join(len(b).to_bytes(8,'big')+b for b in parts))
        expected=read(anchor/f'trial{i}.json')['result']
        need(expected['state']==state and expected['wire']==wire,'reference')
        table.append((state,wire,parts,expected))
    return table


def once(row,share,paths):
    state,wire,parts,expected=row
    before=time.monotonic_ns()
    cpu=time.process_time_ns()
    result=impl.analyze('review',state,paths,wire,parts,share)
    duration=time.process_time_ns()-cpu
    elapsed=time.monotonic_ns()-before
    details={}
    for name,data in result['tasks'].items():
        stats=data.pop('stats')
        n=len(stats)
        need(n=={'dsads':4,'mhealth':5}[name],'folds')
        for d in stats:
            need(d['total']==3 and d['calls']==(1 if share and state=='initial'else 3)
                 and d['total']==d['calls']+d['reused'],'calls')
        details[name]=stats
    need(result==expected,'equal to first native run')
    return dict(state=state,sharing=share,cpu_ns=duration,wall_ns=elapsed,folds=details,
                result=h(json.dumps(result,sort_keys=True,separators=(',',':')).encode()))


def main(src,anchor,out,*paths):
    torch.set_num_threads(2)
    cases=load(src,anchor)
    info=dict(plan=file(root/'PLAN_ZH.md'),consumer=file(root/'consumer.py'),measure=file(root/'measure.py'),
        catalog=file(src/'catalog.json'),reference=[file(anchor/f'trial{i}.json') for i in range(2)],
        torch=str(torch.__version__),numpy=np.__version__,threads=torch.get_num_threads())
    out.mkdir()
    with (out/'config.json').open('x')as fd:json.dump(info,fd,indent=1,sort_keys=True)
    for pair in range(4):
        for share in ([False,True] if pair%2==0 else [True,False]):
            for i,row in enumerate(cases):
                r=once(row,share,paths)
                key=f'{pair}_{int(share)}_{i}'
                with (out/(key+'.json')).open('x')as fd:
                    json.dump(r,fd,sort_keys=True,indent=1,allow_nan=False)
                print(key,r['wall_ns'],r['cpu_ns'],r['result'][:14],flush=True)
    print('lifetime_peak_kib',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),*sys.argv[5:])
