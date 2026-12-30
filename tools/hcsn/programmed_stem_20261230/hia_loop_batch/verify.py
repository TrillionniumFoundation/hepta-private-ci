"""Compare solver states and then time a common candidates-to-hits contract."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, process_time_ns
import json
import sys
import numpy as np
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hia_loop_batch.engine import Batch, HERE, require

AUDIT = 'c2577117e4df9c6df4ac63df517786f83735116ea8af8fc12dbac8934ba7bbdf'
ORIGINAL = '3824cb11e79e19c677b2d298388d65489d248b2aca74380d345b1e949522c443'
GROUP = 16


def source(folder,prior):
    require(sha256((HERE.parent/'loop_action/audit.py').read_bytes()).hexdigest()==AUDIT,
            'wrong reader')
    from loop_action.audit import development
    from loop_action.model import candidates
    rows = []
    for case in development(folder):
        n,h,_ = candidates(case.task,case.text)
        # Discard references. All arms receive the same list of candidate objects.
        rows.append((case.lang,n,h))
    for lang in ('en','zh'):
        selected = [(n,len(h)) for l,n,h in rows if l==lang]
        require(len(selected)==prior['dynamics'][lang]['cases']==498,'row count')
    return rows


def chunks(rows):
    for i in range(0,len(rows),GROUP):
        yield rows[i:i+GROUP]


def compare(rows,kernel,scalar,net,prior):
    from loop_field.network import pack,tags
    from clock_spans.sensor import decode
    digests = {l:sha256() for l in ('en','zh')}
    tally = Counter()
    for group in chunks(rows):
        runs = kernel.run([(n,h) for l,n,h in group],collect=True)
        for (l,n,h),trial in zip(group,runs,strict=True):
            pulses,reference = scalar.run(n,h,collect=True)
            expected = decode(n,h)
            require(pulses==trial.pulses.tolist() and np.array_equal(trial.trace,reference),
                    'native scalar divergence')
            output,state,frames = net.block.run(*pack([(n,h)]),trace=True)
            require(trial.ids()==tags(output)[0] and [h[i] for i in trial.ids()]==expected,
                    'selection mismatch')
            require(len(frames)==len(trial.trace),'ticks')
            for actual,ref in zip(trial.trace,frames,strict=True):
                require(np.array_equal(actual[-2:],ref[-2:,0]),'clock or pulse')
                for j,field in enumerate(('score','left','ident')):
                    vector = ref[net.block.index[field],0]
                    require(np.array_equal(actual[j*(n+1):(j+1)*(n+1)],vector[:n+1])
                            and not vector[n+1:].any(),'register mismatch')
            if len(frames):
                require(np.array_equal(trial.final,trial.trace[-1]),'last state mismatch')
            digests[l].update(np.asarray([n,len(h)],dtype='<i8').tobytes())
            digests[l].update(trial.trace.astype('<i8',copy=False).tobytes())
            tally.update(rows=1,edges=len(h),ticks=len(reference),words=reference.size,
                         selected=len(expected))
    trace = {l:d.hexdigest() for l,d in digests.items()}
    require(trace==prior['trace_sha256'],'prior trace mismatch')
    require(kernel.gates==scalar.ops.calls['gate']==prior['totals']['gate'] and
            kernel.masses==scalar.ops.calls['mass']==prior['totals']['mass'],'operator count')
    return dict(**tally,trace_sha256=trace,batch_calls=kernel.successes,
                gate=kernel.gates,mass=kernel.masses,matrix=net.block.info()['csr_digest'])


def benchmark(corpus,kernel,scalar,net,prior):
    from clock_spans.sensor import decode
    from loop_field.network import pack,tags
    rows = sorted([(n,h) for l,n,h in corpus],key=lambda z:2*z[0]+len(z[1]))
    groups = list(chunks(rows))
    def run(name,blocks):
        results = []
        for group in blocks:
            if name=='dispatch':
                results.extend(kernel.decode(group))
            elif name=='csr_group':
                pulses,_,_ = net.block.run(*pack(group))
                results.extend([[h[i] for i in chosen] for (n,h),chosen
                                in zip(group,tags(pulses),strict=True)])
            elif name=='csr_row':
                results.extend(net.decode(n,h) for n,h in group)
            elif name=='scalar':
                results.extend(scalar.decode(n,h) for n,h in group)
            elif name=='dp':
                results.extend(decode(n,h) for n,h in group)
            else:
                raise ValueError('arm')
        return results
    names = ['dp','csr_row','csr_group','dispatch','scalar']
    for name in names:
        run(name,groups[:1])
    times = {}
    baseline = None
    for name in names:
        before = kernel.successes,kernel.gates,kernel.masses,dict(scalar.ops.calls)
        start = perf_counter_ns(),process_time_ns()
        result = run(name,groups)
        cpu = process_time_ns()-start[1]
        wall = perf_counter_ns()-start[0]
        times[name] = dict(wall_ns=wall,cpu_ns=cpu)
        if baseline is None:
            baseline = result
        require(result==baseline and len(result)==len(rows),'timed output mismatch')
        if name=='dispatch':
            require(kernel.successes-before[0]==len(groups) and
                    kernel.gates-before[1]==prior['totals']['gate'] and
                    kernel.masses-before[2]==prior['totals']['mass'],'lost dispatch calls')
        if name=='scalar':
            for k in ('gate','mass'):
                require(scalar.ops.calls[k]-before[3][k]==prior['totals'][k],'lost scalar calls')
    return dict(orders=names,timing=times,scope='candidate lists to selected hits, no trace',
                length_order='2*n+m',batch=GROUP,batches=len(groups),rows=len(rows),
                ticks=sum(2*n+len(h) for n,h in rows),
                csr_group_ticks=sum(len(g)*max(2*n+len(h) for n,h in g) for g in groups),
                dispatch_seconds_ratio_to_scalar=times['dispatch']['wall_ns']/times['scalar']['wall_ns'])


def run(folder):
    kernel = Batch()
    from hia_loop import Decoder
    from loop_field import Network
    scalar,net = Decoder(),Network()
    data = (HERE.parent/'hia_loop/DEVELOPMENT.json').read_bytes()
    require(sha256(data).hexdigest()==ORIGINAL,'wrong prior trace')
    old = json.loads(data)
    require(net.block.info()['csr_digest']==old['matrix'],'reference matrix drift')
    rows = source(folder,old)
    audit = compare(rows,kernel,scalar,net,old)
    timing = benchmark(rows,kernel,scalar,net,old)
    print(json.dumps(audit,sort_keys=True,indent=1,allow_nan=False))
    print(json.dumps(timing,sort_keys=True,indent=1,allow_nan=False),file=sys.stderr)


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp'))
