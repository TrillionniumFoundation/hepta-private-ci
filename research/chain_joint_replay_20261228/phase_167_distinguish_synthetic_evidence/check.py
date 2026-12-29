"""Validate materialized Git blobs, external baseline, raw results and both recorded failures."""
from pathlib import Path
import json,hashlib,sys
p=Path(__file__).resolve().parent
q=Path(sys.argv[1]) if len(sys.argv)==2 else p
def read(x):return json.loads(x.read_bytes())
def need(x,k):
    if not x:raise ValueError(k)
def sha(b):return hashlib.sha256(b).hexdigest()
def match(path,m):
    data=path.read_bytes()
    need((len(data),sha(data))==(m["bytes"],m["sha256"]),path)
d=read(p/'delta166.json')
src='experiments/multimodal_output_portfolio/dirichlet_joint_20261228/'
need(d['total']==2 and d['newh']=='6bb85878eed3cacb0e1f11a18efcae0d610e734e','revision')
names=set()
for entry in d['files']:
    n=Path(entry['filename']).name
    need(entry['filename']==src+n and entry['status']=='added' and n not in names,'change')
    names.add(n)
    b=(q/n).read_bytes()
    need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==entry['sha'],n)
m=read(q/'ARTIFACTS_SHA256.json')
need(len(names)==19 and set(m['files'])==names-{'ARTIFACTS_SHA256.json'},'inventory')
for name,value in m['files'].items():match(q/name,value)
match(q/'robust_joint.py',m['baseline'])
reviews=read(p/'review-check.json')
need([x[0] for x in reviews]==[d['newh'],m['source_base_sha']] and all(x[1].startswith('GitHub API error 404') and x[2]==[] for x in reviews),'retrieval')
comparison=read(q/'cloud_comparison.json')
tables={}
core=[]
for platform in ['local','colab']:
    it=read(q/('qualification_'+platform+'.json'))
    need('public synthetic' in it['scope'] and len(it['commands'])==2 and all(z['returncode']==0 for z in it['commands']),'origin')
    need(it['runner_sha256']==m['actual_colab']['runner_sha256'],'runner digest')
    for name,h in it['source_sha256'].items():
        need(sha((q/Path(name).name).read_bytes())==h,'input identity')
    data=q/('results_'+platform+'.json')
    need(sha(data.read_bytes())==comparison['source_results_sha256'][data.name],'table digest')
    report=read(data)
    need(report.pop('runtime')==comparison[platform+'_runtime'] and report.pop('elapsed_seconds')==comparison[platform+'_experiment_elapsed_seconds'],'environment')
    core.append(report)
    raw=read(q/('oracle_diagnostics_'+platform+'.json'))
    need(len({(r['support'],r['case'])for r in raw})==len(raw)==32,'unique')
    not_selected=sum(not a['accepted'] for r in raw for a in r['attempts'])
    diffs=[abs(max(a['value'] for a in r['attempts'] if a['accepted'])-r['candidate_value'])for r in raw]
    measures=dict(problems=len(raw),nonaccepted_solver_attempts=not_selected,maximum_best_feasible_gap=max(diffs))
    need(measures==comparison['oracle_'+platform],'oracle '+platform)
    tests=(q/('tests_'+platform+'.log')).read_text()
    need(tests.count(' ... ok')==8 and 'Ran 8 tests' in tests and tests.strip().endswith('OK'),'tests')
    tables[platform]=dict(measures,tests=8,attempts=sum(len(r['attempts'])for r in raw))
need(core[0]==core[1] and comparison['scientific_fields_exact_equal'],'payload')
run=core[0]['adaptive_coverage']
need(run['trials']==256 and run['visits_per_trial']==4096 and run['failed_trial_indices']==[39,106,235]
     and run['anytime_family_failures']==3,'retained failures')
print(json.dumps(dict(head=d['newh'],git_blobs=len(names),manifest_matches=18,external_baseline=True,
     review_file='not retrieved at two listed refs',synthetic_only=True,original_failure_logs=[
     len(read(q/('oracle_'+tag+'_failure.json')))for tag in ['first','followup']],
     source_receipts_only=True,tests_rerun_here=False,solver_attempts=tables,
     scientific_fields_matched=len(core[0]),comparisons=len(core[0]['comparisons']),coverage=run,
     new_prospective_windows=0,production=False),sort_keys=True,indent=2))
