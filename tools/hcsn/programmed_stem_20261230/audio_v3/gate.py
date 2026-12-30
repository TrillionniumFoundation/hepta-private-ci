"""Blockwise output-bias selection for frozen FSDD readers. Never takes evaluation labels."""
import hashlib
import io
import json
from pathlib import Path
import sys
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'audio_v2'))
import transfer as t
from transfer import sha, check

ARMS=('full','no_projection','raw','attention')
H=1/16
BLOCK=5


def files(s):
    names=[]
    for digit in range(10):
        names+=sorted([f'{digit}_{s}_{i}.wav' for i in range(50)],
                      key=lambda n:sha(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode()))[10:15]
    return sorted(names,key=lambda n:sha(('audio-causal-v3:'+n).encode()))


def open_audio(folder,pins,names):
    x=np.zeros((len(names),4096),np.float32)
    lengths=np.empty(len(names),np.int32)
    for i,name in enumerate(names):
        data=(folder/name).read_bytes()
        blob=hashlib.sha1(b'blob '+str(len(data)).encode()+bytes(1)+data).hexdigest()
        check((len(data),blob)==pins[name])
        with wave.open(io.BytesIO(data)) as w:
            check((w.getnchannels(),w.getframerate(),w.getsampwidth(),w.getcomptype())==(1,8000,2,'NONE'))
            z=np.frombuffer(w.readframes(4096),'<i2')
            check(len(z)==min(4096,w.getnframes()))
            x[i,:len(z)]=z.astype(np.float32)/32768
            lengths[i]=len(z)
    return x,lengths


def views(events,spec,weights):
    scores={a:t.v1.score(t.encode(events,*spec[:2],a),weights[a]) for a in ARMS}
    base=scores['full']
    ref=sum(scores[a] for a in ARMS[1:])/3
    return base-base.mean(1,keepdims=True),ref-ref.mean(1,keepdims=True)


def choose(s,a,old):
    """Only complete past blocks. Last block is held aside as the proxy guard."""
    check(s.shape==a.shape and s.ndim==2 and s.shape[1]==10 and old.shape==(10,))
    check(len(s)%BLOCK==0 and np.isfinite(s).all() and np.isfinite(a).all() and abs(old).max()<=H)
    n=len(s)-BLOCK
    if n<BLOCK:
        check(not old.any())
        return old.copy(),dict(action='hold',reason='warmup',bias=old.tolist())
    u,v=s[:n],a[:n]
    candidates={'hold':old,'rollback':np.zeros(10),
                'mean':np.clip(-u.sum(0)/(8+n),-H,H),
                'relative':np.clip((v-u).sum(0)/(8+n),-H,H)}
    guard,ref=s[n:],a[n:]
    def criterion(b):
        f=guard+b
        return [int((f.argmax(1)!=ref.argmax(1)).sum()),float(((f-ref)**2).sum()),float(b@b)]
    risks={k:criterion(b) for k,b in candidates.items()}
    key=min(risks,key=risks.get)
    check(risks[key]<=risks['hold'] and risks[key]<=risks['rollback'])
    b=candidates[key].copy()
    return b,dict(action=key,cost=risks,bias=b.tolist(),estimation_rows=n)


def run(s,a):
    check(len(s)==len(a) and len(s)%BLOCK==0)
    actual=[]
    log=[]
    old=np.zeros(10)
    for i in range(0,len(s),BLOCK):
        old,line=choose(s[:i],a[:i],old)
        log.append(line)
        actual.extend(s[i:i+BLOCK]+old)
    return np.array(actual),log


def state_checks(s,a):
    chosen,log=run(s,a)
    for i in range(0,len(s),BLOCK):
        u,v=s.copy(),a.copy()
        u[i:]=.2-u[i:]
        v[i:]=-.3-v[i:]
        check(run(u,v)[1][:i//BLOCK+1]==log[:i//BLOCK+1])
    gap=np.sort(s,axis=1)[:,-1]-np.sort(s,axis=1)[:,-2]
    protected=gap>2*H
    check(np.all(chosen[protected].argmax(1)==s[protected].argmax(1)))
    return chosen,log,int(protected.sum())


def trial(spec,weights,x,l):
    s,a=views(t.v1.drives(x,l),spec,weights)
    chosen,log,protected=state_checks(s,a)
    denom=(8+np.arange(len(s)))[:,None]
    def previous(d):
        return np.vstack([np.zeros(10),np.cumsum(d[:-1],axis=0)])/denom
    scores={'gate':chosen,'static':s,'reference':a,'always':s-previous(s),
            'relative':s+np.clip(previous(a-s),-H,H)}
    actions={k:sum(row['action']==k for row in log) for k in ('hold','rollback','mean','relative')}
    return {k:z.argmax(1) for k,z in scores.items()},dict(
            protected=protected,blocks=len(log),causality_verified=True,actions=actions,decisions=log,
            pcm_sha256=sha(x.astype('<f4').tobytes()),lengths_sha256=sha(l.astype('<i4').tobytes()))


def source_lock(root):
    old,w=t.load(t.HERE)
    d,y,_=t.train_data(root)
    weights,diag=t.controls(d,y,old['selected'])
    check(np.array_equal(weights['full'],w) and diag==old['summary'])
    excluded=set(t.v1.names_for('fit')+t.v1.names_for('validation')+t.v1.names_for('test'))
    for s in t.GROUPS:
        excluded.update(t.names_for(s))
    names=sum([files(s) for s in t.GROUPS],[])
    check(len(set(names)-excluded)==100)
    lock=dict(schema='hepta.audio.selection.v3',source=sha(Path(__file__).read_bytes()),
              protocol=sha((HERE/'PROTOCOL_ZH.md').read_bytes()),
              v2_lock=sha((t.HERE/'LOCK.json').read_bytes()),block=BLOCK,clip=H,
              prior_recordings=len(excluded),overlap=0,
              ordered_names={s:sha('\n'.join(files(s)).encode()) for s in t.GROUPS},
              frozen_heads={a:diag[a]['sha256'] for a in ARMS})
    return lock,old['selected'],weights


def freeze(root,out):
    lock,_,_=source_lock(root)
    # Constructed regressions, excluded from evaluation.
    z=np.zeros((10,10))
    offset=np.array([.04,-.04]+[0.]*8)
    check(choose(z,z,offset)[1]['action']=='rollback')
    check(choose(z,z,np.zeros(10))[1]['action']=='hold')
    check(choose(z,z+offset,np.zeros(10))[1]['action']=='relative')
    lock['synthetic_cases']=['rollback','hold','relative']
    out.mkdir(exist_ok=True,parents=True)
    t.v1.write_once(out/'LOCK.json',lock)
    print(sha((out/'LOCK.json').read_bytes()))


def evaluate(root,out,folder,pins):
    lock,spec,w=source_lock(root)
    expected=json.loads((out/'LOCK.json').read_bytes())
    expected.pop('synthetic_cases')
    check(expected==lock)
    raw=pins.read_bytes()
    check(sha(raw)==t.v1.PINS)
    records={name:(size,blob) for name,size,blob in json.loads(raw)['records']}
    logs={}
    totals={}
    for group in t.GROUPS:
        names=files(group)
        x,l=open_audio(folder,records,names)
        pred,diag=trial(spec,w,x,l)
        truth=np.array([int(n[0]) for n in names])
        result={a:t.counts_for(p,truth) for a,p in pred.items()}
        for a,r in result.items():
            totals[a]=totals.get(a,0)+r['correct']
        compare={a:dict(**t.comparison(pred['gate'],pred[a],truth),
                       changed=int((pred['gate']!=pred[a]).sum())) for a in ('static','always')}
        logs[group]=dict(results=result,comparison=compare,**diag)
    ok=all(row['results']['gate']['correct']>row['results'][key]['correct']
           for row in logs.values() for key in ('static','always'))
    report=dict(schema='hepta.audio.selection-evaluation.v3',lock=sha((out/'LOCK.json').read_bytes()),
                results=logs,totals=totals,strict_win=ok,adopted=False,whole_speaker_sessions=2,
                shared_frontends=100,branch_scores=400,offline_simulated_order=True)
    t.v1.write_once(out/'RESULTS.json',report)
    print(totals,ok)
    for name,g in logs.items():
        print(name,{a:b['correct'] for a,b in g['results'].items()},g['actions'],g['comparison'],g['protected'])


if __name__=='__main__':
    phase,*params=sys.argv[1:]
    {'freeze':freeze,'evaluate':evaluate}[phase](*map(Path,params))
