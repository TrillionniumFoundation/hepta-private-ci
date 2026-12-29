"""Use the redacted event projection and both later selective receipts directly."""
from pathlib import Path
import hashlib,json,collections
P=Path(__file__).resolve().parent
T=P.parent/'typed_trace'
if not T.exists():T=P.parent/'bundle431/typed_trace'
def ck(ok,n):
    if not ok:raise ValueError(n)
def sha(b):return hashlib.sha256(b).hexdigest()
def load(n):return json.loads((T/n).read_bytes())
raw=(P/'source431.json').read_bytes()
ck(sha(raw)=='154f58573e46103503573787ca6ee8499d8903f424bac1d8319e43931924683c','recorded projection')
s=json.loads(raw)
ck(s['versions']==135 and s['total']==3308698 and not s['code'],'delta')
ck(len(s['logs'])==8 and s['hunks']==4 and not s['reran_after_format'],'scope')
ck([(t['stage'],t['rc'])for t in s['passage']]==[(t,0)for t in ['test','consumers','fix','fmt']],'order')
for k,name in [('old','tested'),('final','final')]:
    calc=b''.join(path.encode()+b'\0'+bytes(row[k]['sha256'],'ascii')+b'\n'for path,row in sorted(s['source'].items()))
    ck(sha(calc)==s[name],'set identity')
delta={}
plan=load('plan421.json')
for full,row in sorted(s['source'].items()):
    f=Path(full).name
    matched=plan['files'][f]
    ck(row['final']==dict(bytes=matched['size'],sha256=matched['sha256'])and row['blob']==matched['blob'],'compiled source')
    if row['final']!=row['old']:delta[f]=row['final']['bytes']-row['old']['bytes']
ck(delta=={'cell_update_typed_journal_tests.rs':739},'layout')
registered=load('native421.json')
native=load('verified421.json')
integration=load('verified424.json')
ck(sha((T/'native421.json').read_bytes())==native['receipt']==integration['library_receipt'],'shared receipt')
ck(sha((T/'native424.json').read_bytes())==integration['new_receipt'],'integration')
ck(integration['tree']==native['src']==plan['compiled_source'],'compiled tree')
ck(s['lib_listing']=={'sha256':registered['listing']['stdout_sha'],'bytes':registered['listing']['stdout_bytes']},'library roster')
events=s['passed']
ck(sorted(q[0] for q in events)==list(range(1,367)),'ordinals')
original={(m,token)for _,m,token,_ in events}
ck(len(original)==366 and s['summary']['passed']==366 and s['summary']['failed']==s['summary']['skipped']==0,'distinct')
latest=set()
for g in registered['groups'].values():
    ck(sorted(g['selected'])==sorted(g['test']['passed']) and g['complete'],'receipt')
    latest.update(('library',sha(name.encode()))for name in g['test']['passed'])
ck(len(latest)==108,'library')
latest.update((target,sha(name.encode()))for target,names in integration['selected'].items()for name in names)
ck(len(latest)==114 and latest<=original,'overlap')
def by_target(z):return dict(sorted(collections.Counter(k for k,v in z).items()))
print(json.dumps(dict(upstream_commit=s['commit'],base=s['base'],target=s['final'],tested=s['tested'],
       selected_tree=native['src'],archive_tests=len(original),archive_groups=by_target(original),
       runner_reported_binaries=s['summary']['binaries'],labels_with_passes=len(by_target(original)),
       unique_rechecked=len(latest),overlap=len(latest&original),after_only=len(latest-original),
       archived_only=len(original-latest),archived_only_groups=by_target(original-latest),
       unique_union=len(original|latest),format_delta=delta,rerun_upstream=s['reran_after_format'],
       locked_consumer_compile_rc=s['passage'][1]['rc'],full_workspace_verified=False),indent=2,sort_keys=True))
