"""A true Cancelled control result with no feature vectors or model invocation."""
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def files(d):
    return {p.name:digest(p) for p in Path(d).iterdir()}


def main():
    payload={'permutation':[1,2,7,6,5,3,4],'generation':1,'events':[{'id':1,'pitch':2}]}
    exe=ROOT/'target/debug/examples/av_cancel'
    data=[]
    with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
        for i,cmd in enumerate(('before','before','cancel','recover','late','reconcile')):
            prior=files(home)
            run=subprocess.run([str(exe),cmd],input=json.dumps(payload),text=True,capture_output=True,
                               cwd=home,timeout=150)
            check(run.returncode==0,cmd+' '+run.stdout[:140]+run.stderr[:140])
            row=json.loads(run.stdout)
            check(row['numerical_calls']==0 and row['state']['sequence']==0,'no model, no checkpoint')
            check(row['before']==(i>2) and row['pending']==(i>=2),'admission status')
            check(row['queue_recorded']==(i>=2),'queue status')
            check(row['reads']==int(cmd in ('recover','late')),'read count')
            check(row['control_cancellations']==int(cmd=='cancel'),'terminal count')
            if cmd=='before':
                check(row['outcome']=='stopped_before_admission','pre-admission status')
            if cmd in ('cancel','recover','late'):
                check(row['outcome']=='Backend(Rejected)','terminal outcome '+str(row))
                cache=json.loads((Path(home)/'pending-origin.json').read_text())
                check(cache['drive']==cache['prediction']==[],'no terminal vectors')
            if cmd=='reconcile':
                check(row['outcome'] in ('InferencePending','no_committed_receipt'),'reconcile '+str(row))
            if i>2:
                check(prior==files(home),'unexpected pending writes')
            data.append(dict(mode=cmd,outcome=row['outcome'],pending=row['pending'],
                             reads=row['reads'],cancellations=row['control_cancellations']))
    print(json.dumps(dict(scenarios=data,processes=len(data),model_calls=0,
                          example_sha256=digest(ROOT/'hepta-neuron/examples/av_cancel.rs'),
                          runner_sha256=digest(Path(__file__))),indent=2,sort_keys=True))


if __name__=='__main__':
    main()
