"""Replay real and constructed tapes. The HIA trajectory is completed before verification."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json
import sys
import numpy as np
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hia_loop.native_loop import Decoder,HERE,require

AUDIT = 'c2577117e4df9c6df4ac63df517786f83735116ea8af8fc12dbac8934ba7bbdf'
MATRIX = '153646d74e5bee9a7ad4dfd572158945314c7efd5e19109581f2f2db5c7a4250'


def verify(decoder,block,n,h,digest,times):
    from loop_field.network import pack,tags
    calls = decoder.ops.calls.copy()
    begin = perf_counter()
    answer,trace = decoder.run(n,h,collect=True)
    times['hia_with_tape_and_trace'] += perf_counter()-begin
    # Compute reference only afterwards.
    signals = pack([(n,h)])
    start = perf_counter()
    y,_,states = block.run(*signals,trace=True)
    times['csr_with_trace_no_pack'] += perf_counter()-start
    t = 2*n+len(h)
    a = (n+1)*t
    gate = decoder.ops.calls['gate']-calls['gate']
    mass = decoder.ops.calls['mass']-calls['mass']
    require((gate,mass)==(9*a+5*t,11*a+8*t),'unexpected native counts')
    require(trace.shape==(t,3*(n+1)+2) and len(states)==t,'trace length')
    require(answer==y[:,0].tolist(),'pulse disagreement')
    # Compare each live state word, including cursor and pulse. Every omitted
    # address of the full 1024-address matrix must remain identically zero.
    for observed,ref in zip(trace,states,strict=True):
        for j,k in enumerate(('score','left','ident')):
            region = ref[block.index[k],0]
            require(np.array_equal(observed[j*(n+1):(j+1)*(n+1)],region[:n+1])
                    and not region[n+1:].any(),'register mismatch '+k)
        require(np.array_equal(observed[-2:],ref[-2:,0]),'cursor or output mismatch')
    ids = tuple(x-1 for x in reversed(answer) if x)
    require(ids==tags(y)[0] and (not t or trace[-1,-2]==0),'final state')
    digest.update(np.asarray([n,len(h)],dtype='<i8').tobytes())
    digest.update(trace.astype('<i8',copy=False).tobytes())
    q = Counter(cases=1,edges=len(h),positions=n,ticks=t,scanned_addresses=a,
                checked_live_words=trace.size,omitted_zero_words=(1024-n)*3*t,
                mass=mass,gate=gate,selected=len(ids))
    # Post hoc trace statistics; never fed to either decoder.
    for tick,(src,dst,w,hit,tag,rev) in enumerate(signals[1][:,:,0].tolist()):
        if hit:
            prev = trace[tick-1]
            offer = int(prev[src])+1025*(dst-src+w-9)-1
            incumbent = int(prev[dst])
            q['strict_win' if offer>incumbent else 'equal' if offer==incumbent else 'lower'] += 1
    return q,ids,trace


def synthetic(decoder,block,times):
    from loop_field import Interval as I
    cases = {
        'empty': (0,[]),
        'empty_gaps': (5,[]),
        'skip_tie': (2,[I(0,1,11),I(0,2,10)]),
        'count_tie': (2,[I(0,1,10),I(1,2,10),I(0,2,11)]),
        'duplicate': (3,[I(1,3,16),I(1,3,16)]),
        'input_order': (3,[I(1,3,11),I(0,3,10)]),
        'cover_vs_parts': (3,[I(1,3,13),I(0,3,16),I(0,1,16),I(0,2,10)]),
        'dense': (32,[I(i,j,10+(i*5+j*11)%7) for j in range(32,0,-1) for i in range(j)]),
        'capacity': (1024,[I(0,1024,10)]+[I(i,i+1,16) for i in reversed(range(1024))]),
    }
    checks = {}
    total = Counter()
    for name,(n,h) in cases.items():
        d = sha256()
        q,ids,trace = verify(decoder,block,n,h,d,times)
        total.update(q)
        best = int(trace[-1,n]) if len(trace) else 1
        if name=='capacity':
            require(best==8395777 and ids==tuple(range(1024,0,-1)),'max-score witness')
        checks[name] = dict(**q,final_score=best,trace_sha256=d.hexdigest())
        if n<=5:
            checks[name].update(zero_based_ids=ids,trace=trace.tolist(),
                                inputs=[vars(item) for item in h])
    return dict(cases=checks,totals=total)


def development(decoder,block,times,folder):
    require(sha256((HERE.parent/'loop_action/audit.py').read_bytes()).hexdigest()==AUDIT,
            'development reader drift')
    from loop_action.audit import development as seen,fields,counts,packed,report,PINS
    from loop_action.model import candidates
    metrics = {l:Counter() for l in ('en','zh')}
    dynamics = {l:Counter() for l in metrics}
    digests = {l:sha256() for l in metrics}
    for c in seen(folder):
        n,h,pos = candidates(c.task,c.text)
        measured,ids,_ = verify(decoder,block,n,h,digests[c.lang],times)
        dynamics[c.lang].update(measured)
        g = packed(c.text,c.reference)
        pred = fields(c,pos,[h[i] for i in ids])
        metrics[c.lang].update(counts(g,pred))
    require(all(z['n']==498 for z in metrics.values()),'missing cases')
    total = dynamics['en']+dynamics['zh']
    return dict(metrics={l:report(z) for l,z in metrics.items()},dynamics=dynamics,totals=total,
                uncompressed_pins=PINS,trace_sha256={l:v.hexdigest() for l,v in digests.items()})


def main(which,folder):
    decoder = Decoder()
    from loop_field import Network
    block = Network().block
    require(block.info()['csr_digest']==MATRIX,'wrong reference')
    times = Counter()
    if which=='synthetic':
        result = synthetic(decoder,block,times)
    elif which=='development':
        result = development(decoder,block,times,folder)
    else:
        raise ValueError('expected synthetic or development')
    for kind,num in decoder.ops.calls.items():
        require(num == result['totals'][kind],'call mismatch')
    result.update(matrix=MATRIX,source='hia_feedback.Native.mass and .gate',mode=which)
    print(json.dumps(result,sort_keys=True,indent=1,allow_nan=False))
    print(json.dumps(dict(seconds=times),sort_keys=True,indent=1),file=sys.stderr)


if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]) if len(sys.argv)>2 else Path('/tmp'))
