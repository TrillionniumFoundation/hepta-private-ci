"""Zero-backprop two-byte compiler, cold train/dev phase; no test partition is opened."""
import argparse
import os
from pathlib import Path
from time import perf_counter
START=perf_counter()
import gzip
import hashlib
import json
import math
import resource
import shutil
import numpy as np
import torch
from codec import compile_model,numerical_test,ROOT
from stats import BUDGETS,TAUS,collect,fit_candidate,partition,panel,per_block,summaries,read,sha
from codec import native_metric as forward_metric


def save(path,obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n');tmp.replace(path)


def run(data,targets):
    loc=ROOT/'working'/str(targets);loc.mkdir(parents=True,exist_ok=True)
    origin=perf_counter();train=partition(data,'train');dev=partition(data,'validation');vp=panel(dev)
    read_s=perf_counter()-origin
    tic=perf_counter();counts,idx_hash,draws=collect(train,targets);scan_s=perf_counter()-tic
    b=perf_counter();arc=summaries(counts);summary_s=perf_counter()-b
    candidates=[];best=math.inf;hold=None;selected=None
    tic=perf_counter()
    for kind in ('frequency','information'):
        for tau in TAUS:
            ref=fit_candidate(counts,arc,kind,tau);loss=float(per_block(vp,ref=ref).mean())
            candidates.append(dict(selector=kind,tau=tau,validation_bpb=loss))
            if loss<best:
                best=loss;hold=ref;selected=(kind,tau)
    train_dev_method_s=perf_counter()-tic
    tic=perf_counter();baret={int(t):float(per_block(vp,archive=arc,counts=counts,tau=t,kind='trigram').mean()) for t in TAUS}
    best_t=min(baret,key=baret.get)
    baseline_choice_s=perf_counter()-tic
    tables=read(ROOT.parent/'tables.json')
    stat=loc/'stats.npz';np.savez_compressed(stat,counts=counts)
    refpath=loc/'selected-ref.npz';np.savez_compressed(refpath,**hold)
    min_count=int(arc['pair_counts'].ravel()[hold['pair_ids']].min())
    max_count=int(arc['pair_counts'].ravel()[hold['pair_ids']].max())
    del counts,arc,train,dev
    import gc
    gc.collect()
    models={};comp={};full_ready=None;validation=None
    for which in ('full','off','ordinary'):
        t=perf_counter();m,geometry=compile_model(hold,tables,which);construction=perf_counter()-t
        t=perf_counter();native=forward_metric(m,vp)['bpb'];native_validation_s=perf_counter()-t
        assert abs(native-best)<3e-4,(which,native,best)
        f=loc/f'{which}.pt'
        t=perf_counter();torch.save(m.state_dict(),f);save_s=perf_counter()-t
        if which=='full':
            tick=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19])
            scale=os.sysconf('SC_CLK_TCK')
            import time
            full_ready=time.clock_gettime(time.CLOCK_BOOTTIME)-tick/scale
        t=perf_counter();verification=numerical_test(m,hold);verify_s=perf_counter()-t
        assert sum(p.numel() for p in m.parameters())==9897792
        models[which]=dict(geometry=geometry,cpu_analytic_write_s=construction,native_dev_score_s=native_validation_s,
                           validation_native_bpb=native,save_native_s=save_s,verification_s=verify_s,verification=verification,
                           bytes=f.stat().st_size,sha256=sha(f),nonzero=sum(int(torch.count_nonzero(p)) for p in m.parameters()))
        del m
        dest=loc/f'{which}.pt.gz';t=perf_counter()
        with f.open('rb') as src,dest.open('wb') as dst:
            with gzip.GzipFile(fileobj=dst,mode='wb',filename='',mtime=0,compresslevel=6) as writer:
                shutil.copyfileobj(src,writer,1<<20)
        with gzip.open(dest,'rb') as compressed:
            h=hashlib.sha256()
            for block in iter(lambda:compressed.read(1<<20),b''):h.update(block)
        assert h.hexdigest()==models[which]['sha256']
        comp[which]=dict(sha=sha(dest),bytes=dest.stat().st_size,seconds=perf_counter()-t)
        f.unlink()  # The exact native bytes were verified after lossless compression.
    source={k:sha(ROOT/k) for k in ('PROTOCOL.md','codec.py','stats.py','train.py')}
    import time
    tick=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19])
    out=dict(targets=targets,batches_drawn=draws,last_batch_used=(targets-1)%(32*21)+1,training_ids_sha=idx_hash,
             official_source=read(ROOT.parent/'manifest.json')['partitions'],registered_source_sha=source,
             upstream_sha={p.name:sha(p) for p in (ROOT.parent/'study.py',ROOT.parent/'tables.json',ROOT.parent/'direct/compiler.py')},
             validation_candidates=candidates,selected=dict(selector=selected[0],tau=selected[1],validation_bpb=best),
             bare_validation_candidates=baret,bare_selected_tau=best_t,
             read_train_and_validation_s=read_s,counts_s=scan_s,summarize_counts_s=summary_s,choose_write_model_s=train_dev_method_s,
             choose_bare_trigram_s=baseline_choice_s,full_cold_through_selected_native_save_s=full_ready,
             all_variants_verify_compress_cold_s=time.clock_gettime(time.CLOCK_BOOTTIME)-tick/os.sysconf('SC_CLK_TCK'),
             statistics_sha256=sha(stat),sparse_ref_sha256=sha(refpath),models=models,compressed=comp,backward_calls=0,
             parameters=9897792,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             affinity=sorted(os.sched_getaffinity(0)),genuinely_conditioned_contexts=len(hold['pair_ids']),
             selected_pair_count_min=min_count,
             selected_pair_count_max=max_count)
    save(loc/'seal.json',out);print(targets,selected,best,baret[best_t],full_ready,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('data',type=Path);p.add_argument('targets',type=int,choices=BUDGETS);a=p.parse_args()
    cpu=os.sched_getaffinity(0);os.sched_setaffinity(0,{max(cpu)})
    torch.set_num_threads(1);torch.manual_seed(38071);run(a.data,a.targets)
