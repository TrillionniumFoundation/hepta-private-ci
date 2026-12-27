"""Independent CPU test with BLAS, strict C and a ten-output in-distribution digits control."""
from pathlib import Path
import sys,json,os,hashlib,ctypes,subprocess,time,platform,random,statistics,tempfile
import numpy as np
import integer as it,certified as cert,digits
ROOT=Path(__file__).resolve().parent
REGS=['1e-1','1e-2','1e-3','1e-4','1e-5','1e-6','1e-7','1e-8','0']
sha=lambda x:hashlib.sha256(x).hexdigest()
bits=lambda w:w.astype('<f8').tobytes().hex()
def compile_c(d):
    path=d/'solver.so'
    flags=['-std=c99','-O2','-fPIC','-shared','-ffp-contract=off','-fno-fast-math','-fno-associative-math','-frounding-math']
    subprocess.run(['gcc',*flags,str(ROOT/'solver.c'),'-lm','-o',str(path)],timeout=45,capture_output=True,check=True)
    lib=ctypes.CDLL(str(path))
    arr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    method=lib.solve
    method.argtypes=[ctypes.c_int,ctypes.c_int,arr,arr,arr];method.restype=ctypes.c_int
    def solve(H,b):
        n=len(H)
        assert H.shape==(n,n) and b.shape in ((n,),(n,10))
        out=np.empty(b.shape,dtype=np.float64)
        code=method(n,b.size//n,np.ascontiguousarray(H),np.ascontiguousarray(b),out)
        if code:raise ArithmeticError('strict C code %d'%code)
        return out
    version=subprocess.check_output(['gcc','-dumpfullversion']).decode().strip()
    return solve,dict(version=version,flags=flags,source_sha256=sha((ROOT/'solver.c').read_bytes()),library_sha256=sha(path.read_bytes()))
def timing(methods,reps=7):
    data={k:[] for k in methods}
    for f in methods.values():f()
    rng=random.Random(202612104379)
    for _ in range(reps):
        order=list(methods);rng.shuffle(order)
        for k in order:
            clock=time.perf_counter_ns();cpu=time.process_time_ns()
            w=methods[k]()
            data[k].append([time.perf_counter_ns()-clock,time.process_time_ns()-cpu])
            del w
    return {k:dict(ns=items,wall_ms=statistics.median(v[0] for v in items)*1e-6,
                 cpu_ms=statistics.median(v[1] for v in items)*1e-6) for k,items in data.items()}
def small(solvers):
    table=json.loads((ROOT/'MOMENTS.json').read_bytes())
    assert len(table)==16
    out={}
    for source in table:
        K=source['gram'];D=source['denominator']
        for reg in REGS:
            idx=source['group']+'/'+str(source['n'])+'/'+reg
            r=float(reg);M=it.system(K,D,r);H,b=it.rounded(K,D,r)
            exact=it.bareiss(M);it.check_solution(M,exact)
            row=dict(canonical=bits(exact[0]),wire=it.wire(K,D),methods={})
            for name,solve in solvers.items():
                prior=it.solve64
                try:
                    it.solve64=solve
                    w=solve(H,b)
                    residual=it.residual(M,D,w)
                    wf=w-solve(H,np.array([v/residual[1] for v in residual[0]]))
                    trace=[]
                    wc,step=cert.checked(K,D,r,trace=trace)
                    row['methods'][name]=dict(plain=bits(w),refined=bits(wf),checked=bits(wc),
                        correct=bits(wc)==row['canonical'],step=step,trace=trace)
                finally:it.solve64=prior
            out[idx]=row
    return out

def large(solvers,torch):
    X,Y,T,targets,digest=digits.load()
    results={}
    for tag in ['1e-2','1e-6']:
        r=float(tag)
        M,q,zero=digits.integer_system(X,Y,r)
        answer=digits.exact(M)
        digits.validate(M,answer)
        oracle=answer[0]
        data=dict(canonical=bits(oracle),det_bits=answer[2].bit_length(),null_columns=list(zero),
                  methods={},exact_score=digits.score(oracle,oracle,X,Y,T,targets,r))
        funcs={'bareiss':lambda:digits.exact(digits.integer_system(X,Y,r)[0])[0]}
        def register(name,value,extra):
            data['methods'][name]=dict(weights=bits(value),score=digits.score(value,oracle,X,Y,T,targets,r),**extra)
        for name,solve in solvers.items():
            plain=lambda f=solve:f(*digits.float_system(X,Y,r))
            check=lambda f=solve:digits.shortcut(X,Y,r,proposer=f)[0]
            funcs['direct_'+name]=plain
            funcs['certified_'+name]=check
            register('direct_'+name,plain(),{})
            trace=[]
            w,step=digits.shortcut(X,Y,r,trace=trace,proposer=solve)
            register('certified_'+name,w,dict(trace=trace,step=step,correct=bits(w)==bits(oracle)))
        for name,backend in [('pcg_system',None),('pcg_autograd',torch)]:
            if name=='pcg_autograd' and torch is None:continue
            f=lambda b=backend:digits.pcg(X,Y,r,b)
            value,log=f()
            register(name,value,log)
            funcs[name]=f
        # Grid-level clock measurements include normal-equation assembly from fixed features.
        data['timing']=timing(funcs,5)
        results[tag]=data
    return dict(digest=digest,fits=results)
def main():
    start=time.monotonic()
    import sklearn
    try:
        from threadpoolctl import threadpool_info
    except ImportError:threadpool_info=lambda:[]
    backends={'numpy':np.linalg.solve}
    try:
        import torch
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
        def torch_solve(H,b):return torch.linalg.solve(torch.from_numpy(H),torch.from_numpy(b)).numpy()
        backends['torch']=torch_solve
    except ImportError:torch=None
    metadata=dict(python=platform.python_version(),numpy=np.__version__,arch=platform.machine(),
       sklearn=sklearn.__version__,torch=str(torch.__version__) if torch else None,
       mkl=bool(torch.backends.mkl.is_available()) if torch else None,
       pools=[{k:v for k,v in p.items() if k in ['internal_api','num_threads','version','architecture','threading_layer']}
              for p in threadpool_info()])
    with tempfile.TemporaryDirectory() as d:
        try:backends['strict_c'],metadata['gcc']=compile_c(Path(d))
        except (subprocess.SubprocessError,OSError) as e:metadata['gcc']=dict(error=type(e).__name__)
        report=dict(meta=metadata,small=small(backends),large=large(backends,torch),
            files={name:sha((ROOT/name).read_bytes()) for name in ['MOMENTS.json','integer.py','certified.py','solver.c','digits.py','trial.py']})
    report['duration_seconds']=time.monotonic()-start
    import lzma
    body=lzma.compress((json.dumps(report,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode(),preset=3)
    with Path(sys.argv[1]).open('xb') as f:f.write(body)
    print(json.dumps(dict(sha256=sha(body),size=len(body),duration=report['duration_seconds'],solvers=list(backends))))
if __name__=='__main__':main()
