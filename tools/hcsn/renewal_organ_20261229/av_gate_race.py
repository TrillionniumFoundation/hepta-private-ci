"""Public-API concurrent owner checks. Only self-created children and state."""
import json
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns

ROOT=Path(__file__).resolve().parent
EXE=ROOT/'target/debug/examples/av_gate'
DATA=json.dumps(dict(generation=1,permutation=[1,2,7,6,5,3,4],events=[dict(id=1,pitch=2)]))
EXPECTED_REFUSALS={'OwnerUnavailable','Busy','OperationConflict','InferencePending',
                   'InferenceNotAdmitted','missing_witnessed_terminal','OperationAlreadyCommitted'}


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def run_group(home,zero,*commands):
    # Stage all readers at stdin before releasing their bounded input.
    children=[]
    for cmd in commands:
        tick=4_000_000+(monotonic_ns()-zero)//1000
        proc=subprocess.Popen([str(EXE),cmd,str(tick)],text=True,cwd=home,
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        children.append(proc)
    for child in children:
        child.stdin.write(DATA)
    for child in children:
        child.stdin.close()
    rows=[]
    for cmd,child in zip(commands,children):
        rc=child.wait(timeout=150)
        raw=child.stdout.read()
        require(rc in (0,2) and raw.startswith('{'),str((cmd,rc,raw[:150])))
        row=json.loads(raw)
        require(row['ok']==(rc==0),'status mismatch')
        if not row['ok']:
            require(row['error'] in EXPECTED_REFUSALS and row.get('calls',0)==0,'unexpected error '+str(row))
        rows.append(row)
    return rows


def trial(mode):
    zero=monotonic_ns()
    log=[]
    with TemporaryDirectory(dir=ROOT if str(ROOT).startswith('/tmp/') else None) as home:
        def call(*commands):
            out=run_group(home,zero,*commands)
            log.extend(dict(mode=cmd,accepted=r['ok'],calls=r.get('calls',0),error=r.get('error'))
                       for cmd,r in zip(commands,out))
            return out
        require(call('status')[0]['ok'],'initial open')
        begin=call('reserve','reserve')
        require(sum(z['ok'] for z in begin)==1,'duplicate reservation')
        branches=call(*mode)
        winners={cmd for cmd,r in zip(mode,branches) if r['ok']}
        require(len(winners)==1,'incompatible winners')
        winner=winners.pop()
        count=sum(r.get('calls',0) for r in branches)
        require(count==int(winner=='dispatch'),'double dispatch')
        if winner=='dispatch':
            echo=call('replay')[0]
            require(echo['ok'] and echo['calls']==0 and echo['decision']['candidate']=='next'
                    and echo['decision']['deny_all'] and echo['state']['sequence']==1,'bad decision')
            require(not call('stop')[0]['ok'],'stopped a dispatch')
        else:
            evidence=call('readonly')[0]
            require(evidence['proof'] and evidence['deny_all'],'no stop evidence')
            endings=call('close','close')
            require(sum(z['ok'] and z['decision']['closed'] for z in endings)==1,'double close')
            require(not call('ordinary')[0]['ok'],'reused a cancelled operation')
        end=call('status')[0]
        require(end['ok'] and not end['pending'] and end['state']['revision']==1,'revision count')
        require(end['state']['sequence']==count and sum(i['calls'] for i in log)==count,'terminal count')
        return dict(race=mode,winner=winner,model_calls=count,revision=end['state']['revision'],
                    sequence=end['state']['sequence'],attempts=log)


def main():
    pairs=[('dispatch','dispatch'),('stop','stop'),('dispatch','stop'),('stop','dispatch')]
    tests=[trial(mode) for mode in pairs]
    print(json.dumps(dict(example_sha256=sha256((ROOT/'hepta-neuron/examples/av_gate.rs').read_bytes()).hexdigest(),
                          checker_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          processes=sum(len(t['attempts']) for t in tests),
                          double_dispatch=0,double_close=0,checks=tests),indent=2,sort_keys=True))


if __name__=='__main__':
    main()
