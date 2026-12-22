
from pathlib import Path
import os,json,hashlib,subprocess,tarfile,re
cfg=json.loads("{\"parent\":\"8e68756161134c6bb2b37e9c1b11ed0c773a14a0\",\"src\":\"/private/tmp/hepta-ridge-joint-test-d01ae8c518bc/main-combination-delivery-v2\",\"archiveSha\":\"71db3d1faed6504e671a07cba93d1d788e7ef5c95ac78170c3bf996bfbfa850c\",\"archiveBytes\":3509445,\"patchSha\":\"3048c6afa7e54b9b07ae1b28f84c65f5e70f0d92d49d1a50fdc8bb189ca78667\",\"sourceSha\":\"c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3\",\"codex\":\"0040786aab89b22d17cdd5331437fe5abdd838ad\"}")
p=Path(cfg['src']);pub=Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
out=Path('/private/tmp/hepta-main-combination-root-d01ae8c518bc-v3');out.mkdir(exist_ok=False)
def need(v,m):
 if not v:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):return (p/n).read_bytes()
archive=p.with_suffix('.tar.gz');raw=archive.read_bytes()
need(len(raw)==cfg['archiveBytes'] and sha(raw)==cfg['archiveSha'],'archive identity')
manifest=json.loads(read('package-manifest.json'));members={x['path']:x for x in manifest['files']}
need(len(members)==len(manifest['files'])==253,'manifest count/uniqueness')
for n,row in members.items():
 b=read(n);need(len(b)==row['bytes'] and sha(b)==row['sha256'],'manifest '+n)
expected=set(members)|{'package-manifest.json','CHECKSUMS.sha256'}
with tarfile.open(archive,'r:gz') as t:
 ms=t.getmembers();prefix=p.name+'/'
 need(len(ms)==len(expected) and len({m.name for m in ms})==len(ms),'tar count')
 need({m.name.removeprefix(prefix) for m in ms}==expected,'tar set')
 for m in ms:
  need(m.isfile() and m.name.startswith(prefix) and '..' not in Path(m.name).parts and not m.name.startswith('/'),'tar unsafe')
  need(t.extractfile(m).read()==read(m.name.removeprefix(prefix)),'tar byte '+m.name)
checks={}
for line in read('CHECKSUMS.sha256').decode().splitlines():
 h,n=line.split(maxsplit=1);n=n.lstrip('*');need(n not in checks,'duplicate checksum');checks[n]=h;need(sha(read(n))==h,'checksum '+n)
need(set(checks)==expected-{'CHECKSUMS.sha256'},'checksum coverage')
need(sha(read('source-manifest.json'))==cfg['sourceSha'],'source identity')
source={x['path']:x for x in json.loads(read('source-manifest.json'))['entries']};need(len(source)==13585,'full source count')
pathsdoc=json.loads(read('paths-manifest.json'));paths=[x['path'] for x in pathsdoc['paths']]
need(len(paths)==len(set(paths))==69,'69 paths')
for row in pathsdoc['paths']:
 n=row['path'];b=read('payload/'+n);need(len(b)==row['bytes'] and sha(b)==row['sha256']==source[n]['sha256'],'payload '+n)
 need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==row['git_blob_sha1']==source[n]['git_blob_sha1'],'blob '+n)
patch=p/'main-onto-published-research.patch';need(sha(patch.read_bytes())==cfg['patchSha'],'patch')
e=os.environ.copy();e.update(GIT_DIR=str(pub/'repo.git'),GIT_WORK_TREE=str(pub/'payload'),GIT_INDEX_FILE=str(out/'install.index'),GIT_NO_LAZY_FETCH='1',GIT_ALTERNATE_OBJECT_DIRECTORIES='/private/tmp/hepta-source-closure-deps-d01ae8c518bc/repo.git/objects')
def git(a):
 q=subprocess.run(['/usr/bin/git']+a,env=e,cwd=pub/'payload',capture_output=True,timeout=90);need(q.returncode==0,repr((a,q.returncode,q.stderr.decode(errors='replace'))));return q.stdout
def entries(tree):
 d={}
 for row in git(['ls-tree','-rz',tree]).split(b'\0'):
  if row:
   a,n=row.split(b'\t',1);mode,typ,h=a.decode().split();d[n.decode()]={'mode':mode,'type':typ,'git_blob_sha1':h}
 return d
need(git(['rev-parse','refs/heads/trace-recovery-candidate']).decode().strip()==cfg['parent'],'current parent')
base=entries(cfg['parent']);need(git(['rev-parse',cfg['parent']+':codex-rs']).decode().strip()=='408f75f53d1a685cd35350c6338b6f4d9e92a831','base codex')
git(['read-tree',cfg['parent']]);git(['apply','--cached','--check',str(patch)]);git(['apply','--cached',str(patch)]);git(['diff','--cached','--check',cfg['parent']])
need(sorted(git(['diff','--cached','--name-only',cfg['parent']]).decode().splitlines())==sorted(paths),'patch paths')
tree=git(['write-tree']).decode().strip();actual=entries(tree)
need(git(['rev-parse',tree+':codex-rs']).decode().strip()==cfg['codex'],'codex tree')
codex={n:x for n,x in source.items() if n.startswith('codex-rs/')};need(len(codex)==10456,'codex count')
need(set(codex)=={n for n in actual if n.startswith('codex-rs/')},'codex membership')
aux=['AGENTS.md','justfile','scripts/run-nextest.py','scripts/just-shell.py','scripts/format.py','scripts/test_hepta_cell_population.py']
for n in list(codex)+aux:need(actual[n]=={k:source[n][k] for k in ('mode','type','git_blob_sha1')},'source '+n)
oldpaths=json.loads(Path('/private/tmp/hepta-ridge-joint-test-d01ae8c518bc/final-delivery-v2/final-paths-manifest.json').read_text())['paths'];need(len(oldpaths)==26,'prior26')
for row in oldpaths:
 n=row['path'];need(base[n]==actual[n] and actual[n]['git_blob_sha1']==row['git_blob_sha1'],'prior26 changed '+n)
need(sum(n not in base for n in paths)==42,'new paths')
ledger=json.loads(read('evidence/main-integration-v2/mac-functional-cases.json'))
need(sha(read('evidence/main-integration-v2/mac-functional-cases.json'))=='bbc82866af53f27380734609eaf4ae8e0d16daa145eef70954c785ec6eed9e72','ledger')
states={};failures=[];command_checks=[];failed_attempts={}
pat=re.compile(r'^\s*(?:TRY\s+(\d+)\s+)?(PASS|FAIL|SKIP)\s+\[[^\]]*\]\s+(?:\([^)]*\)\s+)?(.+?)\s*$')
for key in ['v1:'+str(i) for i in range(1,12)]+['v2:1','v2:2']:
 c=ledger['commands'][key];log=read('evidence/'+c['log']);r=json.loads(read('evidence/'+c['result_json']))
 need(sha(log)==c['log_sha256']==r['log_sha256'],'log '+key)
 need(c['command']==r['command'] and c['command'][:2]==['just','test'] and c['exit_code']==r['exit_code'],'command '+key)
 count=0
 for lineno,line in enumerate(log.decode().splitlines(),1):
  m=pat.match(re.sub(r'\x1b\[[0-9;]*m','',line))
  if m:
   attempt,state,name=m.groups();states[name]={'case':name,'last_state':state,'source':key,'line':lineno};count+=1
   if state=='FAIL':
    failures.append({'case':name,'source':key,'line':lineno,'attempt':attempt});failed_attempts[(key,name,attempt)]={'case':name,'source':key,'attempt':attempt}
 command_checks.append({'source':key,'status_lines':count,'exit_code':r['exit_code'],'log_sha256':sha(log)})
passed={n:x for n,x in states.items() if x['last_state']=='PASS'};recorded={x['case']:x for x in ledger['cases']}
need(len(recorded)==len(ledger['cases'])==len(passed)==213,'213 unique final pass');need(recorded==passed,'exact latest ledger')
need(len({x['case'] for x in failures})==4 and len(failed_attempts)==8 and all(x['case'] in passed for x in failures),'historical4 cases, 8 failed automatic attempts, then pass')
need('Starting 32 tests across 4 binaries (2 tests skipped)' in read('evidence/test-main-combination-v1-10.log').decode(),'two skipped helper summary')
pop=json.loads(read('evidence/main-population-cli-v1/result.json'));plog=read('evidence/main-population-cli-v1/test.log')
need(pop['exit_code']==0 and sha(plog)==pop['log_sha256'],'population')
need('Ran 4 tests' in plog.decode() and '\nOK' in plog.decode() and 'skipped' not in plog.decode().lower(),'population4')
qual=json.loads(read('qualification.json'));need(qual['fix_exit_code']==qual['fmt_exit_code']==qual['fmt_changed_files']==qual['net_source_changes_after_tests']==0,'no post-test source change')
report={'schema':'hepta.main-combination.root-independent-check.v1','parent':cfg['parent'],'source_only_tree':tree,'codex_tree':cfg['codex'],'archive_sha256':cfg['archiveSha'],'archive_members':len(expected),'package_files_checked':len(members),'checksums_checked':len(checks),'source_manifest_sha256':cfg['sourceSha'],'all_codex_entries_checked':len(codex),'auxiliary_entries_checked':aux,'code_map_mismatches':0,'changed_source_paths':69,'new_paths':42,'prior26_unchanged':True,'independent_nextest_log_parser_unique_pass':len(passed),'preserved_failure_log_occurrences':failures,'preserved_distinct_failure_cases':4,'preserved_failed_attempts':list(failed_attempts.values()),'prior_read_only_verifier_failures':[{'job':'1a29b99e539-d253-7544','exit_code':1,'reason':'Parser omitted Nextest TRY prefix'},{'job':'1a29b9b4258-d253-7565','exit_code':1,'reason':'Replacement-string dollar expansion produced Python syntax error before execution'}],'functional_tests_repeated_by_verifier':False,'commands':command_checks,'ignored_helpers':2,'population_cli_real_tests':4,'source_after_tests_net_changes':0,'linux_success_path':'independent qualification pending','publisher_index_or_ref_mutated':False,'public_reward_granted':False}
b=(json.dumps(report,indent=2,ensure_ascii=False)+'\n').encode();(out/'ROOT_INSTALLATION_CHECK.json').write_bytes(b)
print(json.dumps({'result':'PASS','report_path':str(out/'ROOT_INSTALLATION_CHECK.json'),'report_sha256':sha(b),'source_only_tree':tree,'all_codex_entries_checked':len(codex),'changed_paths':69,'nextest_unique_pass':213,'population_real_pass':4,'archive_members':len(expected),'publisher_unchanged':True},indent=2))
