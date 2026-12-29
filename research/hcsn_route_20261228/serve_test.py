"""Single-event CPU measurements and all 15 valid role subsets. No sensor or text corpus."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import time
import numpy as np
if __package__:
    from .fusion import SIZES,require,Q24
    from .runtime import Route,ROLES
    from .negative import negative,synthetic
    from .hia import recover
else:
    from fusion import SIZES,require,Q24
    from runtime import Route,ROLES
    from negative import negative,synthetic
    from hia import recover


def packet(j):
    z = synthetic()
    return dict(intent='I need to activate my new card',motion1=np.roll(z,j%128,axis=0),
                motion2=np.roll(z,(j*7+1)%128,axis=0),memory=(37*j+9)%733)


def subsets(route):
    addr = 0
    digest = sha256()
    calls = route.shared.calls
    sets = 0
    for j in [0,1,9,23,63,107]:
        body = packet(j)
        full = route.consume(route.envelope(**body))
        digest.update(full.tobytes())
        require(not full.flags.writeable,'mutable delivery')
        for mask in range(1,16):
            subset = {k:v for i,(k,v) in enumerate(body.items()) if mask>>i&1}
            partial = route.consume(route.envelope(**subset))
            for i,(low,high) in enumerate([(0,154),(154,166),(166,178),(178,182)]):
                if mask>>i&1:
                    require(np.array_equal(partial[0,low:high],full[0,low:high]) and
                            partial[0,182+i]==full[0,182+i],'presence interference')
                else:
                    require(not partial[0,low:high].any() and not partial[0,182+i],'inactive role leaked')
            digest.update(partial.tobytes())
            sets += 1
            addr += int(bool(mask&8))
    require(route.shared.calls-calls==sets+6,'extra affine path')
    return dict(subsets=15,packet_checks=sets,with_addresses=addr,shared_forwards=sets+6,
                receipt=digest.hexdigest(),max_width=route.shared.d)


def bench(route):
    latency = {}
    for mode in ['memory','intent','motion1','motion2','all']:
        queued = []
        for i in range(144):
            items = packet(i)
            queued.append(route.envelope(**(items if mode=='all' else {mode:items[mode]})))
        calls = route.shared.calls
        n_calls = route.native.invocations
        ns = []
        status = []
        for req in queued:
            start = time.perf_counter_ns()
            result = route.submit(req)
            ns.append(time.perf_counter_ns()-start)
            status.append(result['status'])
        require('refused' not in status and route.shared.calls-calls==144 and
                route.native.invocations-n_calls==288,'forward count')
        delayed = np.array(ns[16:])/1.e6
        median,p95,p99 = np.quantile(delayed,[.5,.95,.99],method='higher')
        latency[mode] = dict(samples=len(delayed),warmups=16,median_ms=float(median),p95_ms=float(p95),
                             p99_ms=float(p99),max_ms=float(np.max(delayed)),
                             over20ms=int((delayed>20).sum()),over1280ms=int((delayed>1280).sum()),
                             candidates=status[16:].count('candidate'))
    return latency


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['models','drives','patch']:
        p.add_argument(name,type=Path)
    p.add_argument('--latency',action='store_true')
    args = p.parse_args()
    reference = None
    for size in SIZES:
        route = Route(size,args.models,args.drives,args.patch)
        row = dict(size=size,digest=route.identity)
        if args.latency:
            row['latency'] = bench(route)
        else:
            row['checks'] = negative(route)
            row['subsets'] = subsets(route)
            if not reference:
                reference = row['subsets']['receipt']
            require(row['subsets']['receipt']==reference,'width support')
        print(json.dumps(row,allow_nan=False,sort_keys=True),flush=True)
        del route


if __name__=='__main__':
    main()
