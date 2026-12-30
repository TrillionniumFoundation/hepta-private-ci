"""Post-freeze numerical replay only. No new fit, model choice or task evaluation."""
import json
from pathlib import Path
import sys
import numpy as np
import transfer as t


def run(folder,pins_file):
    pin_bytes=pins_file.read_bytes()
    t.check(t.sha(pin_bytes)==t.v1.PINS)
    pins={n:(size,tag) for n,size,tag in json.loads(pin_bytes)['records']}
    lock,w=t.load(t.HERE)
    results=(t.HERE/'RESULTS.json').read_bytes()
    frozen=json.loads(results)
    t.check(frozen['lock_sha256']==t.sha((t.HERE/'LOCK.json').read_bytes()))
    rows={}
    for s in t.GROUPS:
        x,lengths=t.read_new(folder,pins,s)
        r=frozen['groups'][s]
        t.check(t.sha(x.astype('<f4').tobytes())==r['pcm_sha256'])
        t.check(t.sha(lengths.astype('<i4').tobytes())==r['lengths_sha256'])
        d=t.v1.drives(x,lengths)
        ordinary=t.logits(x,lengths)
        t.check(t.sha(ordinary.argmax(1).astype('u1').tobytes())==r['results']['full']['sha256'])
        a,c=lock['selected'][:2]
        drive=np.concatenate([a*d,d-c*d.mean(1,keepdims=True)],axis=2).clip(-1,1)
        trace,n=t.stem.recurrent(drive,backend='hia48')
        t.check(n>0)
        b,ready,theta=np.split(trace,3,axis=2)
        h=np.concatenate([.5*b+.5*theta,ready],axis=2).reshape(len(d),-1)
        native=t.v1.score(h,w)
        gaps=np.sort(ordinary,axis=1)[:,-1]-np.sort(ordinary,axis=1)[:,-2]
        err=float(abs(native-ordinary).max())
        rows[s]=dict(native_lerp_count=n,rows=len(d),min_top2_gap=float(gaps.min()),
                     observed_max_abs=err,decisions_agree=int((native.argmax(1)==ordinary.argmax(1)).sum()),
                     observed_gap_gt_twice_max_error=bool(gaps.min()>2*err))
    return dict(schema='hepta.audio.v2.numeric-replay',posthoc=True,numpy=np.__version__,
                source=t.sha(Path(__file__).read_bytes()),results=t.sha(results),groups=rows)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
