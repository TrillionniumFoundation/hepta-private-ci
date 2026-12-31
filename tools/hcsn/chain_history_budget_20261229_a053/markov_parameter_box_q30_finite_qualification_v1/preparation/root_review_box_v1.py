"""Read-only input and resource reconciliation; no candidate import or execution."""
import ast, hashlib, json, os, stat, sys
from pathlib import Path
ROOT = Path('/tmp/a053-markov-box-qualification-v1')
OUT = Path('/workspace/scratch/a05362eb1284/markov_box_recovery_v1')
def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
def read(p):
    a = p.lstat()
    assert stat.S_ISREG(a.st_mode) and not p.is_symlink()
    raw = p.read_bytes()
    b = p.lstat()
    assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) == (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns)
    return raw
checks = []
def need(name, value):
    checks.append({'name': name, 'passed': bool(value)})
    assert value, name
raw = read(ROOT/'RUN_PLAN_V1.json')
need('exact reviewed plan', pin(raw) == {'bytes':6160, 'sha256':'3fd53f4ca476522cd8e488e5c5c8d9bd91c0aa20011e2eff31886808035a16a2'})
plan=json.loads(raw)
for name, expected in plan['inputs'].items():
    body = read(ROOT/name)
    need('full input '+name, pin(body)==expected)
    if name.endswith('.py'):
        ast.parse(body.decode())
ip=plan['interpreter']
need('full interpreter', pin(read(Path(ip['path']))) == {'bytes':ip['bytes'], 'sha256':ip['sha256']})
args=json.loads(read(ROOT/'EXECUTION_ARGUMENTS_V1.json'))
need('exact supervisor argv', args['argv'] == [ip['path'],'-I','-B',str(ROOT/'run_box_qualification_supervised_v1.py'),'--plan',str(ROOT/'RUN_PLAN_V1.json'),'--plan-sha256',pin(raw)['sha256']])
need('fresh unique output namespace', not Path(plan['output_root']).exists())
need('single launch and no retry', plan['maximum_candidate_launches']==1 and plan['retries']==0)
need('same resource limits', plan['limits']['child_as_bytes']==536870912 and plan['limits']['child_cpu_seconds']==[30,35] and plan['limits']['child_wall_seconds']==45 and plan['limits']['supervisor_wall_seconds']==60 and plan['limits']['file_bytes']==16777216 and plan['limits']['transition_output_bytes']==8388608)
need('fixed scientific counts', plan['expected_counts']['tracks']==16 and plan['expected_counts']['transitions']==116 and plan['expected_counts']['truth_posterior_checks']==228 and plan['expected_counts']['risk_comparisons']==456 and plan['expected_counts']['expected_rejections']==52)
need('no excluded scope', plan['V1_algorithm_calls']==0 and not plan['parameter_coverage_calibrated'])
result={
 'schema':'a053.markov-box.root-static-review-and-execution-approval.v1',
 'status':'APPROVED_ONE_EXACT_FROZEN_FINITE_FUNCTIONAL_RUN',
 'reviewer':'root', 'checks':checks, 'passed':len(checks), 'failed':0,
 'plan_pin':pin(raw), 'argv':args['argv'], 'cwd':args['cwd'],
 'maximum_launches':1, 'retry':0, 'candidate_imports':0, 'reference_imports':0,
 'reviewed_source':['markov_parameter_box_q30_v1.py','box_reference_v1.py','qualify_markov_box_v1.py','run_box_qualification_supervised_v1.py','owned_children_v3.py','freeze_box_inputs_v1.py','freeze_box_plan_v1.py'],
 'reviewed_math':['bilinear rectangular transition endpoints','monotone Bayes interval and outward Q30 rounding','binary ratio intermediate bound below 2**63','same-information conditional risk','strictly crossing p=1/2 fallback and one-sided midpoint distinction','external true-parameter and restored-state coverage premises'],
 'reference_independence':'unnormalized joint-weight posterior, centered sign-partition interval multiplication, odds Bayes, direct Fraction rounding, separate reference state',
 'limits':plan['limits'], 'scope':plan['qualifies'], 'does_not_qualify':plan['does_not_qualify'],
 'execution_requirement':'preserve original tool receipt, child and controller final outputs, complete source pins; any failure stops without automatic replay or changed input or budget',
 'source_only_at_review':True,
 'resource_scope':'per-process address-space limits; no aggregate cgroup claim',
 'review_uses_existing_user_authorization':True
}
OUT.mkdir(exist_ok=True)
payload=(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
target=OUT/'ROOT_BOX_FINITE_EXECUTION_APPROVAL_V1.json'
with target.open('xb') as stream:
    stream.write(payload)
print(json.dumps({'file':str(target),'pin':pin(payload),'passed':len(checks),'candidate_imports':0,'reference_imports':0}))
