"""Validate recorded test identities and keep the local transport failures separate."""
from pathlib import Path
from hashlib import sha256
import json
import re

HERE=Path(__file__).resolve().parent

def obj(path):
    return json.loads((HERE/path).read_bytes())

def digest(s):
    assert isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s)

def build(r,target):
    assert r['cargo_exit']==r['exit']==0 and not r['errors'] and r['target']==target
    assert r['binary_bytes']>0 and r['built']>=0
    digest(r['binary_sha256'])
    digest(r['build_log_sha256'])

def test(r):
    assert r['exit']==r['test_exit']==0 and r['exact_match'] is True
    digest(r['test_log_sha256'])

def verify(r):
    if not __debug__:raise ValueError('requires assertions')
    head=obj('K2.json')
    root=head['candidate_tree']
    program=obj('test.json')
    local=obj('localrun.json')
    phase=r['cases']
    assert set(phase)=={'apply','probe','actor','cli','preflight','compile','direct',
                        'measured','loopcompile','loopback','stack'}
    for item in phase.values():
        assert item['source']==root and item['qualified'] is False
    assert r['real_user_evidence'] is r['credit_claimed'] is r['adopted'] is False
    assert r['jobs']==obj('jobs.json')
    assert r['guard_history']==[89,89,0]
    v=phase['apply']
    assert v['previous']==head['previous_tree'] and v['patch']==head['after_k']
    assert phase['probe']['exit']==0 and not phase['probe']['missing_literal_references']
    assert phase['probe']['cli_selected'] and not phase['probe']['unprivileged_local_network']
    for name in ('cli','probe','actor'):
        assert phase[name]['service_invoked'] is False
    a=phase['actor']
    assert len(set(a['passed']))==7 and a['passed']==head['actor'] and a['failed']==[]
    build(a,'codex_hepta_agentd')
    test(a)
    build(phase['cli'],'codex')
    v=phase['preflight']
    assert v['test_sha256']==program['sha256'] and v['exit']==90 and v['private_loopback'] is False
    v=phase['compile']
    assert v['test_sha256']==program['sha256'] and v['exit']==0
    build(v['build'],'int02_local_parity')
    p=v['pure']
    assert p['actual_exit']==0 and p['exact_match'] and p['passed']==[program['pure']]
    digest(p['log_sha256'])
    v=phase['direct']
    assert v['fixture']==obj('direct.json')['sha256']
    build(v['build'],'int02_local_direct')
    test(v)
    v=phase['measured']
    assert all(v[k]==x for k,x in obj('measured.json').items()) and v['restored']==root
    build(v['build'],'codex_hepta_agentd')
    test(v)
    c,v=phase['loopcompile'],phase['loopback']
    for part in (c,v):
        assert part['test_sha256']==local['sha256']
        build(part['build'],'int02_local_parity')
    assert c['build']['binary_sha256']==v['build']['binary_sha256']
    assert c['exit']==0 and c['op']=='compile_only' and v['op']=='loopback'
    assert v['gate']==dict(ready=True,exit=0)
    assert v['cli_sha256']==phase['cli']['binary_sha256']
    t=v['trial']
    assert v['exit']==t['exit']==t['actual_exit']==-6
    assert not t['exact_match'] and not t['passed']
    digest(t['log_sha256'])
    s=phase['stack']
    build(s['build'],'int02_local_parity')
    for k in ('test_sha256','cli_sha256','source','gate','op'):
        assert s[k]==v[k]
    for k in ('binary_sha256','binary_bytes','target'):
        assert s['build'][k]==v['build'][k]
    assert s['exit']==s['trial']['actual_exit']==s['trial']['exit']==0
    assert s['trial']['exact_match'] is True and s['trial']['passed']==[local['actor']]
    digest(s['trial']['log_sha256'])
    return dict(loopback_with_64mib_stack=True,source=root,upstream_selected=len(a['passed']),direct=True,measured=True,
                cli_built=True,private_network_trial_started=False,first_loopback_exit=v['exit'],
                ordinary_objective_tested=False,real_user_evidence=False)

def mutation_suite(r):
    tests=[('actor.passed',[]),('actor.test_exit',1),('probe.service_invoked',True),
           ('direct.fixture','0'*64),('direct.exact_match',False),('measured.restored','0'*40),
           ('measured.trial','0'*40),('measured.test_exit',2),('loopback.exit',0),
           ('loopback.trial.exact_match',True),('loopback.gate.ready',False),
           ('loopcompile.build.binary_sha256','0'*64),('cli.binary_sha256','0'*64),
           ('stack.trial.passed',[]),('stack.gate.ready',False),('stack.source','0'*40),
           ('stack.build.binary_sha256','0'*64),('stack.trial.exit',1),('stack.test_sha256','0'*64)]
    for path,state in tests:
        altered=json.loads(json.dumps(r))
        node=altered['cases']
        keys=path.split('.')
        for k in keys[:-1]:node=node[k]
        assert node[keys[-1]]!=state
        node[keys[-1]]=state
        try:verify(altered)
        except AssertionError:continue
        raise ValueError('accepted altered case '+path)
    return len(tests)

if __name__=='__main__':
    result=obj('RUNS.json')
    print(json.dumps(dict(verify(result),altered_cases_refused=mutation_suite(result)),sort_keys=True,indent=2))
