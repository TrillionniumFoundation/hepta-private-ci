"""Disclosed bridge controls and reproducible 72-item Android runs. No dialogue collection input."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import mobile_alarm_bridge as bridge
from mobile_alarm_bridge_cases import build,write
from mobile_alarm_bridge_verify import verify,test_mutations


def check(ok,why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')


def controls(folder):
    labels,rows=build()
    source=folder/'reference.jsonl'
    ref_pin=digest(source)
    plan=bridge.authorize(source,ref_pin)
    controls=[]
    def blocked(label,fn,*args):
        try:
            fn(*args)
        except ValueError:
            controls.append(label)
        else:
            raise ValueError(label)
    blocked('wrong reference digest',bridge.authorize,source,'f'*64)
    blocked('wrong policy digest',bridge.pinned,folder/'policy.json','0'*64)
    blocked('truncated policy',bridge.encode_rows,encode(rows[:-1]))
    blocked('extended policy',bridge.encode_rows,encode(rows+[rows[0]]))
    blocked('duplicate commit',bridge.encode_rows,encode(rows).replace(b'"commit":true',b'"commit":false,"commit":true',1))
    blocked('nonfinite',bridge.encode_rows,encode(rows).replace(b'"commit":true',b'"commit":NaN',1))
    for k,v in [('tx','S00'),('epoch',1),('scope','confirm_set'),('start',0),('op','restore')]:
        edited=deepcopy(rows)
        edited[1][k]=v
        check(bridge.encode_rows(encode(edited))[1]=='','control key propagated')
        controls.append('injected '+k)
    for label,key,value in [('duplicate grant','tx','S00'),('time','time','24:00'),('wrong epoch','epoch',True),
                            ('scope','scope','other'),('extension','stop',3),('backdate','start',-1)]:
        tmp=deepcopy(plan)
        tmp['permits'][1][key]=value
        blocked(label,bridge.load_plan,encode(tmp))
    for label,key,value in [('count','commit',False),('time','time','7:12'),('confirmation','reply',None),
                            ('untyped','correct',0),('correction','correct',True)]:
        tmp=deepcopy(labels)
        tmp[0]['expected'][key]=value
        p=folder/('invalid_'+label+'.jsonl')
        p.write_bytes(b''.join(map(encode,tmp)))
        blocked('reference '+label,bridge.authorize,p,digest(p))
    # A changed permit time with the old trusted digest must not reach the consumer.
    changed=deepcopy(plan)
    changed['permits'][0]['time']='04:00'
    p=folder/'changed_plan.json'
    p.write_bytes(encode(changed))
    blocked('edited plan digest',bridge.pinned,p,sha256(encode(plan)).hexdigest())
    check(plan==bridge.authorize(source,ref_pin),'authority affected by policy')
    return controls


def run(repo,target):
    bridge.baseline()
    repo=repo.resolve()
    target.mkdir(mode=0o700)
    with TemporaryDirectory(prefix='mobile-alarm-bridge-') as d:
        folder=Path(d)/'inputs'
        write(folder)
        reference=folder/'reference.jsonl'
        plan=folder/'permits.json'
        plan.write_bytes(encode(bridge.authorize(reference,digest(reference))))
        controls_passed=controls(folder)
        (folder/'abstain.json').write_bytes(encode([dict(intent=None,time=None,reply=None,correct=False,commit=False)]*72))
        print('sealed plan',digest(plan),'controls',len(controls_passed),file=sys.stderr,flush=True)
        report={}
        for variant,expected in [('policy',(5,3,4,3)),('perfect',(12,0,0,0)),('abstain',(0,12,0,0))]:
            p=folder/(variant+'.json')
            cmd=[sys.executable,'-B',str(bridge.HERE/'mobile_alarm_bridge.py'),'apply',str(repo),
                 str(plan),digest(plan),str(p),digest(p)]
            raw=subprocess.run(cmd,check=True,timeout=1200,stdout=subprocess.PIPE).stdout
            t=target/('mobile_alarm_bridge_'+variant+'.json')
            with t.open('xb') as f:
                f.write(raw)
            obj=json.loads(raw)
            ref=reference.read_bytes()
            proposal=p.read_bytes()
            obs=verify(ref,proposal,obj)
            obs['trace_sha256']=digest(t)
            obs['mutations_rejected']=test_mutations(ref,proposal,obj)
            check(tuple(len(obs[k]) for k in ('matched_created','missing_commit','wrong_authorized_commit',
                                              'spurious_commit'))==expected,'controlled outcome')
            check(obs['activities']==452+6*expected[0],'Android observations')
            report[variant]=obs
            print(variant,expected,obs['trace_sha256'],file=sys.stderr,flush=True)
        check(len({x['permit_sha256'] for x in report.values()})==1,'authorization split')
        summary=dict(synthetic=True,controls_rejected=controls_passed,variants=report)
        with (target/'mobile_alarm_bridge_checks.json').open('xb') as f:
            f.write(encode(summary))


if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=3:
        raise SystemExit('mobile_alarm_bridge_test.py DEPS NEW_OUTPUT_DIR')
    run(Path(sys.argv[1]),Path(sys.argv[2]))
