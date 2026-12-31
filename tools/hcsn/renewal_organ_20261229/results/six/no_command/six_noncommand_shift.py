"""Second panel declared after the initial 336. No gate, threshold or decoder changes."""
import json,sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from six_noncommand_run import check,models,sha,decode,gates
import six_nonspeech as synth
import six_front as g
SCOPE=('fresh_bells','fresh_reed','chime_shaker','lead_shaker')
COUNT=128


def mix(kind,i):
    # Existing seeds for k 0..15 are never used here. Offsets below 1000.
    if kind=='fresh_bells':return synth.clip('bells',100+i)
    if kind=='fresh_reed':return synth.clip('reed',100+i)
    if kind=='chime_shaker':
        a,b=synth.clip('bells',300+i),synth.clip('bands',300+i)
    elif kind=='lead_shaker':
        a,b=synth.clip('melody',500+i),synth.clip('scatter',500+i)
    else:raise ValueError(kind)
    n=min(len(a),len(b))
    amp=(.035,.075,.16,.32,.65,1.,1.5,2.)[i%8]
    return synth.normalized(synth.normalized(a[:n],1)+synth.normalized(b[:n],amp),.55)


def assess(kind,kid,w):
    from six_wave import analysis
    counts=Counter()
    for start in range(0,COUNT,16):
        xs=[mix(kind,i)for i in range(start,start+16)]
        fs=[analysis(x)for x in xs]
        q=[g.accept_frames(f)for f in fs]
        p=[gates(g.wave_report(x,f=f))for x,f in zip(xs,fs)]
        check(all(np.array_equal(f,g._features(x))for f,x in zip(fs,xs)),'front drift')
        out,score=decode(fs,kid,w)
        for i,(h,d)in enumerate(zip(out['hdiff4'],out['duration'])):
            counts.update(n=1,hdiff4=int(g.agreement(h,h)),duration=int(g.agreement(d,d)),q9=int(q[i]),wave=int(p[i]))
            for full in (False,True):
                suffix='6'if full else'4'
                accepted=g.agreement(h,d,full=full)
                counts['same_'+suffix]+=int(accepted)
                counts['q9_'+suffix]+=int(accepted and q[i])
                counts['wave_'+suffix]+=int(accepted and p[i])
                check((accepted and q[i])==g.allow_frames(fs[i],h,d,full=full),'direct q9')
                if accepted:
                    check((accepted and p[i])==g.allow_wave(xs[i],h,d,full=full),'direct waveform')
    print(kind,dict(counts),flush=True)
    return dict(counts)


def run(src):
    kid,w,child=models(src)
    # Keep only the HCSN and independent duration head for this supplementary comparison.
    del w['ediff4'],w['hdiff0']
    rec={k:assess(k,kid,w)for k in SCOPE}
    c=Counter()
    for r in rec.values():c.update(r)
    return dict(first_result=sha((ROOT/'noncommand.json').read_bytes()),code=sha(Path(__file__).read_bytes()),
                child=child,counts=dict(c),by_kind=rec)


if __name__=='__main__':
    r=run(Path(sys.argv[1]).resolve())
    b=(json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    path=ROOT/'noncommand_shift.json'
    if '--check'in sys.argv:check(b==path.read_bytes(),'second replay')
    else:
        with path.open('xb')as f:f.write(b)
    print(r['counts'],len(b),sha(b),flush=True)
