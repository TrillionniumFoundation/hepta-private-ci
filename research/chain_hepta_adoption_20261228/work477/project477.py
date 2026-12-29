"""Read-only comparison of the locally retained inputs, ASTs and archived observations."""
import ast
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
PREV = ROOT/'work446'
HEAD = ROOT/'local467'
AREA = Path('research/cell_system_review_20261229/ci_input_v2/followup_run_52496722335')
SPARSE = 'test_actual_git_sparse_layout_and_old_omission'
def sha(b):
    return hashlib.sha256(b).hexdigest()
def blob(b):
    return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
def ck(v):
    if not v:
        raise ValueError('projection changed')
def load(p):
    return json.loads(p.read_bytes())

def syntax(raw):
    methods={}
    for f in ast.walk(ast.parse(raw)):
        if not isinstance(f,ast.FunctionDef):
            continue
        if f.name!=SPARSE:
            methods[f.name]=sha(ast.dump(f).encode())
        else:
            # Local name of the destination changed in one original assertion.
            calls=sorted([n for n in ast.walk(f) if isinstance(n,ast.Call) and
                          isinstance(n.func,ast.Attribute) and n.func.attr.startswith('assert')],
                         key=lambda n:n.lineno)
            sites=[]
            for c in calls:
                original=sha(ast.dump(c).encode())
                for v in ast.walk(c):
                    if isinstance(v,ast.Name) and v.id=='checkout':
                        v.id='destination'
                sites.append([c.lineno,original,sha(ast.dump(c).encode())])
            commands={}
            for c in ast.walk(f):
                if isinstance(c,ast.List) and len(c.elts)>1 and getattr(c.elts[0],'value',None)=='git':
                    commands[str(c.lineno)]=c.elts[1].value
    return dict(unchanged=methods,sparse_sites=sites,commands=commands)

def apply_patch(old,patch):
    h=patch.splitlines(keepends=True)
    ck(h[4].startswith(b'@@ -126,24 +126,41 @@'))
    block=h[5:]
    ck(all(line[:1] in (b'+',b'-',b' ') for line in block))
    a=b''.join(r[1:] for r in block if r[:1]!=b'+')
    b=b''.join(r[1:] for r in block if r[:1]!=b'-')
    lines=old.splitlines(keepends=True)
    ck(a==b''.join(lines[125:149]) and len(b.splitlines())==41)
    return b''.join(lines[:125])+b+b''.join(lines[149:]),[sum(r[:1]==t for r in block) for t in [b'+',b'-']]

def compact(trial):
    for s in trial['tests']:
        for row in s['rows']:
            row['passed']=[sorted(trial['assertion_syntax']).index(n) for n in row['passed']]
    return trial['tests']

def main():
    index=HEAD/'index.json'
    ck(sha(index.read_bytes())=='96cba9e432f1e6690e2a675555a1a6f3b7c90d99750c5d843c1926ab5a2facf6')
    idx={r['path']:r for r in load(index)}
    project=PREV/'run446.py'
    ck(sha(project.read_bytes())=='2eb9d9b231e7b4c7815f3d42a8de940cff59ed8b146195fd8150f9a616df57ed')
    p=runpy.run_path(str(project))
    inputs,fixed=p['inventory']()
    test=p['TEST']
    item=HEAD/AREA
    manifest=load(item/'EVIDENCE_MANIFEST.json')
    frozen=load(item/'SOURCE_FREEZE.cloud.json')
    status=load(item/'OBSERVED_STATUS.json')
    names={r['path']:r for r in manifest['files']}
    man=str(AREA/'EVIDENCE_MANIFEST.json')
    ck(set(names)|{man}=={k for k in idx if k.startswith(str(AREA)+'/') or k==test})
    identities={}
    for path in sorted(set(names)|{man}):
        b=(HEAD/path).read_bytes()
        ck((len(b),blob(b))==(idx[path]['size'],idx[path]['sha']))
        if path!=man:
            m=names[path]
            ck([m[k] for k in ('sha256','git_blob','bytes','lines')]==[sha(b),blob(b),len(b),len(b.splitlines())])
        identities[Path(path).name]=[sha(b),blob(b),len(b),len(b.splitlines())]
    for r in manifest['readback_verified']:
        ck(r['passed'] and all(names[r['path']][k]==r[k] for k in ('sha256','git_blob','bytes')))
    for r in [frozen['source_before'],frozen['candidate'],frozen['patch'],status['source_change']]:
        ck(all(r[k]==names[r['path']][k] for k in ('sha256','git_blob','bytes','lines')))
    old=inputs[test]
    ck(old==(item/'SOURCE_BEFORE.txt').read_bytes())
    new=(HEAD/test).read_bytes()
    applied,changes=apply_patch(old,(item/'SOURCE.patch').read_bytes())
    ck(applied==new and changes==[33,16] and frozen['changed_lines']==manifest['candidate_changed_lines'])
    ck(frozen['base_main']==manifest['source_base'] and frozen['owned_paths_unchanged_through']==manifest['owned_paths_unchanged_through'])
    ck(not manifest['original_local_source_freeze_recovered'] and manifest['scientific_reruns']==0)
    ck(manifest['unavailable_original_local_items']==status['unavailable_local_items'])
    # Only emit individual historical statuses. Do not preserve host paths or raw logs.
    run=load(item/'RUN.json')
    job,=load(item/'JOBS.json')['jobs']
    artifacts=load(item/'ARTIFACTS.json')
    log=(item/'JOB.log').read_text()
    st=status['failed_run']
    ck(st['id']==job['run_id']==run['id']==manifest['failed_run'] and st['job_id']==job['id'])
    ck(manifest['failed_head']==st['head_sha']==run['head_sha']==job['head_sha']==p['REV'])
    ck(st['conclusion']==run['conclusion']==job['conclusion']=='failure' and run['run_attempt']==job['run_attempt']==1)
    ck(st['artifacts']==artifacts['total_count']==len(artifacts['artifacts'])==0)
    ck([s['name'] for s in job['steps'] if s['conclusion']=='failure']==[st['failed_step']])
    results=dict(re.findall(r'(test_\w+) \(renewal_inputs_tests\.RenewalInputTests\.\w+\) \.\.\. (ok|ERROR)',log))
    ck(results=={k:'ERROR' if k==SPARSE else 'ok' for k in p['assertions'](old)})
    ck(all(v in log for v in ('Ran 8 tests','FAILED (errors=1)','line 131','returned non-zero exit status 128',
                               "'git', 'clone', '--shared', '--no-checkout'",'--filter=blob:none','--depth=1','sparse-checkout',
                               'git version 2.56.1','No files were found')))
    saved=load(item/'tool_receipts/001_original_input_regressions.exec.json')
    ck(saved['exit_code']==0 and 'Ran 8 tests' in saved['output'] and saved['output'].count(' ... ok')==8)
    ck(not any(status[k] for k in ('scientific_runs','training_runs','rust_runs','published_ci_pass_claimed')))
    prior={k:sha((PREV/k).read_bytes()) for k in ['inventory446.json','observed446.json','outside446.json','run446.py']}
    original,outside=[load(PREV/k) for k in ('observed446.json','outside446.json')]
    ck({k:v for k,v in original.items() if k!='tests'}=={k:v for k,v in outside.items() if k!='tests'})
    variants={'original':old,'candidate':(PREV/'renewal_inputs_tests.py').read_bytes(),'upstream':new}
    for key,b in list(variants.items())[:2]:
        ck(blob(b)==original['pins'][key]['blob'] and sha(b)==original['pins'][key]['sha256'])
    ck({k:blob(b) for k,b in inputs.items()}==load(PREV/'inventory446.json'))
    ck({k:h for k,sz,h in original['files']}==fixed)
    output=dict(commit='0cf0e50c5e23de71cc0afc6edaeb5d83e33ec47d',index_sha256=sha(index.read_bytes()),
        delta_entries=len(idx),identities=identities,manifest_file_count=manifest['file_count'],
        readback_count=len(manifest['readback_verified']),unavailable_count=len(status['unavailable_local_items']),
        archive_source_base=frozen['base_main'],archive_reviewed_through=frozen['owned_paths_unchanged_through'],
        applied_sha256=sha(applied),changes=changes,preflight=original['pins']['preflight'],workflow=original['pins']['workflow'],
        test_path=test,prior_receipts=prior,python=original['python'],reference_pins=original['pins'],
        methods={k:syntax(v) for k,v in variants.items()},sites={k:p['assertions'](v) for k,v in variants.items()},
        fixture={k:[blob(v),len(v),k in fixed] for k,v in inputs.items()},
        strict_prior=[compact(original),compact(outside)],
        archived_run=dict(run=run['id'],head=run['head_sha'],job=job['id'],git='2.56.1',
            steps={str(r['number']):r['conclusion'] for r in job['steps']},tests=results,artifacts=st['artifacts'],
            command=['clone',131,128],lazy_fetch_diagnostic_in_log='lazy fetching disabled' in log,
            env_marker_in_log='GIT_NO_LAZY_FETCH' in log,local_summaries=status['local_results'],
            preserved_old_materialized=saved['output'].count(' ... ok')))
    print(json.dumps(output,sort_keys=True,separators=(',',':')))
if __name__=='__main__':
    main()
