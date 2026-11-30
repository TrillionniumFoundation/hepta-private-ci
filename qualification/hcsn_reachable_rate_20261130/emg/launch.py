"""Fit workers from the sealed upstream data, score when all have completed."""
from pathlib import Path
import os,subprocess,sys,time,json
from concurrent.futures import ThreadPoolExecutor
here=Path(__file__).resolve().parent
base=Path(sys.argv[1]).resolve();data=base/'data';out=base/'fits'
base.mkdir(exist_ok=True,parents=True)
archive=Path(sys.argv[2]).resolve();start=time.perf_counter()
def run(tag,args):
    t=time.perf_counter()
    with (base/(tag+'.log')).open('w') as target:
        subprocess.run([sys.executable,*map(str,args)],stdout=target,stderr=subprocess.STDOUT,check=True)
    return time.perf_counter()-t
with ThreadPoolExecutor(max_workers=3) as pool:
    stages={split:pool.submit(run,'prepare_'+split,[here/'prepare_emg.py',split,archive,data]) for split in ('fit','dev')}
    prep={k:v.result() for k,v in stages.items()}
    runs={seed:pool.submit(run,'fit_'+str(seed),[here/'run_emg.py','fit','--data',data,'--out',out,'--seed',seed]) for seed in (71,137,263)}
    fit={s:v.result() for s,v in runs.items()}
score=run('score',[here/'run_emg.py','score','--data',data,'--out',out,'--archive',archive])
(base/'clock.json').write_text(json.dumps({'parallel_prepare_worker_wall_s':prep,'parallel_fit_worker_wall_s':fit,
                                          'score_process_wall_s':score,'campaign_wall_s':time.perf_counter()-start},indent=2)+'\n')
