"""Mandarin digit diagnostics. Generator, independent probes and TTS are separate.
The first two styles are labeled synthetic development, never a held-out test.
"""
import os,sys
from pathlib import Path
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):os.environ[k]="1"
sys.path.insert(0,str(Path(__file__).resolve().parent))
import av_cmn_source as gen
import av_cmn_observe as ctl
import av_cmn_plans as linguist
import av_cmn_rule as rule
from hashlib import sha256
import sys, time, resource
import numpy as np
from pathlib import Path

def summarize(rows,bank):
    data=ctl.evaluate(rows,bank)
    labels=[];votes=[];both=[];joint=[];gated=[];tones=[]
    ledger=sha256()
    for target,x,fs in rows:
        ledger.update(x.tobytes())
        digit,nearest,score,gap=ctl.gate(x,fs,bank)
        y=rule.classify(ctl.transfer(x,fs))
        tone=ctl.old.pitch(x,fs)
        labels.append(target);votes.append(y)
        both.append(y if nearest==y else 10)
        gated.append(y if digit==y else 10)
        joint.append(y if y<10 and tone==ctl.old.WORDS[y][1]else 10)
        tones.append(tone)
    for k,v in [('band',votes),('band_nearest',both),('band_pass',gated),('band_tone',joint)]:
        data[k]=ctl.count(labels,v)
    data['pcm_ledger']=ledger.hexdigest()
    return data

def bank(s,voice):
    return np.stack([ctl.old.observer(s.speak(ch,voice,48,162),s.rate)for ch in linguist.LETTERS])

def measure(path,elf,styles,controls,order):
    t=time.perf_counter();cpu=time.process_time()
    assert len(styles)==len(controls)and sorted(order)==[(i,j)for i in range(len(styles))for j in range(10)]
    h=ctl.hia(path,elf)
    s=ctl.external.Synth()
    evidence=linguist.verified(s)
    broken=bank(s,'cmn')
    corrected=bank(s,linguist.VALID)
    old=ctl.parent(styles)
    new=gen.source(styles)
    results={};calls={};cost={};parents=[]
    for arm in ('parent','edited','flat_edited','rollback','external_cmn','external_verified'):
        before=h.calls;start=time.perf_counter()
        rows=[]
        for index,(k,d) in enumerate(order):
            if arm.startswith('external'):
                voice='cmn' if arm=='external_cmn' else linguist.VALID
                fs=s.rate
                x=s.speak(linguist.LETTERS[d],voice,*controls[k])
            else:
                fs=16000
                if arm=='parent':
                    x=ctl.old.samples(old,h,d,k)
                    parents.append(x)
                else:
                    x=gen.samples(new,h,d,k,arm=='flat_edited',arm!='rollback')
                    if arm=='rollback' or (d not in gen.EDIT and arm=='edited'):
                        if not np.array_equal(x,parents[index]):raise ArithmeticError('rollback or collateral')
                    elif arm=='edited' and np.array_equal(x,parents[index]):raise ArithmeticError('edit missing')
            rows.append((d,x,fs))
        cost[arm]=time.perf_counter()-start
        calls[arm]=h.calls-before
        if arm=='rollback':continue
        results[arm]=summarize(rows,corrected)
        labels=[d for d,x,fs in rows]
        z=[ctl.gate(x,fs,broken)for d,x,fs in rows]
        results[arm]['original_gate']=ctl.count(labels,[m[0]for m in z])
        results[arm]['original_nearest']=ctl.count(labels,[m[1]for m in z])
    ex=results['external_verified']
    return dict(plans=evidence,arms=results,exact_rollback=len(parents),unchanged=(10-len(gen.EDIT))*len(styles),
         valid_ps_transfer_control=10*ex['ps']['correct']>=7*len(order),
         valid_band_transfer_control=10*ex['band']['correct']>=8*len(order),
         q38=calls,synthesis_seconds=cost,elapsed_s=time.perf_counter()-t,process_cpu_s=time.process_time()-cpu,
         maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         hashes={Path(x).name:sha256(Path(x).read_bytes()).hexdigest()for x in
          (__file__,gen.__file__,ctl.__file__,ctl.old.__file__,ctl.ps.__file__,rule.__file__,linguist.__file__)})

if __name__=='__main__':
    import json
    styles=gen.source().STYLES[:2]
    controls=[(53,167),(61,181)]
    order=[(k,j)for k in range(2)for j in range(10)]
    print(json.dumps(measure(Path(sys.argv[1]),Path(sys.argv[2]),styles,controls,order),sort_keys=True,indent=2))
