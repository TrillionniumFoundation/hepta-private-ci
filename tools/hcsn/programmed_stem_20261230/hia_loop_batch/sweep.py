"""Width ablation, full-horizon trace digest and independent solver exclusion."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch
import ctypes as ct
import json
import sys
import numpy as np
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hia_loop_batch.engine import Batch,HERE,require
from hia_loop_batch.verify import source,ORIGINAL
from hia_loop_batch.bridge import extract_many,default

STRESS='f1f827c922ac5712a98028a5b138db9f64206a16bbbb1f44a74273409c32cb07'


def isolated():
    fixtures=[
        ('calendar_set','介于05:09和15:31之间',['05:09和15:31']),
        ('calendar_set','分别05:09和15:31提醒',['05:09','15:31']),
        ('calendar_query','between 05:09 and 15:31',['05:09 and 15:31']),
        ('calendar_query','both at 05:09 and 15:31',['05:09','15:31']),
        ('alarm_query','一个周三',['周三']),
        ('other','08:15',[]),('alarm_set','a'*1025,[]),('alarm_set',None,[])]
    def forbidden(*a,**kw):
        raise RuntimeError('unauthorized fallback')
    kernel=default()
    for owner,dispatch in ((kernel._owner._gate,kernel._g),(kernel._owner._mass,kernel._m)):
        require(ct.cast(owner,ct.c_void_p).value==ct.cast(dispatch,ct.c_void_p).value,
                'function identity')
    with patch('loop_field.block.Block.run',forbidden),patch('clock_spans.sensor.decode',forbidden),\
            patch('clock_spans.sensor.greedy',forbidden),patch('loop_action.model.default',forbidden),\
            patch('hia_loop.native_loop.Decoder.run',forbidden):
        answers=extract_many([(task,text) for task,text,_ in fixtures])
    for (_,text,expected),rows in zip(fixtures,answers,strict=True):
        require([h['value'] for h in rows]==expected,'semantic check')
        require(all(set(h)=={'slot','weight','value','start','end'} and
                    text[h['start']:h['end']]==h['value'] for h in rows),'reply fields')
    require((kernel.successes,kernel.gates,kernel.masses)==(1,33318,41062),'native calls')
    return dict(cases=len(fixtures),batch_calls=kernel.successes,gate=kernel.gates,mass=kernel.masses,
                same_function_addresses=True,host_solvers_disabled=True)


def stress(kernel):
    from loop_field import Interval
    raw=(HERE.parent/'hia_loop/SYNTHETIC.json').read_bytes()
    require(sha256(raw).hexdigest()==STRESS,'prior capacity record')
    ref=json.loads(raw)['cases']['capacity']
    n=1024
    hits=[Interval(0,n,10)]+[Interval(i,i+1,16) for i in reversed(range(n))]
    gates,masses=kernel.gates,kernel.masses
    item,=kernel.run([(n,hits)],collect=True)
    d=sha256()
    d.update(np.asarray([n,len(hits)],dtype='<i8').tobytes())
    d.update(item.trace.view('<i8'))
    require(d.hexdigest()==ref['trace_sha256'] and item.ids()==tuple(range(n,0,-1)) and
            item.final[n]==ref['final_score'] and kernel.gates-gates==ref['gate'] and
            kernel.masses-masses==ref['mass'],'capacity')
    return dict(trace_sha256=d.hexdigest(),steps=len(item.pulses),checked_words=item.trace.size,
                final_score=int(item.final[n]),gate=ref['gate'],mass=ref['mass'])


def sweep(kernel,folder):
    from clock_spans.sensor import decode
    raw=(HERE.parent/'hia_loop/DEVELOPMENT.json').read_bytes()
    require(sha256(raw).hexdigest()==ORIGINAL,'prior reference')
    prior=json.loads(raw)
    rows=sorted([(n,h) for l,n,h in source(folder,prior)],key=lambda z:2*z[0]+len(z[1]))
    expected=[decode(n,h) for n,h in rows]
    widths=(1,16,64)
    observations=defaultdict(list)
    counts={}
    for k in range(3):
        for size in widths[k:]+widths[:k]:
            groups=[rows[i:i+size] for i in range(0,len(rows),size)]
            gates,masses,calls=kernel.gates,kernel.masses,kernel.successes
            start,cpu=perf_counter_ns(),process_time_ns()
            result=[]
            for group in groups:
                result.extend(kernel.decode(group))
            elapsed={'wall_ns':perf_counter_ns()-start,'cpu_ns':process_time_ns()-cpu}
            require(result==expected and kernel.gates-gates==prior['totals']['gate']
                    and kernel.masses-masses==prior['totals']['mass'],'width invariance')
            require(kernel.successes-calls==len(groups),'foreign calls')
            counts[size]=len(groups)
            observations[size].append(elapsed)
    return dict(episodes=len(rows),calls_per_pass=counts,gate_per_pass=prior['totals']['gate'],
                mass_per_pass=prior['totals']['mass'],repeats=3),dict(
                runs=observations,median_wall_ns={w:median(r['wall_ns'] for r in obs)
                                                for w,obs in observations.items()})


if __name__=='__main__':
    engine=Batch()
    tests=dict(isolated=isolated(),capacity=stress(engine))
    tests['width'],timing=sweep(engine,Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp'))
    print(json.dumps(tests,sort_keys=True,indent=1))
    print(json.dumps(timing,sort_keys=True,indent=1),file=sys.stderr)
