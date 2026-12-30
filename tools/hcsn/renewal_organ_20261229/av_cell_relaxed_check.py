"""Functional test for the local, advisory-only native Cell example.
Run next to the isolated three-crate workspace. Only synthetic typed pitches enter.
No targets are installed, published or dispatched.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
SRC=ROOT/'hepta-neuron/examples/av_cell_relaxed.rs'
Q=1<<24
S=1<<38
F=1<<37


def require(ok,message):
    if not ok:
        raise ValueError(message)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def dossier(d):
    return {p.name:digest(p) for p in Path(d).iterdir()}


def parse_patch():
    rows=json.loads((ROOT/'av_cell_rows.json').read_text())
    require(len(rows)==20 and rows[7:]==[[0]*5]*13,'row count')
    perm=[0]*7
    for icon,row in enumerate(rows[:7],1):
        i=row[0]
        require(type(i) is int and i in range(7) and row==[i,i,S,0,0] and perm[i]==0,'direct row')
        perm[i]=icon
    for pitch in range(7):
        x=[Q*int(i==pitch) for i in range(32)]
        y=[(a*x[i]+b*x[j]+c*Q)//S for i,j,a,b,c in rows]
        require(y==[Q*int(icon==perm[pitch]) for icon in range(1,21)],'symbolic direct patch')
    return perm


def inspect_rows(rows,perm,tau):
    old=None
    at=None
    prior=None
    transitions=set()
    previous_pitch=None
    mismatch=[]
    partial=0
    for r in rows:
        drive=[Q*int(i==perm[r['pitch']]) for i in range(1,9)]
        check_prior=[v//F for v in old] if old else [0]*8
        require(r['prediction_q24']==check_prior,'previous checkpoint consumption')
        require(r['drive_q24']==drive and r['direct_icon']==perm[r['pitch']],'edited readout')
        require(not r['deadline_exceeded'] and r['authority']=='DENY_ALL','advisory posture')
        if old is None:
            state=[v*F for v in drive]
        else:
            dt=r['at_micros']-at
            require(dt>0 and r['before']==prior,'clock or checkpoint chain')
            state=[(tau*w+dt*v*F)//(tau+dt) for w,v in zip(old,drive)]
            transitions.add((previous_pitch,r['pitch']))
        prior=r['after']
        old,at=state,r['at_micros']
        previous_pitch=r['pitch']
        partial+=int(any(v%F for v in state))
        projected=[v//F for v in state]
        chosen=projected.index(max(projected))+1
        require(chosen==r['icon'],'native decision versus exact arithmetic')
        require(r['matched']==(chosen==perm[r['pitch']]),'direct comparison')
        if not r['matched']:
            mismatch.append([r['pitch'],r['direct_icon'],r['icon']])
    return old,len(transitions),partial,mismatch


def main(binary,build):
    pins=json.loads((ROOT/'rust_input_pins.json').read_text())
    require(all(digest(ROOT/p)==h for p,h in pins.items()),'input crate drift')
    if build:
        subprocess.run(['cargo','build','--offline','--locked','-p','codex-hepta-neuron',
                        '--example','av_cell_relaxed'],cwd=ROOT,env=dict(os.environ,CARGO_NET_OFFLINE='true'),check=True)
    perm=parse_patch()
    seed=dict(generation=1,permutation=perm)
    starts=0
    def call(home,events,ok=True,**changes):
        nonlocal starts
        starts+=1
        payload=dict(seed,events=events)
        payload.update(changes)
        r=subprocess.run([str(binary)],cwd=home,input=json.dumps(payload),
                         text=True,capture_output=True,timeout=175)
        require(r.returncode==(0 if ok else 2),'unexpected exit status '+str(r.returncode)+' '+r.stdout[:100])
        z=json.loads(r.stdout)
        require(z['ok']==ok,'process status')
        return z
    # Every ordered pair occurs as adjacent events. The first seven values
    # also cover every row of the extracted patch, once in canonical order.
    # Complete the prescribed first six edges with an Euler trail (de Bruijn
    # order two). Fifty events are the minimum for 49 consecutive pairs.
    edges={i:[k for k in range(7) if k!=i+1] for i in range(7)}
    stack=[6]
    tail=[]
    while stack:
        if edges[stack[-1]]:
            stack.append(edges[stack[-1]].pop())
        else:
            tail.append(stack.pop())
    pitches=list(range(6))+tail[::-1]
    require(len(pitches)==50 and pitches[:7]==list(range(7)),'Euler fixture')
    events=[dict(id=i,pitch=k) for i,k in enumerate(pitches,1)]
    with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
        full=call(home,events)
        require(full['calls']==len(events) and full['final']['sequence']==len(events),'full run')
        state,pairs,fractional,diff=inspect_rows(full['rows'],perm,full['tau_us'])
        require(not diff and pairs==49 and state==list(map(int,full['final']['trace_q61'])),'full oracle')
        require(fractional>0,'flooring untested')
    cold=[]
    errors={}
    prior=None
    cursor=0
    with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
        # Each chunk is a new OS process and independently reopens both files.
        for count in (1,6,7,8,9,10,9):
            z=call(home,events[cursor:cursor+count])
            if prior is not None:
                require(z['initial']==prior,'restarted snapshot')
            require(z['calls']==count,'re-execution in history')
            cold+=z['rows']
            prior=z['final']
            cursor+=count
            q61,_,_,_=inspect_rows(cold,perm,z['tau_us'])
            require(q61==list(map(int,prior['trace_q61'])),'chunk boundary fraction drift')
        require(cursor==len(events) and prior==full['final'],'checkpoint mismatch after restart')
        # Actual timing and model receipt digests are not assumed equal on
        # independent executions. State, lineage and numerical outputs must be.
        stable=('id','pitch','at_micros','revision','icon','direct_icon','matched','drive_q24',
                'prediction_q24','authority','replayed','before','after')
        require(all(all(a[k]==b[k] for k in stable) for a,b in zip(cold,full['rows'])),'semantic mismatch')
        before=dossier(home)
        picks=(0,6,35,49)
        echo=call(home,[events[i] for i in picks])
        require(echo['calls']==0 and echo['initial']==echo['final']==prior,'echo side effect')
        for index,replay in zip(picks,echo['rows']):
            original=cold[index]
            require(replay['replayed'] and all(v==replay[k] for k,v in original.items()
                    if k not in ('revision','replayed')),'receipt replay')
        require(dossier(home)==before,'readback modified files')
        faults=[
            ('different_event_same_id',[dict(id=1,pitch=6)],{}),
            ('unknown_pitch',[dict(id=106,pitch=7)],{}),
            ('stale_time',[dict(id=106,pitch=2,at_micros=1)],{}),
            ('zero_id',[dict(id=0,pitch=1)],{}),
            ('duplicate_weight',[],dict(permutation=[1]*7)),
            ('wrong_generation',[],dict(generation=2)),
            ('wrong_bijection',[],dict(permutation=perm[1:]+perm[:1])),
            ('unknown_field',[],dict(release=True)),
            ('zero_generation',[],dict(generation=0)),
        ]
        for name,ev,extra in faults:
            reject=call(home,ev,False,**extra)
            require(reject.get('calls',0)==0 and dossier(home)==before,'invalid mutation '+name)
            errors[name]=reject['error']
        end=call(home,[])
        require(end['initial']==end['final']==prior and not end['rows'] and end['calls']==0,'read only')
        require(dossier(home)==before,'files changed')
        sizes={p.name:p.stat().st_size for p in Path(home).iterdir()}
    # An array of events is a sequence of commits, never one transaction.
    with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
        pref=call(home,[events[0],dict(id=2,pitch=9),events[2]],False)
        require(pref['final']['sequence']==1 and len(pref['rows'])==1,'prefix commit')
        continued=call(home,events[:3])
        require(continued['calls']==2 and continued['rows'][0]['replayed']
                and continued['final']['sequence']==3,'retry from committed prefix')
    # Alternate bijections, no external account or model calls.
    digests=set()
    for i in range(7):
        p=perm[i:]+perm[:i]
        with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
            hits=call(home,events[:7],generation=i+1,permutation=p)
            digests.add(hits['head_digest'])
            require([r['icon'] for r in hits['rows']]==p,'rotation')
    require(len(digests)==7,'head digest binding')
    # Boundary witness. The second symbol has a larger icon index than the
    # first, so a tie is broken toward the older (lower-index) candidate.
    boundary=[]
    tau=full['tau_us']
    for dt in (tau//10,tau-1,tau,tau+1,2*tau):
        with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
            pair=call(home,[dict(id=1,pitch=perm.index(1)),dict(id=2,pitch=perm.index(7),
                      at_micros=full['interval_us']+dt)])
            _,_,_,_=inspect_rows(pair['rows'],perm,tau)
            last=pair['rows'][-1]
            boundary.append(dict(dt=dt,instant=last['direct_icon'],actual=last['icon'],
                                 trace=pair['final']['trace_q24']))
    require([b['actual'] for b in boundary]==[1,1,1,7,7],'expected timescale boundary')
    print(json.dumps(dict(artifact='native_cell_temporal_v2_offline',scope='DENY_ALL',
        source_sha256=digest(SRC),runner_sha256=digest(Path(__file__)),input_files=len(pins),
        input_manifest_sha256=digest(ROOT/'rust_input_pins.json'),patch_sha256=digest(ROOT/'av_cell_rows.json'),
        lock_sha256=digest(ROOT/'Cargo.lock'),permutation=perm,head_digest=full['head_digest'],
        definition_digest=full['definition_digest'],tau_us=tau,interval_us=full['interval_us'],
        events=len(events),ordered_pairs=pairs,correct=len(events)-len(diff),q61_fractional_ticks=fractional,
        cold_processes=7,cold_exact_rows=len(cold),equal_final_checkpoint=prior['checkpoint'],
        same_file_replays=len(picks),replay_inference_count=echo['calls'],
        errors_without_writes=errors,files_bytes=sizes,committed_prefix=1,retry_inferences=2,
        rotations=7,rotation_cases=49,processes=starts,time_boundary=boundary),sort_keys=True,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--binary',type=Path,default=ROOT/'target/debug/examples/av_cell_relaxed')
    p.add_argument('--build',action='store_true')
    a=p.parse_args()
    main(a.binary.resolve(),a.build)
