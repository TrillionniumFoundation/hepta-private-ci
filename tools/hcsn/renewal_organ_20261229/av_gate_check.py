"""Independent multi-process public-API replay with an edited seven-icon map."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import subprocess
import time

ROOT=Path(__file__).resolve().parent
Q=1<<24
F=1<<37
PERM=[1,2,7,6,5,3,4]
EXE=ROOT/'target/debug/examples/av_gate'


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def dig(path):
    return sha256(path.read_bytes()).hexdigest()


def files(home):
    return {p.name:dig(p) for p in Path(home).iterdir()}


def main():
    calls=0
    steps=[]
    zero=time.monotonic_ns()
    max_id=0
    def run(home,cmd,i,pitch,ok=True,generation=1):
        nonlocal calls,max_id
        max_id=max(max_id,i)
        tick=max_id*4_000_000+(time.monotonic_ns()-zero)//1000
        payload={'generation':generation,'permutation':PERM,'events':[{'id':i,'pitch':pitch}]}
        r=subprocess.run([str(EXE),cmd,str(tick)],input=json.dumps(payload),text=True,
                         cwd=home,timeout=155,capture_output=True)
        check(r.returncode==(0 if ok else 2),str((cmd,i,r.returncode,r.stdout[:300],r.stderr[:130])))
        x=json.loads(r.stdout)
        check(x['ok']==ok,cmd+' status')
        calls+=x.get('calls',0)
        steps.append(dict(cmd=cmd,event=i,pitch=pitch,generation=generation,ok=ok,
                  calls=x.get('calls',0),error=x.get('error'),
                  sequence=x.get('state',{}).get('sequence'),pending=x.get('pending')))
        return x
    with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
        first=run(home,'ordinary',1,0)
        check(first['decision']['candidate']=='play' and first['calls']==1,'first')
        saved=first['state']
        parked=run(home,'reserve',2,2)
        check(parked['pending'] and parked['state']==saved,'reservation changed state')
        before=files(home)
        x=run(home,'status',2,2)
        check(x['decision']['receipt'] is None,'premature receipt')
        check(run(home,'readonly',2,2)['proof'] is None,'read-only before stop')
        run(home,'readonly',2,2,False,generation=2)
        check(run(home,'close',2,2,False)['error']=='missing_witnessed_terminal','early close')
        run(home,'stop',2,3,False)
        run(home,'ordinary',3,1,False)
        run(home,'status',2,2,False,generation=2)
        check(files(home)==before,'prestop refusal wrote bytes')
        stop=run(home,'stop',2,2)
        check(stop['pending'] and stop['state']==saved,'stop released before close')
        before=files(home)
        proof=run(home,'status',2,2)['decision']
        check(proof['receipt'] and proof['generation']==1 and proof['deny_all'],'readback')
        check(run(home,'readonly',2,3,False)['error']=='OperationConflict','read-only mismatched source')
        ro=run(home,'readonly',2,2)
        check(ro['proof']==proof['receipt'] and ro['generation']==1 and ro['deny_all'],'read-only claim')
        run(home,'dispatch',2,2,False)
        run(home,'close',2,1,False)
        run(home,'reserve',3,3,False)
        run(home,'stop',2,2)
        check(before==files(home),'read-only brush')
        closed=run(home,'close',2,2)
        check(closed['decision']['closed'] and closed['decision']['receipt']==proof['receipt'],'terminal')
        check(not closed['pending'] and closed['state']['revision']==saved['revision']+1,'close revision')
        check(all(saved[k]==closed['state'][k] for k in ('sequence','trace_q61','trace_q24','checkpoint')),
              'cancel changed numerical state')
        before=files(home)
        check(run(home,'readonly',2,2)['proof']==proof['receipt'],'read-only after close')
        retry=run(home,'close',2,2)
        check(not retry['decision']['closed'] and retry['state']==closed['state'],'repeat close')
        run(home,'reserve',2,2,False)
        run(home,'ordinary',2,2,False)
        run(home,'replay',2,2,False)
        check(files(home)==before,'retired request changed state')
        park=run(home,'reserve',3,5)
        before=files(home)
        duplicate=run(home,'close',2,2)
        check(duplicate['pending'] and not duplicate['decision']['closed'] and files(home)==before,'wrong release')
        out=run(home,'dispatch',3,5)
        check(not out['pending'] and out['calls']==1 and out['decision']['candidate']=='stop','fresh dispatch')
        check(out['decision']['prediction']==saved['trace_q24'],'prior checkpoint not consumed')
        check(out['decision']['before']==saved['checkpoint'] and out['state']['sequence']==2,'lineage')
        t=1_500_000
        dt=8_000_000
        exact=[(int(w)*t+dt*Q*F*int(i==2))//(t+dt) for i,w in enumerate(saved['trace_q61'])]
        check(exact==list(map(int,out['state']['trace_q61'])),'Q61 oracle')
        before=files(home)
        replay=run(home,'replay',3,5)
        check(replay['calls']==0 and replay['decision']['replayed'] and replay['state']==out['state'],'echo')
        run(home,'dispatch',3,5,False)
        check(files(home)==before,'late dispatch')
        check(park['pending'] and calls==2,'exactly two model calls')
    zero=time.monotonic_ns()
    max_id=0
    with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
        run(home,'reserve',1,2)
        late=run(home,'late_after_grant',1,2,False)
        check(late['error']=='DeadlineExceeded' and late['calls']==0 and late['pending'],'post-grant race')
        before=files(home)
        run(home,'stop',1,2,False)
        run(home,'close',1,2,False)
        run(home,'dispatch',1,2,False)
        state=run(home,'status',1,2)
        check(state['pending'] and state['decision']['receipt'] is None,'expired must hold')
        check(files(home)==before and calls==2,'post-grant mutation')
    print(json.dumps(dict(example_sha256=dig(ROOT/'hepta-neuron/examples/av_gate.rs'),
          runner_sha256=dig(Path(__file__)),processes=len(steps),model_calls=calls,
          denial_count=sum(not x['ok'] for x in steps),explicit_authority='DENY_ALL',
          steps=steps,cancelled_request_calls=0,retired_id_rejected=True,
          prior_checkpoint_preserved=True,post_grant_ambiguous_still_pending=True,
          read_only_file_checks=5,next_q61_verified=True,wrong_generation_rejected=True),indent=2,sort_keys=True))


if __name__=='__main__':
    main()
