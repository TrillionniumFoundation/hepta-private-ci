"""Check the ordinary entry point, source identity and the recorded successful job."""
import json
from pathlib import Path
from hashlib import sha256
import re
import sys
import subprocess

HERE=Path(__file__).resolve().parent
SIZES={'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}
def obj(k):return json.loads((HERE/k).read_bytes())
def valid(s):
    assert isinstance(s,str) and re.fullmatch(r'[0-9a-f]{64}',s) and int(s,16)>0

def measure(r,details,k,steps,actor):
    if not __debug__:raise ValueError('enable assertions')
    spec=details['details']
    assert r['qualified'] is False and r['op']=='loopback' and r['physical']==spec
    assert r['source']==spec['rust']['base_rust']==obj('../l/K2.json')['candidate_tree']
    assert r['cli_sha256']==obj('../l/RUNS.json')['cases']['cli']['binary_sha256']
    assert r['test_sha256']==spec['rust']['sha256']
    assert r['gate']==dict(ready=True,exit=0)
    t=r['trial']
    b=r['build']
    assert b['exit']==b['cargo_exit']==0 and b['built']==1 and b['errors']==[]
    assert b['binary_bytes']>0 and b['target']=='int02_local_parity'
    assert t['actual_exit']==t['exit']==r['exit']==0 and t['exact_match'] is True
    assert t['passed']==[spec['rust']['actor']]==[actor]
    assert all(t[key]==[] for key in ('hints','num_lines','rust_lines','signals','test_lines'))
    for d in (t['log_sha256'],b['build_log_sha256'],b['binary_sha256'],spec['peer'],spec['reference']):valid(d)
    ref=(HERE.parent/'m'/(k+'.json')).read_bytes()
    assert sha256(ref).hexdigest()==spec['reference']
    rows=json.loads(ref)['rows']
    n=t['numerical']
    assert n['size']==spec['size']==k and len(n['events'])==steps
    d,l=SIZES[k]
    count=2*(1+4*l+7)
    params=33*d+(d+1)*(4*l*d+28)
    assert n['numel']==params and n['bytes']==4*params and n['tensors']==count
    assert n['numpy']=='2.3.5' and n['changed']==d+1 and n['init_ms']>0
    for j,e in enumerate(n['events']):
        assert e['generation']==j+1 and e['used']==count
        assert e['forward_us']>0 and e['seal_us']>=0
        assert e['peak']>=e['rss']>=n['bytes']
        for key,side in [('prompt','prompt'),('response','record')]:
            assert sha256(rows[j][side].encode()).hexdigest()==e[key]
    return dict(size=k,forward_us=sum(e['forward_us'] for e in n['events']),init_ms=n['init_ms'],
                peak_bytes=max(e['peak'] for e in n['events']),full_forwards=steps,
                actual_edit_count=0 if steps==1 else n['changed'],
                admitted_objectives=steps,model_responses=steps,checked_ledger_records=2*steps,
                historical_receipts=steps,external_user_feedback=False,independent_assessment=False)

def mutations(r,check,extra=None):
    checks=[
        ('qualified',True),('gate.ready',False),('source','0'*40),('op','compile_only'),
        ('test_sha256','0'*64),('cli_sha256','0'*64),('physical.reference','0'*64),('physical.peer','0'*64),
        ('build.cargo_exit',101),('build.errors',['invalid']),('trial.exit',1),('trial.passed',[]),
        ('trial.actual_exit',0-6),('trial.exact_match',False),('trial.numerical.numel',1),
        ('trial.numerical.events.0.generation',3),('trial.numerical.events.0.response','0'*64),
        ('trial.numerical.events.0.prompt','0'*64),('trial.numerical.events.0.used',0),
    ]+(extra or [])
    for path,value in checks:
        altered=json.loads(json.dumps(r))
        node=altered
        ks=path.split('.')
        for k in ks[:-1]:node=node[int(k) if k.isnumeric() else k]
        assert node[ks[-1]]!=value
        node[ks[-1]]=value
        try:check(altered)
        except AssertionError:continue
        raise ValueError('mutation accepted '+path)
    return len(checks)

def verify(r):
    data=measure(r,obj('JOB.json'),'0.1B',1,'int02_ordinary_objective')
    n=r['trial']['numerical']
    assert n['events'][0]['response']==obj('../m/RUNS.json')['0.1B']['trial']['numerical']['events'][0]['response']
    return data

if __name__=='__main__':
    r=obj('RUN.json')
    if len(sys.argv)>1:
        env=[sys.executable,'-B',str(HERE/'start.py'),*sys.argv[1:]]
        assert json.loads(subprocess.check_output(env))==obj('JOB.json')
    print(json.dumps(dict(verify(r),mutations_rejected=mutations(r,verify)),sort_keys=True,indent=2))
