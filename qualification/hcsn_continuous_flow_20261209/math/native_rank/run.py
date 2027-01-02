"""Frozen native comparison. Only the C kernel measures elapsed time."""
import argparse, ctypes as c, hashlib, itertools, json, math, os, platform, statistics
import subprocess, sys, tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
PINS = {
    'geometry_review/audit.py': 'fdca84564faca7536cd2cb16702f790f35903d9855bd602938b3dd84e5ae7d94',
    'geometry_review/RESULT.json': 'cba09f74e49c899a2491e01cf4759971a5620f586fb6246a05132fdd0fd9f658',
}
METHODS = ('NEWTON8','GUARDED','MIDPOINT')
FLAGS = ['gcc','-std=c11','-O3','-fno-fast-math','-ffp-contract=off','-fPIC','-shared','-Wall','-Werror']
REPS = 4
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def require(ok, tag):
    if not ok:
        raise ValueError(tag)

def prepare(folder):
    from geometry_review import audit
    review = audit.load('geometry_review/RESULT.json')
    require(review['passed'], 'review')
    claim = audit.load('label_geometry/RESULT.json')
    x,y,split = audit.raw_data(folder)
    fit = split == 0
    codes, _ = audit.class_codes(x,y,fit)
    ref = audit.Reference()
    common = (np.ascontiguousarray(ref.X[codes]), np.ascontiguousarray(ref.E[codes]))
    data = {}
    with np.load(ROOT/'label_geometry/geometry.npz', allow_pickle=False) as ar:
        require(np.array_equal(codes,ar['codes']), 'codes')
        for name, features in audit.dictionaries(x,fit,claim['centers']):
            tag = name+'_DYNAMIC'
            moments = features[fit].astype(np.longdouble)
            mean,sd = [op(moments,axis=0).astype(float) for op in (np.mean,np.std)]
            X = np.column_stack([(features-mean)/sd,np.ones(len(x))])
            a = np.ascontiguousarray(np.einsum('ij,jk->ik',X,ar['W_'+tag],optimize=False))
            u = ar['u_'+tag]
            require(np.all(u == u[:,:1]) and np.all(u[:,0] == [1/16,7/16]), 'gains')
            tau = np.ascontiguousarray(u[:,0]@ref.d)
            require(np.min(np.diff(tau)) > 0 and ref.info['table_error_cap']*np.ptp(ref.H) < 1e-8, 'table')
            params = np.array([ref.boundary,ref.D,ref.decay,ref.reset-ref.lo,ref.width,
                               ref.ae*u[0,0],ref.an*u[1,0],math.exp(-.005)])
            data[name] = ((a,*common,params,tau), ar['v_'+tag], review['models'][tag]['comparison']['splits'])
    return data, split

def library(directory):
    path = str(Path(directory)/'rank.so')
    subprocess.run([*FLAGS,str(HERE/'rank.c'),'-o',path,'-lm'],check=True)
    so=c.CDLL(path)
    D = np.ctypeslib.ndpointer(np.float64,flags='C_CONTIGUOUS')
    B = np.ctypeslib.ndpointer(np.uint8,flags='C_CONTIGUOUS')
    S = np.ctypeslib.ndpointer(np.uint64,flags='C_CONTIGUOUS')
    so.block.restype=c.c_uint64
    so.block.argtypes=[c.c_int]*3+[D]*5+[B,S]
    so.check.restype=None
    so.check.argtypes=[c.c_int]+[D]*6
    return so

def execute(so,data,split,report):
    n = len(split)
    out, stats = np.empty(n,dtype=np.uint8),np.empty(2,dtype=np.uint64)
    expected, checks, records = {},{},[]
    for name,(arrays,saved,prior) in data.items():
        p,r = np.empty_like(arrays[0]),np.empty_like(arrays[0])
        so.check(n,*arrays[:4],p,r)
        scores = float(abs(saved-p).max())
        residual = float(abs(r).max())
        require(scores < 1e-9 and residual < 1e-9, 'Newton convergence')
        target = np.argmax(saved,axis=1)
        row = dict(max_abs_v=scores,max_cost_residual=residual)
        for k,method in enumerate(METHODS):
            so.block(k,n,1,*arrays,out,stats)
            diff = np.flatnonzero(target!=out)
            old = sorted(case['row'] for part in prior.values() for case in part['midpoint_top1_cases'])
            require(diff.tolist() == (old if k == 2 else []), (name,method,diff.tolist()))
            row[method] = dict(mismatches=len(diff), differences=[
                dict(row=int(i),split=int(split[i]),saved=int(target[i]),pred=int(out[i])) for i in diff],
                fallback=int(stats[0]),lookups=int(stats[1]))
            expected[name,k] = out.copy()
        checks[name] = row
    arrays = next(iter(data.values()))[0]
    tie = (np.zeros(10),np.full(10,arrays[1][0,0]),np.full(10,arrays[2][0,0]),*arrays[3:])
    so.block(1,1,1,*tie,out,stats)
    require(out[0] == 0 and stats[0] == 1,'tie fallback')
    report.update(verification=checks, synthetic_tie_fallback=True)
    def block(name,k,reps):
        elapsed = so.block(k,n,reps,*data[name][0],out,stats)
        require(np.array_equal(out,expected[name,k]), 'timed outputs')
        m=checks[name][METHODS[k]]
        require(stats.tolist() == [reps*m['fallback'],reps*m['lookups']], 'branch counts')
        return elapsed
    names=list(data)
    for name in names:
        for k in range(3):
            block(name,k,1)
    for i,perm in enumerate(itertools.permutations(range(3))):
        start = i%len(names)
        round_data = {}
        for name in names[start:]+names[:start]:
            round_data[name] = {METHODS[k]:block(name,k,REPS) for k in perm}
        records.append(round_data)
    report.update(rounds_ns=records,passes=REPS,rows_per_model=n,summaries={})
    def summary(seq):
        return dict(median=statistics.median(seq),min=min(seq),max=max(seq))
    for name in names+['pooled']:
        models = names if name=='pooled' else [name]
        wall = np.array([[sum(rd[m][method] for m in models) for method in METHODS]
                         for rd in records],dtype=float)/(n*REPS*len(models))
        report['summaries'][name]=dict(ns_per_row={method:summary(wall[:,k].tolist()) for k,method in enumerate(METHODS)},
                                       paired_newton_over_guarded=summary((wall[:,0]/wall[:,1]).tolist()),
                                       paired_guarded_over_midpoint=summary((wall[:,1]/wall[:,2]).tolist()))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('data',type=Path)
    parser.add_argument('--manifest',required=True)
    parser.add_argument('--out',type=Path,default=HERE/'RESULT.json')
    args=parser.parse_args()
    for p,pin in PINS.items():
        require(digest(ROOT/p)==pin,p)
    manifest=HERE/'SOURCE_MANIFEST.json'
    require(digest(manifest)==args.manifest,'manifest')
    for f,pin in json.loads(manifest.read_text()).items():
        require(digest(HERE/f)==pin,f)
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        require(os.getenv(key)=='1',key)
    cpu=max(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpu})
    report=dict(schema='hepta.native.rank.v1',pins=PINS,source=args.manifest,flags=FLAGS,cpu=cpu,
                cpu_model=next(line.split(':')[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                               if line.startswith('model name')),
                compiler=subprocess.check_output(['gcc','--version'],text=True).splitlines()[0],
                python=platform.python_version(),numpy=np.__version__)
    with args.out.open('x') as fp:
        try:
            data,split=prepare(args.data)
            with tempfile.TemporaryDirectory(dir=HERE) as tmp:
                execute(library(tmp),data,split,report)
            report['passed']=True
            print(report['verification'],report['summaries']['pooled'])
        except Exception as exc:
            report.update(passed=False,exception=str(exc))
            raise
        finally:
            json.dump(report,fp,indent=2,allow_nan=False)
            fp.write('\n')
if __name__=='__main__':
    main()
