"""Single locked synthetic style holdout and counterexamples. No sample is read."""
from pathlib import Path
import os,sys,json,time,random,resource
from hashlib import sha256
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import av_cmn_dev as dev
import av_cmn_source as direct
import av_cmn_rule as acoustic
import av_cmn_observe as ctl
import av_cmn_plans as plans
import numpy as np
def digest(f):return sha256(f.read_bytes()).hexdigest()
def trial(root,elf):
    start=time.perf_counter();cpu=time.process_time()
    lock=HERE/'av_cmn_lock.json'
    spec=json.loads(lock.read_bytes())
    assert all(digest(HERE/f)==w for f,w in spec['pinned'].items())
    assert digest(root/'hia_q38.py')==spec['hia'] and digest(elf)==spec['elf']
    assert spec['external_probe']==ctl.ps.pins()
    # Deterministic pseudo-random draws, completely determined by the precommit.
    r=random.Random(int(digest(lock),16))
    delta=[(-24,-8,-70,-20,-19,-6),(7,29,15,95,7,21),
           (-16,17,10,75,-17,17),(-16,17,-65,0,-17,17)]*2
    styles=[];controls=[]
    for a,b,c,d,e,f in delta:
        base=142 if b<20 else 154
        styles.append((base+r.randint(a,b),1+r.randint(c,d)*.001,1+r.randint(e,f)*.01))
        controls.append((r.randint(33,67),r.randint(135,196)))
    assert len(set(styles))==len(styles)
    assert not set(styles).intersection(direct.source().STYLES)
    assert not set(controls).intersection(((48,162),(53,167),(61,181)))
    order=[(i,j)for i in range(len(styles))for j in range(10)];r.shuffle(order)
    res=dev.measure(root,elf,styles,controls,order)
    # The closed classifier has no general-purpose out-of-vocabulary guarantee.
    s=ctl.external.Synth()
    assert plans.verified(s)['version']==spec['espeak']
    bank=dev.bank(s,plans.VALID)
    bad=[]
    for pitch,speed in controls:
        for token in ('天','猫','书','山','水'):
            bad.append(('other',s.speak(token,plans.VALID,pitch,speed),s.rate))
    for i in range(8):
        rr=np.random.default_rng(r.getrandbits(64))
        bad.extend([('silence',np.zeros(6000,'<i2'),16000),
          ('white',np.clip(rr.normal(0,3200,6000),-32000,32000).astype('<i2'),16000),
          ('tone',np.rint(9500*np.sin(2*np.pi*(105+i*15)*np.arange(6000)/16000)).astype('<i2'),16000)])
    negative={}
    for group,x,fs in bad:
        data=negative.setdefault(group,{'n':0,'band':0,'reference':0,'agreement':0,'band_tone':0})
        data['n']+=1
        y=acoustic.classify(ctl.transfer(x,fs))
        if group=='silence':z=10
        else:z=ctl.gate(x,fs,bank)[0]
        data['band']+=int(y<10);data['reference']+=int(z<10)
        data['agreement']+=int(z<10 and z==y)
        data['band_tone']+=int(y<10 and ctl.old.pitch(x,fs)==ctl.old.WORDS[y][1])
    res.update(lock=digest(lock),styles=styles,external_controls=controls,negative=negative,
       total_s=time.perf_counter()-start,total_process_cpu_s=time.process_time()-cpu,
       total_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return res

if __name__=='__main__':
    print(json.dumps(trial(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
