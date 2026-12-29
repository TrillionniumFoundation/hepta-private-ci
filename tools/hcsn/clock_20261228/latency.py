"""CPU latency compared with the prior checked HIA path and an independently batched control."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import tempfile
from time import perf_counter_ns

import numpy as np
from bridge import Clock, Q, check
from tools.hcsn.renewal_evidence_20261228.native_fields import Fields
from tools.hcsn.renewal_evidence_20261228.native_renewal import NativeRenewal
from reference import oracle

SHAPES = [(1,1),(257,1),(512,7),(8,1024),(4,2048),(3,2560),(1,4096),(1,8192)]
REPEATS = 21


def legacy(fields,renewal,x,initial,batch):
    n,d = x.shape[:2]
    state = np.rint(initial*(1<<24)).astype('<u8')
    view = x.reshape(n*d,3)
    answer = np.empty_like(x)
    lanes = np.empty((d,7),dtype='<u8')
    if batch:
        coeff = fields.channels(*view.T).reshape(n,d,12)
    for i in range(n):
        c = coeff[i] if batch else fields.channels(*x[i].T)
        lanes[:,:2],lanes[:,2:] = state,c[:,:5]
        state = renewal.step(lanes)
        answer[i,:,:2] = state
        if not batch:
            answer[i,:,2] = fields.mix(state[:,0],c[:,5])
    if batch:
        v = fields.mix(answer[:,:,0].astype('<u8').ravel(),coeff[:,:,5].ravel())
        answer[:,:,2] = v.reshape(n,d)
    answer[:,:,:2] /= 1<<24
    return answer


def summary(raw):
    return dict(ns=raw,median_ns=int(np.median(raw)),p95_ns=int(np.percentile(raw,95)))


def bench(fields,renewal,stream,jet,shape,index):
    ts,d = shape
    rng = np.random.default_rng(67219+index)
    x = rng.uniform([-4,-16,-2,-.125,-.125,-.125],[4,16,2,.125,.125,.125],(ts,d,6))
    u = rng.uniform([0.,0.,-.125,-.125],[1.,1.,.125,.125],(d,4))
    a,b = x[:,:,:3].copy(),u[:,:2].copy()
    old = legacy(fields,renewal,a,b,False)
    check(np.array_equal(old,legacy(fields,renewal,a,b,True)),'batched legacy changed')
    new = stream.window(a,b)/Q
    full = jet.window(x,u)
    check(np.array_equal(new,full[:,:,[0,1,4]]/Q),'jet state')
    reference = oracle(x,u)[:,:,[0,1,4]]
    differences = {k:float(np.max(abs(v-reference))) for k,v in [('legacy',old),('stream',new)]}
    check(max(differences.values()) < 1.e-4,'latency controls')
    tests = ['legacy','batched','stream','jet']
    samples = {k:[] for k in tests+['stream_native','jet_native']}
    for repeat in range(-3,REPEATS):
        for name in rng.permutation(tests):
            start = perf_counter_ns()
            if name in ('legacy','batched'):
                legacy(fields,renewal,a,b,name=='batched')
            else:
                kernel, xx, uu = (jet,x,u) if name == 'jet' else (stream,a,b)
                raw,ns = kernel._invoke(kernel._prepare(xx,uu))
                output = raw[:,:,:6 if name=='jet' else 3]/Q
                check(np.isfinite(output).all(),'finite')
            total = perf_counter_ns()-start
            if repeat >= 0:
                samples[name].append(total)
                if name in ('jet','stream'):
                    samples[name+'_native'].append(ns)
    return dict(time=ts, width=d, seed=67219+index, peak_abs=differences,
                timings={k:summary(v) for k,v in samples.items()})


def main():
    p = argparse.ArgumentParser()
    p.add_argument('second_frontend', type=Path)
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        stream = Clock(folder,args.second_frontend,False)
        jet = Clock(folder,args.second_frontend,True)
        start = perf_counter_ns()
        fields = Fields(folder)
        recurrence = NativeRenewal(folder)
        old_ns = perf_counter_ns()-start
        rows = [bench(fields,recurrence,stream,jet,shape,i) for i,shape in enumerate(SHAPES)]
    print(json.dumps(dict(legacy=fields.reports,legacy_state=recurrence.report,legacy_build_ns=old_ns,
                     new=[stream.build,jet.build],repeats=REPEATS,warmups=3,rows=rows,
                     python=platform.python_version(),numpy=np.__version__,
                     checker_sha256=sha256(Path(__file__).read_bytes()).hexdigest()),
                     indent=2,sort_keys=True,allow_nan=False))


if __name__ == '__main__':
    main()
