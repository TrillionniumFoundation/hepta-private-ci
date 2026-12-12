"""Local CPU paired method timing. Fixed synthetic source, single BLAS worker, no network or jobs."""
from source import *
import integer as it
import numpy as np
import random,time,platform,gc
REGIMES=[('native-one',264,'1e-2',10),('poly-one',264,'1e-2',13),('poly-one',200,'1e-3',10),
         ('poly-one',264,'1e-8',10),('native-all',200,'0',12)]
def clock(work):
    # Calibration anchors each block near 3 ms, then use a deterministic shuffled order.
    def run(fn,loops):
        wall=time.perf_counter_ns()
        cpu=time.process_time_ns()
        for _ in range(loops):fn()
        return [time.perf_counter_ns()-wall,time.process_time_ns()-cpu]
    stats={}
    rng=random.Random(202612104379)
    for name,fn in work.items():
        for i in range(4):fn()
        loops=max(1,min(1000,int(6*3000000/run(fn,6)[0])))
        stats[name]=dict(loops=loops,blocks=[])
    for _ in range(13):
        order=list(work)
        rng.shuffle(order)
        for name in order:stats[name]['blocks'].append(run(work[name],stats[name]['loops']))
    for name,v in stats.items():
        for index,label in [(0,'wall_us'),(1,'cpu_us')]:
            times=sorted(pair[index]/v['loops']/1000 for pair in v['blocks'])
            v[label]=dict(median=times[6],q1=times[3],q3=times[9])
    return stats
def main():
    m,t,z,data,groups,budget=load()
    expected=read(ROOT/'RESULTS.json.xz')['records']
    runs=[]
    for name,n,reg,k in REGIMES:
        scope='full' if n==264 else 'held'
        x=z[name]['features']
        y=data[:,3]
        r=float(reg)
        K,D,rows=it.moments(x,y,n)
        geom=it.geometry(K,D,rows,n)
        upstream=budget(name,n,reg,scope)
        M=it.system(K,D,r)
        H,b=it.rounded(K,D,r)
        def float_head():
            return it.solve64(*it.rounded(K,D,r))
        def refined():
            A,v=it.rounded(K,D,r)
            w=it.solve64(A,v)
            return it.refine(A,w,it.residual(it.system(K,D,r),D,w))
        def exact():
            return it.bareiss(it.system(K,D,r))
        def end_to_end(kind):
            K0,D0,rows0=it.moments(x,y,n)
            if kind=='float':w=it.solve64(*it.rounded(K0,D0,r))
            elif kind=='integer':w=it.bareiss(it.system(K0,D0,r))[0]
            elif kind=='refine':
                A,v=it.rounded(K0,D0,r)
                w=it.solve64(A,v)
                w=it.refine(A,w,it.residual(it.system(K0,D0,r),D0,w))
            elif kind=='adaptive':
                g=it.geometry(K0,D0,rows0,n)
                return it.ultimate(K0,D0,g,rows0,x,r,upstream,k)
            else:raise ValueError(kind)
            return it.predict(x,w)
        def raw_fp64():
            # Separate control. Float reduction here has no dyadic merge guarantee.
            f=np.concatenate((x[:n],np.ones((n,1))),axis=1)
            A=f.T@f
            A.flat[:63:9]+=r
            return it.predict(x,np.linalg.solve(A,f.T@y[:n]))
        def adaptive():
            return it.ultimate(K,D,geom,rows,x,r,upstream,k)
        def verified_integer():
            outcome=exact()
            it.check_solution(M,outcome)
            return outcome[0]
        route,values=adaptive()
        choice=expected[name+'/'+str(n)+'/'+reg]['routes'][str(k)]
        w=exact()[0]
        assert route==choice and values is not None
        assert np.array_equal(end_to_end('integer'),it.predict(x,w))
        assert np.array_equal(end_to_end('adaptive')[1],values)
        methods=dict(raw_float_reduce_and_predict=raw_fp64,exact_moments=lambda:it.moments(x,y,n),
            geometry=lambda:it.geometry(K,D,rows,n),float_only_linear_solve=lambda:it.solve64(H,b),
            integer_only_linear_solve=lambda:it.bareiss(M),head_float=float_head,head_refine=refined,
            head_integer=exact,head_checked_integer=verified_integer,
            predict_ordered=lambda:it.predict(x,w),predict_dot_once=lambda:it.dot_once(rows,D,w),
            adaptive_head_and_predict_prepared=adaptive,
            dyadic_total_float=lambda:end_to_end('float'),dyadic_total_refine=lambda:end_to_end('refine'),
            dyadic_total_integer=lambda:end_to_end('integer'),dyadic_total_adaptive=lambda:end_to_end('adaptive'))
        gc.collect();gc.disable()
        try:cost=clock(methods)
        finally:gc.enable()
        runs.append(dict(group=name,train=n,reg=reg,digits=k,route=route,timing=cost))
        print(name,n,reg,k,route,{name:round(e['wall_us']['median'],2) for name,e in cost.items()},flush=True)
    result=dict(python=platform.python_version(),numpy=np.__version__,arch=platform.machine(),platform=platform.system(),
        blocks=13,assumed_workers=1,seed=202612104379,trace_sha256=m['trace_sha256'],runs=runs)
    if '--save-timing' in sys.argv:store('TIMING.json',result)
if __name__=='__main__':main()
