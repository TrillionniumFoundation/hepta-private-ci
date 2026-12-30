"""Independent per-event replay of the fixed gate decisions; no policy reselection."""
from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np
import gate


def check(cond):
    if not cond:
        raise ValueError('gate replay mismatch')


def review(fit,run,recordings,inventory):
    t=gate.t
    lock=json.loads((run/'LOCK.json').read_bytes())
    report=json.loads((run/'RESULTS.json').read_bytes())
    check(report['lock']==t.sha((run/'LOCK.json').read_bytes()))
    check(t.sha(inventory.read_bytes())==t.v1.PINS)
    pins={n:(sz,p) for n,sz,p in json.loads(inventory.read_bytes())['records']}
    _,spec,w=gate.source_lock(fit)
    out={}
    for speaker in t.GROUPS:
        row=report['results'][speaker]
        names=gate.files(speaker)
        check(t.sha('\n'.join(names).encode())==lock['ordered_names'][speaker])
        x,l=gate.open_audio(recordings,pins,names)
        check(t.sha(x.astype('<f4').tobytes())==row['pcm_sha256'])
        views=[]
        for waveform,n in zip(x,l):
            # Rebuild each recording separately to check for batch dependence.
            u=t.v1.drives(waveform[None,:],n[None])
            z={}
            for arm in ('full','no_projection','raw','attention'):
                h=t.encode(u,*spec[:2],arm)[0]
                normalized=(h-w[arm][0])/w[arm][1]
                z[arm]=(w[arm][2:]@normalized)/np.linalg.norm(normalized)
            views.append([z['full'],(z['no_projection']+z['raw']+z['attention'])/3])
        arr=np.array(views)
        arr-=arr.mean(2,keepdims=True)
        s,a=arr[:,0],arr[:,1]
        bias=np.zeros(10)
        delta=0.
        policy=Counter()
        protected=0
        labels=[]
        for start,decision in enumerate(row['decisions']):
            stop=start*5
            cut=stop-5
            if cut<5:
                key='hold'
            else:
                e=np.subtract(a[:cut],s[:cut]).sum(0)/(cut+8)
                candidates={'hold':bias,'rollback':np.zeros(10),
                            'mean':(-s[:cut].sum(0)/(cut+8)).clip(-.0625,.0625),
                            'relative':e.clip(-.0625,.0625)}
                def rank(b):
                    sq=sum(np.linalg.norm(s[i]+b-a[i])**2 for i in range(cut,stop))
                    err=sum(np.argmax(s[i]+b)!=np.argmax(a[i]) for i in range(cut,stop))
                    return int(err),float(sq),float(b@b)
                scores={k:rank(v) for k,v in candidates.items()}
                key=min(scores,key=scores.get)
                for k in candidates:
                    delta=max(delta,float(np.max(abs(np.array(scores[k])-decision['cost'][k]))))
                bias=candidates[key]
            check(decision['action']==key)
            check(np.max(abs(bias-np.array(decision['bias'])))<1e-12)
            policy[key]+=1
            for i in range(stop,stop+5):
                digit=int(np.argmax(s[i]+bias))
                labels.append(digit)
                ranked=sorted(s[i])
                if ranked[-1]-ranked[-2]>.125:
                    check(digit==np.argmax(s[i]))
                    protected+=1
        check(delta<1e-12 and protected==row['protected'])
        check(t.sha(bytes(labels))==row['results']['gate']['sha256'])
        check(sum(int(n[0])==p for n,p in zip(names,labels))==row['results']['gate']['correct'])
        out[speaker]=dict(verified_predictions=len(labels),protected=protected,actions=dict(policy),
                          max_guard_score_delta=delta)
    return dict(schema='hepta.audio.v3.single-recording-review',scope='same inputs, independent decision replay',
                review_sha256=t.sha(Path(__file__).read_bytes()),results_sha256=t.sha((run/'RESULTS.json').read_bytes()),
                sessions=out)


if __name__=='__main__':
    print(json.dumps(review(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
