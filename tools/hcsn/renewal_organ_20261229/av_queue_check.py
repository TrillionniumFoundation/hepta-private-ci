"""Process-level pending tests. Local filesystem only, exclusively owned synthetic trials."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
BINARY=ROOT/'target/debug/examples/av_queue'
CODE=ROOT/'hepta-neuron/examples/av_queue.rs'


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
                         cwd=path,capture_output=True,timeout=160)
        require(p.returncode==code,'step '+cmd+' '+p.stdout[:220]+' '+p.stderr[:140])
        events.append(cmd)
        return json.loads(p.stdout)
    summaries=[]
    for mode in ('early','terminal','second_exit','late'):
        with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
            early=mode=='early'
            stopped=run(home,'early' if early else 'terminal',code=75 if early else 74)
            require(stopped['native_calls']==int(not early),'wrong measurement boundary')
            before=all_bytes(home)
            state=run(home,'status')
            require(state['pending'] and state['recorded'] is None and state['state']['sequence']==0,'pending')
            samples=json.loads((Path(home)/'pending-clock.json').read_text())
            age=samples['dispatch']-samples['admission']
            require(age==stopped['sampled_host_us'] and age>=0,'not original samples')
            for cmd,want in [('withhold_clock','no_clock'),('withhold_result','no_result')]:
                z=run(home,cmd)
                require(z['outcome']==want and z['native_calls']==0 and z['pending'],'missing received')
            wrong=run(home,'recover',pitch=3)
            require(wrong['outcome']=='request_conflict' and wrong['native_calls']==0,'conflict')
            reissue=run(home,'readmit')
            require(reissue['outcome']=='InferencePending' and reissue['native_calls']==0,
                    'readmission '+str(reissue))
            require(before==all_bytes(home),'hold modified journal')
            record=dict(scenario=mode,initial_calls=stopped['native_calls'],queue_known_at_restart=False,
                        admission_rejected=reissue['outcome'],clock_and_result_required=True,
                        conflicting_input_rejected=True,initial_exit=stopped['stop'],
                        measured_host_us=age)
            if early:
                require('pending-origin.json' not in before,'unexpected native result')
                z=run(home,'recover')
                require(z['outcome']=='no_result' and z['pending'] and z['native_calls']==0,'early recovery')
                require(before==all_bytes(home),'early state changed')
                record.update(outcome=z['outcome'],pending=True,recovery_calls=0)
            else:
                if mode=='second_exit':
                    second=run(home,'before_commit',code=76)
                    check=run(home,'status')
                    require(second['native_calls']==0 and check['recorded']==age and check['pending'],
                            'second exit lost original cost')
                    record.update(second_exit=76,idempotent_age=True)
                z=run(home,'late' if mode=='late' else 'recover')
                require(z['native_calls']==0 and z['reads']==1 and z['deny_all'],'posture')
                require(z['matched']==stopped['stored_receipt'] and not z['pending'],'receipt')
                require(z['host_us']==age and z['worker_us']==stopped['actual_worker_us'] and
                        z['total_us']==age+stopped['actual_worker_us'],'original queue mismatch')
                require(z['state']['sequence']==1 and z['outcome']==('abstain' if mode=='late' else 'next'),
                        'wrong outcome')
                require(z['deadline_exceeded']==(mode=='late'),'deadline')
                done=all_bytes(home)
                echo=run(home,'replay')
                require(echo['candidate']==z['outcome'] and echo['native_calls']==0
                        and echo['after']==z['after'] and echo['deny_all'],'wrong replay')
                require(done==all_bytes(home),'replay modified files')
                record.update(outcome=z['outcome'],pending=z['pending'],recovery_calls=z['native_calls'],
                              original_readbacks=z['reads'],matched=True,deny_all=z['deny_all'],
                              measured_worker_us=z['worker_us'],committed_total_us=z['total_us'],
                              deadline_exceeded=z['deadline_exceeded'],replay_unchanged=True)
            summaries.append(record)
    print(json.dumps(dict(processes=len(events),scenarios=summaries,
                     example_sha256=digest(CODE),checker_sha256=digest(Path(__file__)),
                     patch_sha256=digest(ROOT/'av_cell_rows.json')),sort_keys=True,indent=2))


if __name__=='__main__':
    main()
