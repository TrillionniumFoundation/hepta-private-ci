"""Separate precision follow-up, preserving each original binary64 failure."""
import json
import subprocess
import tempfile
import time
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits
from model import HERE,DEFAULT,Runner,Observer,initial,kernels
from study import stream,bar


def run():
    if np.finfo(np.longdouble).nmant<=np.finfo(np.float64).nmant:
        raise RuntimeError("Comparative extended precision unavailable on this host")
    orig=json.loads((HERE/'results.json').read_text())
    rows=[]
    with tempfile.TemporaryDirectory() as temp:
        geom=Observer();mats,der=kernels(geom,DEFAULT);init=initial(geom)
        runtimes={}
        for dtype,flag in [(np.float64,'double'),(np.longdouble,'long double')]:
            lib=Path(temp)/('kernel'+str(np.dtype(dtype).itemsize)+'.so')
            subprocess.run(['cc','-std=c11','-O3','-fPIC','-shared','-DHCSN_REAL='+flag,
                            str(HERE/'transport.c'),'-o',str(lib)],check=True)
            runtimes[dtype]=Runner(lib,dtype)
        for case in orig['cases']:
            if case['passes']:continue
            name=case['name'];dwell=int(name.split('_')[-1])
            symbols=stream(32768,dwell,name.startswith('irregular'))
            runs={}
            for dtype,prec in [(np.float64,'double'),(np.longdouble,'extended')]:
                runner=runtimes[dtype]
                args=[np.asarray(x,dtype=dtype) for x in [mats,der,init,bar(len(symbols))]]
                for mode in ['dense','jump']:
                    ts=[]
                    for _ in range(5):
                        start=time.perf_counter()
                        answer=runner.apply(symbols,*args,mode)
                        ts.append(1e3*(time.perf_counter()-start))
                    runs[(prec,mode)]=(answer,ts)
            ref=runs[('extended','dense')][0]
            def stats(key):
                (x,dx,dp),ts=runs[key]
                return dict(max_reward_abs=float(np.max(abs(x[13:]-ref[0][13:]))),
                      max_state_abs=float(np.max(abs(x[:13]-ref[0][:13]))),
                      max_initial_vjp_abs=float(np.max(abs(dx-ref[1]))),
                      max_parameter_vjp_abs=float(np.max(abs(dp-ref[2]))),
                      median_ms=float(np.median(ts)),trials_ms=ts)
            measured={prec+'_'+mode:stats((prec,mode)) for prec,mode in runs}
            rows.append(dict(name=name,original_double_failed=case['raw_state_and_sum_errors']['reward'],
                reference='extended dense with identical rounded input kernels',
                mantissa_bits=np.finfo(np.longdouble).nmant+1,
                results=measured,extended_ratio=(measured['extended_dense']['median_ms']
                                         /measured['extended_jump']['median_ms'])))
    return rows


if __name__=='__main__':
    with threadpool_limits(limits=1):
        rows=run()
    assert all(r['results']['extended_jump']['max_reward_abs']<1e-6 for r in rows)
    print(json.dumps(rows,indent=2))
