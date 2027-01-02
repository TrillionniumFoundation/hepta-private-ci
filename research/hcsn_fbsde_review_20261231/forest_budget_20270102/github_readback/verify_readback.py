"""Independent Actions original readback verification; never runs science or writes Git."""
from pathlib import Path
import hashlib,json,math
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[3]
PREFIX='tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_20270102/runs/github_v1'
ROOT=REPO/PREFIX
REPOSITORY='TrillionniumFoundation/hepta-private-ci'
COMMIT='173981a582ac9990a39440c8823e7fa51cb74355'
RUN=53278052494
JOB=164994091440

def read(path):
    return json.loads(path.read_text(),parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def git_blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

manifest=read(HERE/'GIT_ORIGINALS_MANIFEST.json')
expected=read(HERE/'INITIAL_READBACK_EVIDENCE.json')['expected_source_freeze']['sha256']
checks=[]
def check(name,ok,details=None,category='integrity'):
    checks.append(dict(name=name,passed=bool(ok),details=details,category=category))
check('manifest.repository',manifest.get('repository')==REPOSITORY)
check('manifest.source_commit',manifest.get('source_commit')==COMMIT)
check('manifest.run',str(manifest.get('run_id'))==str(RUN))
check('manifest.attempt',manifest.get('run_attempt')==1)
check('manifest.branch_not_updated',manifest.get('branch_updated') is False)
paths=[r['path'] for r in manifest['files']]
check('manifest.unique_paths',len(set(paths))==len(paths))
check('manifest.total_bytes',manifest.get('bytes')==sum(r['bytes'] for r in manifest['files']))
verified=[];documents={};entries=[]
for row in manifest['files']:
    path=Path(row['path'])
    allowed=not path.is_absolute() and '..' not in path.parts
    check('path.'+str(path),allowed)
    if not allowed:continue
    local=ROOT/path
    if not local.is_file():
        check('present.'+str(path),False);continue
    raw=local.read_bytes()
    actual=dict(path=path.as_posix(),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=git_blob(raw))
    verified.append(actual)
    for key in ('bytes','sha256','git_blob'):check(str(path)+'.'+key,actual[key]==row[key],dict(expected=row[key],actual=actual[key]))
    if path.suffix=='.json':documents[path.name]=read(local)
    entries.append(dict(path=PREFIX+'/'+path.as_posix(),mode='100644',type='blob',sha=row['git_blob']))
required=['SUMMARY.json','CHECKS.json','SMALL_CASES.json','LARGE_CASES.json','GUARDS.json','ROOT_FITS.json','BOUNDARIES.json','BENCHMARK.json','SOURCE_BEFORE.json','SOURCE_AFTER.json','SOURCE_FREEZE.json','PROTOCOL.json','CI_ENVIRONMENT.json']
for name in required:check('required.'+name,name in documents)
summary=documents.get('SUMMARY.json',{})
protocol=documents.get('PROTOCOL.json',{})
for name in ('SOURCE_BEFORE.json','SOURCE_AFTER.json'):
    check(name+'.frozen_source',documents.get(name)==expected)
check('SOURCE_FREEZE.frozen_source',documents.get('SOURCE_FREEZE.json',{}).get('sha256')==expected)
check('SUMMARY.frozen_source',summary.get('source_sha256')==expected)
if 'PROTOCOL.json' in documents:check('protocol.frozen_bytes',hashlib.sha256((ROOT/'PROTOCOL.json').read_bytes()).hexdigest()==expected['forest_budget_20270102/PROTOCOL.json'])
ci=documents.get('CI_ENVIRONMENT.json',{})
check('CI.source_commit',ci.get('source_commit')==COMMIT)
check('CI.run',str(ci.get('run_id'))==str(RUN))
check('CI.attempt',str(ci.get('attempt'))=='1')
check('CI.publisher',ci.get('publisher_git_blob')=='2e15ca9724e8ae48ab05818de72debd0641fdef4')
for key in ('model_calls','training_updates','task_episodes'):check('CI.'+key,ci.get(key)==0)
observed=documents.get('CHECKS.json',[])
recomputed=[]
for row in observed:
    a,e=row['actual'],row['expected']
    relative='.rare.' in row['name'] or '.tiny_control.' in row['name'] or row['name'].endswith(('.tiny_original_value','.tiny_incremental_cost'))
    if type(e) in (str,bool) or e is None:error=0.0 if a==e else 1.0
    else:
        denominator=abs(e) if relative else 1+abs(e)
        error=(0.0 if a==0 else math.inf) if denominator==0 else abs(a-e)/denominator
    serialized=error if math.isfinite(error) else 'nonfinite'
    correct=row.get('error')==serialized and row.get('passed')==(error<=row['tolerance'])
    recomputed.append(dict(name=row['name'],record_consistent=correct,error=serialized,passed=error<=row['tolerance']))
check('CHECKS.recomputed_records',all(x['record_consistent'] for x in recomputed))
check('SUMMARY.assertion_count',summary.get('counts',{}).get('assertions')==len(observed))
check('SUMMARY.schema',summary.get('schema')=='hcsn_forest_shared_budget_frozen_v4')
check('PROTOCOL.schema',protocol.get('schema')=='hcsn_forest_shared_budget_frozen_v4')
check('science.summary_passed',summary.get('status')=='passed' and summary.get('error') is None,summary.get('error'),'science')
check('science.all_assertions_passed',all(x['passed'] for x in recomputed),None,'science')
completed=summary.get('completed',{})
for field,name,key in [('small','SMALL_CASES.json','small_cases'),('large','LARGE_CASES.json','large_cases'),('guards','GUARDS.json','guards')]:
    values=documents.get(name,[]);declared=protocol.get(key,[])
    check('SUMMARY.completed.'+field,completed.get(field)==len(values))
    check('science.complete.'+field,[r['id'] for r in values]==[r['id'] for r in declared],None,'science')
check('science.guard_exceptions',all(r.get('exception') in ('ValueError','ArithmeticError') and bool(r.get('message')) for r in documents.get('GUARDS.json',[])),None,'science')
for field,name in [('root_fits','ROOT_FITS.json'),('benchmarks','BENCHMARK.json')]:check('SUMMARY.completed.'+field,completed.get(field)==len(documents.get(name,[])))
large_sizes=[len(r['candidate']['cells']) for r in documents.get('LARGE_CASES.json',[])]
failures=[x for x in checks if not x['passed']]
report=dict(schema='hcsn.forest-budget.github-readback.v1',observed_utc=datetime.now(timezone.utc).isoformat(),repository=REPOSITORY,run_id=RUN,job_id=JOB,source_commit=COMMIT,rerun_requested=False,branch_updated=False,original_integrity_passed=all(x['passed'] for x in checks if x['category']=='integrity'),science_passed=all(x['passed'] for x in checks if x['category']=='science'),scientific_status=summary.get('status'),original_file_count=len(verified),original_bytes=sum(x['bytes'] for x in verified),counts=summary.get('counts'),completed=completed,large_sizes=large_sizes,checks=checks,failures=failures,verified_files=verified,failed_science_records=[x for x in recomputed if not x['passed']],maximum_scaled_error=summary.get('maximum_scaled_error'))
(HERE/'READBACK_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
(HERE/'GIT_TREE_ENTRIES.json').write_text(json.dumps(entries,indent=2)+'\n')
(HERE/'RECOMPUTED_CHECK_RECORDS.json').write_text(json.dumps(recomputed,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('checks','verified_files','failed_science_records')},indent=2))
