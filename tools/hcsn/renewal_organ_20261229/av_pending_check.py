"""Controlled termination of this example's own children. No external services."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
BINARY=ROOT/'target/debug/examples/av_pending'
CODE=ROOT/'hepta-neuron/examples/av_pending.rs'


def require(test,why):
    if not test:
        raise ValueError(why)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def all_bytes(d):
    return {p.name:digest(p) for p in Path(d).iterdir()}


def main():
    rows=json.loads((ROOT/'av_cell_rows.json').read_text())
    perm=[0]*7
    for j,(i,k,a,b,c) in enumerate(rows[:7],1):
        require((i,1<<38,0,0)==(k,a,b,c),'patch')
        perm[i]=j
    require(sorted(perm)==list(range(1,8)),'permutation')
    events=[]
    def run(path,cmd,pitch=2,code=0):
        payload=dict(permutation=perm,generation=1,events=[dict(id=1,pitch=pitch)])
        p=subprocess.run([str(BINARY),cmd],input=json.dumps(payload),text=True,
                         cwd=path,capture_output=True,timeout=155)
        require(p.returncode==code,'step '+cmd+' '+p.stdout[:220]+' '+p.stderr[:140])
        events.append(cmd)
        return json.loads(p.stdout)
    summaries=[]
    for mode in ('normal','late','unmeasured'):
        with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
            inside=mode=='unmeasured'
            stage=run(home,'exit_in_port' if inside else 'exit_after_infer',code=74 if inside else 73)
            receipt=stage['stored_receipt']
            require(stage['native_calls']==1 and len(receipt)==64,'stored native result')
            before=all_bytes(home)
            status=run(home,'status')
            require(status['pending'] and status['state']['sequence']==0,'pending after restart')
            require((status['queue'] is None)==inside,'host queue measurement boundary')
            conflict=run(home,'recover',pitch=3)
            require(conflict['held']=='OperationConflict' and conflict['reads']==0,'conflicting input')
            missing=run(home,'missing')
            require(missing['held']==('UnmeasuredQueueCost' if inside else 'InferencePending')
                    and missing['reads']==(0 if inside else 1) and missing['pending'],'missing result')
            require(before==all_bytes(home),'pending mutated on error')
            result=run(home,'late' if mode=='late' else 'recover')
            require(result['native_calls']==0,'unexpected dispatch')
            record=dict(scenario=mode,exit_code=stage['stop'],original_calls=1,
                        conflict=conflict['held'],missing=missing['held'],reads=result['reads'],
                        recovery_calls=result['native_calls'],pending_after=result['pending'])
            if inside:
                require(result['held']=='UnmeasuredQueueCost' and result['reads']==0
                        and result['pending'] and result['state']['sequence']==0,'unknown wait')
                require(before==all_bytes(home),'changed unresolved state')
                record.update(outcome=result['held'])
            else:
                expected='abstain' if mode=='late' else 'next'
                require(result['candidate']==expected and result['matched']==receipt and result['reads']==1,
                        'wrong receipt or candidate')
                require(result['deny_all'] and not result['pending'] and result['state']['sequence']==1,
                        'commit posture')
                require(result['deadline_exceeded']==(mode=='late'),'deadline guard')
                require(status['queue']==result['recorded_queue']==result['committed_queue'],'cost drift')
                saved=all_bytes(home)
                replay=run(home,'replay')
                require(replay['native_calls']==0 and replay['candidate']==expected and replay['deny_all']
                        and replay['after']==result['after'] and replay['replayed'],'terminal replay')
                require(saved==all_bytes(home),'echo mutation')
                record.update(outcome=expected,replay_exact=True,cost_preserved=True,
                              origin_digest_matched=True,deny_all=True,deadline_exceeded=result['deadline_exceeded'])
            summaries.append(record)
    print(json.dumps(dict(processes=len(events),scenarios=summaries,
                     example_sha256=digest(CODE),checker_sha256=digest(Path(__file__)),
                     patch_sha256=digest(ROOT/'av_cell_rows.json')),sort_keys=True,indent=2))


if __name__=='__main__':
    main()
