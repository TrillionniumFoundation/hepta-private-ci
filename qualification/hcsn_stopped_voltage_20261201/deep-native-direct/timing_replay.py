"""Seven paired counterbalanced timing replications on one CPU, independent of primary method order."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import hashlib,json,random,statistics,time
from pathlib import Path
import numpy as np
from study import S,graph,fit_bp,fit_direct,STARTS


def main():
    root=Path(__file__).resolve().parent;primary=json.loads((root/'results.json').read_bytes());cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
    out={};order=random.Random(20261201);jobs=[(key,it) for it in range(7) for key in primary['rows']];order.shuffle(jobs)
    for key,it in jobs:
        row=primary['rows'][key];s,n=row['seed'],row['repeats'];theta=row['unknown_truth_for_evaluation_only'];q=np.exp(graph(theta,S));y=np.random.default_rng(np.random.SeedSequence([s,n])).binomial(n,q);assert hashlib.sha256(y.astype('<i8').tobytes()).hexdigest()==row['train_count_sha256']
        choices=['direct','likelihood_bp'];order.shuffle(choices);item={'order':choices}
        for m in choices:
            t=time.perf_counter();v,_=fit_direct(S,y,n) if m=='direct' else fit_bp(S,y,n,STARTS)
            delta=time.perf_counter()-t;prior=row['methods'][m]['parameters'];error=np.max(abs(np.exp(graph(v,S))-np.exp(graph(prior,S))));assert error<1e-9
            item[m]=delta
        out.setdefault(key,[]).append(item)
    report=dict(cpu=cpu,ordered_measurements=out)
    for n in (32,2048):
        z=[r for k,rs in out.items() if k.endswith('/'+str(n)) for r in rs]
        report[str(n)]={m:statistics.median(r[m] for r in z) for m in ('direct','likelihood_bp')}
        report[str(n)]['median_paired_direct_over_bp']=statistics.median(r['direct']/r['likelihood_bp'] for r in z)
    (root/'timing_replay.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='ordered_measurements'})
if __name__=='__main__':main()
