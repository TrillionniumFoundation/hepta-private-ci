from pathlib import Path
import os,json,hashlib,subprocess,tarfile,re
cfg=json.loads("{\"parent\":\"430df8c02ac69f7f9c0118ec0aafc26bebabbade\",\"root\":\"/private/tmp/hepta-9a-root-d01ae8c518bc-v2\",\"package\":\"/private/tmp/hepta-published-parent-d01ae8c518bc/published-parent-9a-evidence-v1\",\"archive\":\"/private/tmp/hepta-published-parent-d01ae8c518bc/PUBLISHED_PARENT_9A_EVIDENCE_20261221.tar.gz\",\"archiveBytes\":2420288,\"archiveSha\":\"b0305246f6bc64bf737ded40856565fcc4258419794fbb24cb80ee716746c9ff\",\"manifestSha\":\"80a35484bf762ced24f7b49220855ac447d57d63d6e6a167c3499ba5e8e824d4\",\"sourceSha\":\"bbbdbbeabb0d5278a63f22e1a2c1924aaa448779bddb663c862903a2ff3dfdb9\",\"inventorySha\":\"228ed3829f223e6ba63c590d6cf69fb7e6385e97f19aea488caae00158d25201\",\"patchSha\":\"ab8a714f2c0b955c5385b8b1241fbc16446730c4b215f3e1d76f228ad0f5295b\",\"codex\":\"c08390009d692f44e1f194abfd721649198aba5d\"}")
p=Path(cfg['package']);out=Path(cfg['root']);out.mkdir(exist_ok=False)
pub=Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
def need(v,m):
 if not v:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):return (p/n).read_bytes()
def load(n):return json.loads(read(n))
raw=Path(cfg['archive']).read_bytes()
need(len(raw)==cfg['archiveBytes'] and sha(raw)==cfg['archiveSha'],'archive identity')
need(sha(read('MANIFEST.json'))==cfg['manifestSha'],'package manifest identity')
mf=load('MANIFEST.json');members={x['path']:x for x in mf['files']}
need(len(members)==len(mf['files'])==61,'manifest count and uniqueness')
for n,row in members.items():
 need(not Path(n).is_absolute() and '..' not in Path(n).parts,'unsafe manifest path')
 b=read(n);need(len(b)==row['bytes'] and sha(b)==row['sha256'],'manifest '+n)
expected=set(members)|{'MANIFEST.json'}
with tarfile.open(cfg['archive'],'r:gz') as t:
 ms=t.getmembers();need(len(ms)==len(expected) and len({m.name for m in ms})==len(ms),'tar count')
 pref=p.name+'/' if all(m.name.startswith(p.name+'/') for m in ms) else ''
 need({m.name.removeprefix(pref) for m in ms}==expected,'tar names')
 for m in ms:
  need(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts,'unsafe tar member')
  need(t.extractfile(m).read()==read(m.name.removeprefix(pref)),'tar bytes '+m.name)
need(sha(read('FINAL_SOURCE_MANIFEST.json'))==cfg['sourceSha'],'final source identity')
need(sha(read('FINAL_FULLTREE_INVENTORY.json'))==cfg['inventorySha'],'full inventory identity')
sf=load('FINAL_SOURCE_MANIFEST.json');inventory=load('FINAL_FULLTREE_INVENTORY.json')
source={x['path']:x for x in inventory['entries']};need(len(source)==len(inventory['entries'])==13590,'full source count')
need(inventory['codex_tree']==sf['final_codex_tree']==cfg['codex'],'final codex binding')
final={x['path']:x for x in sf['final_files']};tested={x['path']:x for x in sf['tested_files']}
need(len(final)==len(tested)==9 and set(final)==set(tested),'exact nine paths')
paths=sorted(final)
for n in paths:
 b=read('code/'+n);a=read('pre-mechanical/code/'+n)
 need(len(b)==final[n]['bytes'] and sha(b)==final[n]['sha256']==source[n]['sha256'],'final '+n)
 need(len(a)==tested[n]['bytes'] and sha(a)==tested[n]['sha256'],'tested '+n)
 need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==source[n]['blob'],'final blob '+n)
e=os.environ.copy();e.update(GIT_DIR=str(pub/'repo.git'),GIT_WORK_TREE=str(pub/'payload'),GIT_INDEX_FILE=str(out/'installation.index'),GIT_NO_LAZY_FETCH='1',GIT_ALTERNATE_OBJECT_DIRECTORIES='/private/tmp/hepta-source-closure-deps-d01ae8c518bc/repo.git/objects')
def git(a):
 q=subprocess.run(['/usr/bin/git']+a,env=e,cwd=pub/'payload',capture_output=True,timeout=90)
 need(q.returncode==0,repr((a,q.returncode,q.stderr.decode(errors='replace'))))
 return q.stdout
def entries(tree):
 d={}
 for row in git(['ls-tree','-rz',tree]).split(b'\0'):
  if row:
   a,n=row.split(b'\t',1);mode,typ,h=a.decode().split();d[n.decode()]={'mode':mode,'type':typ,'blob':h}
 return d
need(git(['rev-parse','refs/heads/trace-recovery-candidate']).decode().strip()==cfg['parent'],'publisher parent')
need(git(['rev-parse',cfg['parent']+':codex-rs']).decode().strip()=='0040786aab89b22d17cdd5331437fe5abdd838ad','base codex')
need(sha(read('published-parent-9a.patch'))==cfg['patchSha'],'patch identity')
base=entries(cfg['parent']);git(['read-tree',cfg['parent']])
git(['apply','--cached','--check',str(p/'published-parent-9a.patch')]);git(['apply','--cached',str(p/'published-parent-9a.patch')])
git(['diff','--cached','--check',cfg['parent']])
need(sorted(git(['diff','--cached','--name-only',cfg['parent']]).decode().splitlines())==paths,'patch paths')
tree=git(['write-tree']).decode().strip();actual=entries(tree)
need(git(['rev-parse',tree+':codex-rs']).decode().strip()==cfg['codex'],'installed codex')
codex={n:x for n,x in source.items() if n.startswith('codex-rs/')}
need(len(codex)==10461 and set(codex)=={n for n in actual if n.startswith('codex-rs/')},'codex membership')
aux=['AGENTS.md','justfile','scripts/run-nextest.py','scripts/just-shell.py','scripts/format.py','scripts/test_hepta_cell_population.py']
for n in list(codex)+aux:need(actual[n]=={k:source[n][k] for k in ('mode','type','blob')},'source map '+n)
need(sum(n not in base for n in paths)==5,'new paths')
for row in sf['unchanged_guards']:
 n=row['path'];need(actual[n]==base[n] and sha(git(['show',tree+':'+n]))==row['sha256'],'unchanged guard '+n)
pat=re.compile(r'^\s*(?:TRY\s+\d+\s+)?(PASS|FAIL|SKIP)\s+\[[^\]]*\]\s+(?:\([^)]*\)\s+)?(.+?)\s*$')
cases={};gates=[]
for gate,pass_count,skip_count in [('initial-v1',37,2),('ledger-v1',129,1)]:
 start=load('gates/'+gate+'/START.json');result=load('gates/'+gate+'/RESULT.json')
 need({x['path']:x for x in start['files']}==tested,'gate source '+gate)
 need(start['command'][0:2]==['/opt/homebrew/bin/just','test'] and result['exit_code']==0,'normal test '+gate)
 log=read('gates/'+gate+'/combined.log')
 need(len(log)==result['raw_log_bytes'] and sha(log)==result['raw_log_sha256'],'gate log '+gate)
 status={}
 for lineno,line in enumerate(log.decode().splitlines(),1):
  m=pat.match(re.sub(r'\x1b\[[0-9;]*m','',line))
  if m:
   state,name=m.groups();need(name not in status,'unexpected repeated case '+name)
   status[name]={'case':name,'state':state,'line':lineno,'gate':gate}
 need(sum(x['state']=='PASS' for x in status.values())==pass_count,'pass count '+gate)
 need(sum(x['state']=='SKIP' for x in status.values())<=skip_count and all(x['state']!='FAIL' for x in status.values()),'unexpected skip or failure '+gate)
 clean=re.sub(r'\x1b\[[0-9;]*m','',log.decode())
 summary_pattern=rf'Summary\s+\[[^\]]*\]\s+{pass_count} tests run: {pass_count} passed(?: \(\d+ slow\))?, {skip_count} skipped'
 need(re.search(summary_pattern,clean) is not None,'exact summary pass/skip '+gate)
 cases.update(status);gates.append({'gate':gate,'command':start['command'],'pass':pass_count,'skip':skip_count,'raw_log_sha256':sha(log),'wall_seconds':result['wall_seconds']})
testsrc=read('pre-mechanical/code/codex-rs/hepta-agentd/tests/support/shared_ridge_parent.rs').decode()
newnames=re.findall(r'#\[tokio::test\]\s*async fn (\w+)\(',testsrc)
need(len(newnames)==8 and all(any(n.endswith('::'+name) and row['state']=='PASS' for n,row in cases.items()) for name in newnames),'eight actual new test names')
for gate in ['fix-v1','fmt-v1']:
 st=load('gates/'+gate+'/START.json');res=load('gates/'+gate+'/RESULT.json')
 need({x['path']:x for x in st['files']}==tested,'mechanical start source '+gate)
 need(res['exit_code']==0,'mechanical gate '+gate)
 need(sha(read('gates/'+gate+'/combined.log'))==res['raw_log_sha256'],'mechanical log '+gate)
afterfix={x['path']:x for x in load('gates/fix-v1/AFTER.json')}
need({n:afterfix[n] for n in paths}==tested,'fix touched requested code')
need({x['path']:x for x in load('gates/fmt-v1/AFTER.json')}==final,'format final map')
fmt=Path('/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin/rustfmt')
need(sha(fmt.read_bytes())=='d3bf25e0aef37bbe0951090017f8c1f913cf5ac50e8108747c6e704c2ac1f8b9','rustfmt binary')
fmtroot=out/'mechanical-replay';(fmtroot/'codex-rs').mkdir(parents=True)
config=git(['show',cfg['parent']+':codex-rs/rustfmt.toml']);(fmtroot/'codex-rs/rustfmt.toml').write_bytes(config)
replays=[]
for n in paths:
 dest=fmtroot/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(read('pre-mechanical/code/'+n))
 args=[str(fmt),'--edition','2024','--config','imports_granularity=Item,skip_children=true','--',str(dest)]
 cwd=fmtroot.joinpath(*Path(n).parts[:2])
 q=subprocess.run(args,cwd=cwd,capture_output=True,timeout=30)
 need(q.returncode==0 and dest.read_bytes()==read('code/'+n),'mechanical replay '+n)
 replays.append({'path':n,'changed':tested[n]!=final[n],'exit_code':q.returncode,'stderr':q.stderr.decode()})
need(sum(x['changed'] for x in replays)==6,'six formatting-only paths')
report={'schema':'hepta.published-parent.root-independent-check.v1','parent':cfg['parent'],'source_only_tree':tree,'codex_tree':cfg['codex'],'archive_sha256':cfg['archiveSha'],'archive_members':len(expected),'manifest_files_checked':len(members),'source_manifest_sha256':cfg['sourceSha'],'full_inventory_sha256':cfg['inventorySha'],'full_inventory_paths':len(source),'all_codex_entries_checked':len(codex),'auxiliary_entries_checked':aux,'code_map_mismatches':0,'changed_source_paths':paths,'new_paths':5,'normal_gates':gates,'new_test_names':newnames,'tested_files_match_gate_start':True,'scoped_fix_requested_code_changes':0,'exact_rustfmt_replay':replays,'rustfmt_sha256':sha(fmt.read_bytes()),'rustfmt_config_sha256':sha(config),'functional_reruns':0,'publisher_index_or_ref_mutated':False,'platform':'macOS arm64','installed_parent_claimed':False,'descendant_fit_or_publication_enabled':False}
for name,obj in [('ROOT_INSTALLATION_CHECK.json',report),('ROOT_FUNCTIONAL_CASES.json',list(cases.values()))]:
 b=(json.dumps(obj,indent=2,ensure_ascii=False)+'\n').encode();(out/name).write_bytes(b)
print(json.dumps({'result':'PASS','root':str(out),'report_sha256':sha((out/'ROOT_INSTALLATION_CHECK.json').read_bytes()),'case_ledger_sha256':sha((out/'ROOT_FUNCTIONAL_CASES.json').read_bytes()),'source_only_tree':tree,'codex_entries':len(codex),'source_paths':len(paths),'normal_pass':[37,129],'new_tests':8,'exact_rustfmt_files':len(replays),'functional_reruns':0,'publisher_unchanged':True},indent=2))
