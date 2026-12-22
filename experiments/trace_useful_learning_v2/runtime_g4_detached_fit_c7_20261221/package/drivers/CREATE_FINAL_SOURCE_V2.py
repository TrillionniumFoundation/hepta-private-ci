import os,pathlib,json,hashlib,subprocess,shutil
root=pathlib.Path('/private/tmp/hepta-g4-detached-fit-d01ae8c518bc-v1');src=root/'source';out=root/'final-source-v2';post=root/'postprocess-v1'
if out.exists():raise RuntimeError('create-only final source already exists')
if json.loads((post/'FIX_RESULT.json').read_bytes())['exit_code']!=0 or json.loads((post/'FORMAT_RESULT.json').read_bytes())['exit_code']!=0:raise RuntimeError('postprocess not complete')
out.mkdir();env=dict(os.environ);env['GIT_NO_LAZY_FETCH']='1';env['GIT_ALTERNATE_OBJECT_DIRECTORIES']='/private/tmp/hepta-readout-g4-sources-d01ae8c518bc-v1/source/.git/objects'
def git(args,extra=None):
 e=dict(env);e.update(extra or {});return subprocess.check_output(['git']+args,cwd=src,env=e)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,data):
 p=out/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
def js(path,obj):write(path,(json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode())
raw='78df3b5822e940f13915b94207893fc962990307'
planned=json.loads((post/'BEFORE_FIX.json').read_bytes())['planned_format_paths']
changed=git(['diff','--name-only',raw,'--']).decode().splitlines()
if not set(changed)<=set(planned):raise RuntimeError('unexpected final change '+repr(set(changed)-set(planned)))
git(['add','--']+planned);tree=git(['write-tree']).decode().strip();codex=git(['rev-parse',tree+':codex-rs']).decode().strip()
entries=[]
for entry in git(['ls-tree','-r','-z',tree]).split(b'\0'):
 if not entry:continue
 header,path=entry.split(b'\t',1);mode,typ,blob=header.decode().split();path=os.fsdecode(path)
 if typ!='blob':raise RuntimeError('unexpected tree item type')
 p=src/path;b=os.fsencode(os.readlink(p)) if mode=='120000' else p.read_bytes()
 actual=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
 if actual!=blob:raise RuntimeError('worktree differs from tree '+path)
 entries.append({'path':path,'mode':mode,'type':typ,'blob':blob,'bytes':len(b),'sha256':sha(b)})
if len(entries)!=13645:raise RuntimeError('unexpected final source count')
manifest={'schema':'hepta.c7c.full-source.v1','tree':tree,'codex_tree':codex,'count':len(entries),'bytes':sum(e['bytes'] for e in entries),'files':entries}
js('FULL_SOURCE_MANIFEST.json',manifest)
old=json.loads((root/'candidate-v1/FULL_SOURCE_MANIFEST.json').read_bytes());old_map={e['path']:e for e in old['files']};new_map={e['path']:e for e in entries}
if set(old_map)!=set(new_map):raise RuntimeError('mechanical stage changed path set')
transitions=[{'path':p,'before':old_map[p],'after':new_map[p]} for p in sorted(new_map) if old_map[p]!=new_map[p]]
bases={'INSTALL.patch':'978a4f1e6a9b3b2cfeb49ce4326472493fb66f04','INSTALL_FROM_C7A.patch':'185e8a7bfa6df822e00f41c2338d381555f12823','C7C_OVER_COMBINED_BASE.patch':'936a9aebf152a54a2fcc7d14a65d25daee70c4f4','RAW_TO_FINAL.patch':raw}
patches=[]
for name,base in bases.items():
 patch=git(['diff','--binary',base,tree,'--']);write(name,patch)
 index=out/(name+'.index');iev={'GIT_INDEX_FILE':str(index)}
 git(['read-tree',base],iev)
 subprocess.run(['git','apply','--cached','--check',str(out/name)],cwd=src,env={**env,**iev},check=True)
 subprocess.run(['git','apply','--cached',str(out/name)],cwd=src,env={**env,**iev},check=True)
 rebuilt=git(['write-tree'],iev).decode().strip()
 if rebuilt!=tree:raise RuntimeError('direct install failed tree equality')
 index.unlink()
 paths=git(['diff','--name-only',base,tree,'--']).decode().splitlines()
 patches.append({'path':name,'base_tree':base,'base_codex_tree':git(['rev-parse',base+':codex-rs']).decode().strip(),'bytes':len(patch),'sha256':sha(patch),'changed_paths':paths,'apply_check_exit':0,'apply_exit':0,'rebuilt_tree':rebuilt})
install_paths=patches[0]['changed_paths']
base_existing=set(git(['ls-tree','-r','--name-only',bases['INSTALL.patch']]).decode().splitlines())
for path in install_paths:
 e=new_map[path];write('after/'+path,os.fsencode(os.readlink(src/path)) if e['mode']=='120000' else (src/path).read_bytes())
 if path in base_existing:write('before/'+path,git(['show',bases['INSTALL.patch']+':'+path]))
for p in changed:
 e=old_map[p];write('tested-before-format/'+p,git(['cat-file','blob',e['blob']]))
check=subprocess.run(['git','diff','--check',bases['INSTALL.patch'],tree,'--'],cwd=src,env=env,capture_output=True,text=True)
js('DIFF_CHECK.json',{'exit_code':check.returncode,'stdout':check.stdout,'stderr':check.stderr})
if check.returncode:raise RuntimeError('final whitespace check failed')
freeze={'schema':'hepta.c7c.final-source.v1','tested_tree':raw,'tested_codex_tree':'5e9c14e4d69af3fada3145310e8d8f8656501aec','final_tree':tree,'final_codex_tree':codex,'count':len(entries),'bytes':manifest['bytes'],'full_manifest_sha256':sha((out/'FULL_SOURCE_MANIFEST.json').read_bytes()),'direct_install_file_count':len(install_paths),'files':[new_map[p] for p in install_paths],'patches':patches,'raw_to_final_transitions':transitions,'object_source_alternate':'/private/tmp/hepta-readout-g4-sources-d01ae8c518bc-v1/source/.git/objects','not_upstream_ancestry':True,'functional_gate_before_postprocess':'102 passed; 4 helpers skipped; one complete run','functional_tests_rerun_after_fix_fmt':False}
js('FREEZE.json',freeze)
print(json.dumps({'tree':tree,'codex_tree':codex,'files':len(entries),'bytes':manifest['bytes'],'install_paths':install_paths,'full_manifest_sha256':freeze['full_manifest_sha256'],'freeze_sha256':sha((out/'FREEZE.json').read_bytes()),'raw_to_final_changed_paths':[x['path'] for x in transitions],'patches':[{k:v for k,v in p.items() if k!='changed_paths'} for p in patches]},ensure_ascii=False))
