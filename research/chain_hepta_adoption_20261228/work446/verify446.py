"""Offline replay of the recorded projection identities and observed test outcomes."""
import hashlib
import json
from pathlib import Path

P=Path(__file__).resolve().parent
PINS={
    'diagnostic446.json':'1aad270ec516423e1eb8007357b80a2cab04f911dd9c2be0e9e1f8288e93798a',
    'inventory446.json':'7c987c55514978065365c3c10b4819af50eec7d60f0ebc708a90d809ce29f88d',
    'observed446.json':'f0b81173b8eabf580f828c37257fcc7b1f72babfa82d0a290ea6170b02ac3f09',
    'outside446.json':'e0d6d4428601c59192fe28cd477c9fa1fd3028ca0b5d408d027e98710315ab68'}
def check(ok):
    if not ok:
        raise ValueError('P446 projection or receipt changed')
def read(name):
    raw=(P/name).read_bytes()
    check(hashlib.sha256(raw).hexdigest()==PINS[name])
    return json.loads(raw)
def git(kind,b):
    return hashlib.sha1(f'{kind} {len(b)}\0'.encode()+b).hexdigest()
def tree(items):
    level={}
    for entry,oid in items.items():
        head,_,tail=entry.partition('/')
        if tail:
            level.setdefault(head, {})[tail]=oid
        else:
            level[head]=oid
    rows=[]
    for entry,obj in level.items():
        sub=isinstance(obj,dict)
        oid=tree(obj) if sub else obj
        mode='40000' if sub else '100644'
        rows.append((entry+'/'*sub,f'{mode} {entry}\0'.encode()+bytes.fromhex(oid)))
    return git('tree',b''.join(raw for _,raw in sorted(rows)))
def commit(tree_id,message,parent=None):
    actor='fixture <fixture@example.invalid> 978307200 +0000'
    parts=['tree '+tree_id]+(['parent '+parent] if parent else [])+[
        'author '+actor,'committer '+actor,'',message,'']
    return git('commit','\n'.join(parts).encode())
def main():
    base=read('observed446.json')
    outside=read('outside446.json')
    diagnostic=read('diagnostic446.json')
    blobs=read('inventory446.json')
    check({k:v for k,v in base.items() if k!='tests'}=={k:v for k,v in outside.items() if k!='tests'})
    tests=set(base['assertion_syntax'])
    n=sum(pair[0] for pair in base['assertion_syntax'].values())
    check(len(tests)==8 and n==29)
    files={k:(size,h) for k,size,h in base['files']}
    check(len(files)==39==base['required'] and len(blobs)==44 and set(files)<=set(blobs))
    check(sum(size==0 for size,h in files.values())==3==base['empty'])
    test=base['test_path']
    check(base['pins']['original']['blob']==blobs[test] and
          base['pins']['workflow']['blob']==blobs['.github/workflows/hcsn-numerics.yml'])
    parent=commit(tree({}),'previous')
    marker=git('blob',b'unselected fixture\n')
    git_versions=['git version 2.47.3','git version 2.56.1']
    profile=['full','shallow','shallow_detached_sparse','shallow_detached_sparse_partial']
    selector='test_actual_git_sparse_layout_and_old_omission'
    table={}
    for name,trial,extra in [('baseline',base,False),('one_unmaterialized_blob',outside,True)]:
        table[name]={}
        for label in ('original','candidate'):
            roster=dict(blobs)
            roster[test]=base['pins'][label]['blob']
            if extra:
                roster['unrelated/docs/anchor.txt']=marker
            oid=commit(tree(roster),'fixture',parent)
            observations=[r for r in trial['tests'] if r['version']==label]
            check([r['git'] for r in observations]==git_versions)
            success=passed=attempted=0
            for run in observations:
                check(run['projection_commit']==oid and [r['profile'] for r in run['rows']]==(profile[-1:] if extra else profile))
                for row in run['rows']:
                    check(row['source_unchanged'] and row['shallow']==(row['profile']!='full'))
                    check(row['history']==(1 if row['shallow'] else 2))
                    check(row['workflow_from_git']==row['detached']==('sparse' in row['profile']))
                    if extra:
                        check(row['omitted_blob']==marker and row['omitted_remains_unfetched'])
                    failed=extra and label=='original'
                    check(row['reported_ok']!=failed and row['rc']==int(failed) and row['clone128']==failed)
                    check(row['errors']==({selector:'ERROR'} if failed else {}))
                    check(row['passed']==sorted(tests-set(row['errors'])))
                    attempted+=1
                    success+=row['reported_ok']
                    passed+=len(row['passed'])
            table[name][label]=dict(local_projection=oid,invocations=attempted,passed_suites=success,
                                    checks=8*attempted,passed=passed)
    check([o['git'] for o in diagnostic]==git_versions)
    for entry in diagnostic:
        check(entry['projection_commit']==table['one_unmaterialized_blob']['original']['local_projection'])
        row,=entry['rows']
        check(row['rc']==128 and row['omitted_blob']==marker and row['omitted_remains_unfetched'])
        check(row['source_unchanged'] and row['detached'] and row['shallow'])
        check(any('could not fetch [OMITTED] from promisor remote' in msg for msg in row['stderr_markers']))
        check(any('lazy fetching disabled' in msg for msg in row['stderr_markers']))
    print(json.dumps(dict(commit=base['commit'],test_path=test,git_versions=git_versions,python=base['python'],
          candidate=base['pins']['candidate'],assertion_call_sites=n,tests=len(tests),
          required_input_bytes=sum(x[0] for x in files.values()),required_input_count=len(files),
          selected_without_stochastic=sum(not k.startswith('tools/hcsn/stochastic_renewal_20261229/') for k in files),
          observations=table,local_clone_diagnostics=len(diagnostic),hosted_cause_confirmed=False,
          hosted_candidate_verified=False,numerical_qualification_executed=False),indent=2,sort_keys=True))
if __name__=='__main__':
    main()
