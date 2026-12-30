"""Additional paired robustness diagnostic, separately locked.
No external ASR or reference templates. No attack optimization, microphone,
real clips, filtering to successes or changed thresholds.
"""
from pathlib import Path
from hashlib import sha256
import os,sys,json,time
for n in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[n]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_digits_guard as gate
import av_cmn_observe as ctl
import av_cmn_source as gen
import av_cmn_plans as plans
import numpy as np

# Separate synthetic phonetic controls, no overlap with the main novelty list.
OTHER='茶床林铁布纸耳门鞋墙'
def run(root,elf):
    start=time.perf_counter()
    anchor=sha256((ROOT/'av_digits_lock.json').read_bytes()).hexdigest()
    seed=sha256((Path(__file__).read_bytes()+anchor.encode())).hexdigest()
    rng=np.random.default_rng(int(seed,16))
    h=ctl.hia(root,elf)
    s=ctl.external.Synth();plans.verified(s)
    outsider=plans.plans(s,plans.VALID,OTHER)
    if not set(outsider).isdisjoint(plans.EXPECTED):raise ValueError('exact overlap')
    styles=[(129,1.03,.91),(153,.98,1.04),(167,1.057,.975)]
    v=gen.source(styles)
    out={}
    for mode in ('edited','control','outside'):
        table=np.zeros((4,4,3),int)
        for i,(pitch,speed) in enumerate(((43,164),(58,150),(55,174))):
            for d,token in enumerate(OTHER if mode=='outside' else plans.LETTERS):
                x=gen.samples(v,h,d,i,False,True)if mode=='edited'else ctl.transfer(s.speak(token,plans.VALID,pitch,speed),s.rate)
                std=np.sqrt(np.mean(x.astype(float)**2))
                noise=rng.standard_normal(len(x));noise*=std/np.sqrt(np.mean(noise**2))
                # SNR is referenced to full isolated PCM before integer rounding.
                for row,z in enumerate((x,.10*x,x+.1*noise,x+.316227766*noise)):
                    pcm=np.clip(np.rint(z),-32767,32767).astype('<i2')
                    for j,result in enumerate(gate.guard(h,pcm)):
                        status=2 if result==10 else 0 if mode!='outside' and result==d else 1
                        table[row,j,status]+=1
        assert (table.sum(axis=2)==30).all()
        out[mode]=table.tolist()
    return dict(anchor=anchor,seed=seed,arms=out,q38=h.calls,wall_seconds=time.perf_counter()-start,
       rows=['clean','gain_0.10','snr20','snr10'],readers=['band','tone','shape','strict'],
       cells=['correct','wrong','rejected'],outside_plans=outsider)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
