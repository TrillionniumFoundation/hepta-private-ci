from pathlib import Path
import sys,json,hashlib,shutil,subprocess,os,xml.etree.ElementTree as ET
b=Path(__file__).resolve().parent;p=b/'publication';q=p/'qualification/preapproved_neuron_delivery_20261209';G=b/'policy-comparison';G.mkdir(exist_ok=False,mode=0o700);base=b.parent/'final-use-controlled-v1';checker=base/'original-policy/check_blob_size.py';rule=base/'publication/.github/blob-size-allowlist.txt'
def sha(v):return hashlib.sha256(v).hexdigest()
def blob(v):return hashlib.sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()
def dump(f,j):f.write_text(json.dumps(j,indent=2,sort_keys=True)+'\n')
assert blob(checker.read_bytes())=='b63e1d19f0cba28e7954bc41d3800d3f967b6c9b' and blob(rule.read_bytes())=='b49295db07124c93ce197f2dadce68cf7ce2c7bd'
meta=json.loads((b/'native-v2/command.json').read_text());ids=json.loads((b/'frozen-native-v2/IDENTITIES.json').read_text());first=json.loads((b/'V1_TERMINAL.json').read_text());fmt=json.loads((b/'format-native-v2/commands.json').read_text());fm=json.loads((q/'SOURCE_MANIFEST.json').read_text());orig=json.loads((q/'ORIGINALS_MANIFEST.json').read_text())
shutil.copyfile(b/'publication-notes/README.md',q/'README.md')
full=(b/'native-v2/stderr').read_text(errors='replace')+'\n'+(b/'native-v2/stdout').read_text(errors='replace')
obs=[x.strip() for x in full.splitlines() if 'C5B_VALID_DELIVERY' in x or 'Summary [' in x or 'C3_PEER_IDENTITY ' in x]
assert len([x for x in obs if 'C5B_VALID_DELIVERY' in x])==1 and any('28401' in x and '2184' in x for x in obs)
valid={'base_commit':'2c0aac935ecff41212e3bd6f6359c24e5abb388b','base_codex_tree':'d5aa82cfbfb8d19fb82805678338059eaddd2c6f','initial_outer_timeout':first,'successful_attempt':meta,'original_output_markers':obs,'ELF_identities':ids,'format_launch_prerequisite_failure':json.loads((b/'FORMAT_LAUNCH_v1.json').read_text()),'original_fix_fmt':fmt,'behavior_runs_after_final_formatting':0,'signed_input_programs_executed':0,'services_deployed':0,'source_review':json.loads((q/'FINAL_SOURCE_REVIEW.json').read_text())}
dump(q/'VALIDATION.json',valid)
def git(*args):return subprocess.check_output(['git','-C',str(G),*args]).decode().strip()
def commit(s):git('add','-A');git('-c','user.name=Qualification','-c','user.email=fixture@localhost.invalid','commit','-qm',s);return git('rev-parse','HEAD')
git('init','-q')
for f in fm:
 k=f['path'];old=subprocess.run(['git','-C',str(b/'source'),'show','HEAD:'+k],capture_output=True)
 if old.returncode:continue
 d=G/k;d.parent.mkdir(exist_ok=True,parents=True);d.write_bytes(old.stdout)
(g:=G/'.github').mkdir(exist_ok=True);shutil.copyfile(rule,g/'blob-size-allowlist.txt');floor=commit('Exact touched-path preimages for size comparison, independent fixture')
for f in sorted(p.rglob('*')):
 if f.is_file():
  to=G/f.relative_to(p);to.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,to)
head=commit('Final five source files and immutable qualification evidence')
def gate(h):
 cmd=[sys.executable,str(checker),'--base',floor,'--head',h,'--max-bytes','512000','--allowlist',str(rule)];w=subprocess.run(cmd,cwd=G,capture_output=True,text=True);return dict(command=cmd,cwd=str(G),exit_code=w.returncode,stdout=w.stdout,stderr=w.stderr)
r=gate(head)
if r['exit_code']:dump(b/'FIRST_SIZE_GATE.json',r);raise SystemExit('Original size gate refused a file. Review the observed file and exact path before publication.')
report={'checker_git_blob':blob(checker.read_bytes()),'unchanged_parent_allowlist_git_blob':blob(rule.read_bytes()),'fixture_base':floor,'fixture_head':head,'gate':r};dump(q/'BLOB_POLICY_CHECK.json',report)
shutil.copyfile(q/'BLOB_POLICY_CHECK.json',G/q.relative_to(p)/'BLOB_POLICY_CHECK.json');end=commit('Include size policy record');rr=gate(end);dump(b/'FINAL_SIZE_RECHECK.json',rr);assert rr['exit_code']==0
files=[]
for f in sorted(p.rglob('*')):
 if f.is_file():
  data=f.read_bytes();files.append({'path':str(f.relative_to(p)),'size':len(data),'sha256':sha(data),'git_blob':blob(data)})
dump(b/'PUBLICATION_INVENTORY.json',files);print(json.dumps({'paths':len(files),'total':sum(x['size'] for x in files),'archive':orig['archive_size'],'max':max(x['size'] for x in files),'orig_size_gate':r['exit_code'],'final_size_gate':rr['exit_code'],'inventory_sha256':sha((b/'PUBLICATION_INVENTORY.json').read_bytes())}))