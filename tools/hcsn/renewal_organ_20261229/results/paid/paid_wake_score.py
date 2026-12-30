"""Paid-5 preregistered test. Read only the previous experiment checksum."""
from pathlib import Path
import json,sys
from hashlib import sha256
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import paid_wake_cases as e
from paid_wake import Wake
from paid_score import path,old,results,observe
from paid_gate import g,need


def selected(d,p,steps,hard,asm=False):
    engine=g.h.CarryAssembly() if asm else g.IntegerCheck()
    s=Wake(d,p,hard,engine)
    rows=[]
    for quotes,deadline,target,errors,meters in steps:
        arm=s.begin(quotes,deadline)
        need(arm in (0,1),'service')
        obs=[]
        while (q:=s.next_query()) is not None:
            i=len(obs)
            bit=observe(d,target,q,errors[arm]==i+1)
            fee,t=meters[arm][i]
            need(s.observe(bit,fee,t),'reply')
            obs.append([q,bit,fee,t])
        row=s.finish()
        need(s.parent==target and row['time']<=deadline,'coverage')
        row['evidence']=e.digest(obs)
        row['weights']=e.digest(s.features.rows)
        rows.append(row)
    need(engine.calls==sum(x['awake']*(x['queries']+2) for x in rows),'calls')
    return rows,engine.calls


def panel(d,f):
    keys=['prior','hard','dominance','wake','uncapped']+(['posterior'] if d=='icons' else [])
    agg={k:Counter() for k in keys}
    worst={k:0 for k in keys}
    receipts=[]
    hashes=[]
    calls=0
    for i in range(e.K):
        p,steps=e.schedules(d,f,i)
        runs={}
        for name in keys:
            if name=='posterior':runs[name]=old(p,steps)
            elif name in ('wake','uncapped'):runs[name]=selected(d,p,steps,name=='wake')
            else:runs[name]=path(d,p,steps,name,None)
        if i==0:
            trace,count=selected(d,p,steps,True,True)
            need(trace==runs['wake'][0],'full HIA validation')
            calls+=count
        raw=[]
        hashes.append(e.digest(runs))
        for name,(log,count) in runs.items():
            r,loss=results(log,count,runs['prior'][0],'hard' if name=='wake' else name)
            r['monitor']=sum(x.get('monitor',0) for x in log)
            r['awake']=sum(x.get('awake',0) for x in log)
            agg[name].update(r)
            worst[name]=min(worst[name],loss)
            raw.append([r['cost'],r['queries'],loss,r['last_floor']])
        receipts.append(raw)
    return dict(names=keys,overall=agg,worst_prefix=worst,digest=e.digest(hashes),per_seed=receipts,
               hia_interpreter_calls=calls)


def main():
    pins={'paid_wake_cases.json':'41e1b0450308e95a491aabb22e34da2094d86ad26073293feee7dd6f1a39a646',
          'paid_wake_cases.py':'8e86a0194d395077469e34dc1b1a15e88d2ab2ee48630a84d5b30856c95a6d2d',
          'PAID_WAKE_PLAN_ZH.md':'9f7237b3171244630279ed9492973c4d1aaacbcee3d319632f08c7bc03bc49ef',
          'paid_score.json':'254d46156fff97d59126149e7982c2edb4abd37464129c5c8475481f17f22131',
          'paid_gate.py':'4160db3bd3aa3adb39db6ac589b20e75893f599c996d49b2ce0441fbf4f79810'}
    for key,v in pins.items():need(sha256((ROOT/key).read_bytes()).hexdigest()==v,key)
    need(e.pins()==json.loads((ROOT/'paid_wake_cases.json').read_bytes()),'schedules')
    pairs={}
    for d in e.DOMAINS:
        for f in e.FAMILIES:
            pairs[d+'_'+f]=panel(d,f)
            print(d,f,file=sys.stderr,flush=True)
    saving=all(pairs[d+'_'+f]['overall']['wake']['cost']<pairs[d+'_'+f]['overall']['hard']['cost']
               for d in e.DOMAINS for f in ('runs','fake_edge'))
    return dict(panels=pairs,lower_loss_in_four_groups=saving,external_actions=0,
                hashes={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in ['paid_wake.py','paid_wake_score.py']})


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
