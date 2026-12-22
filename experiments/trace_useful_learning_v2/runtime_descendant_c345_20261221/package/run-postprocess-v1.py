import difflib,hashlib,importlib.util,json,os,pathlib,resource,shutil,subprocess,sys,time,traceback
R=pathlib.Path('/private/tmp/hepta-ridge-descendant-combination-d01ae8c518bc');S=R/'source'
phase=sys.argv[1];assert phase in ['fix','fmt']
O=R/'postprocess'/(phase+'-v1');O.mkdir(parents=True)
source_input=R/('gate-source-agentd-attempt1' if phase=='fix' else 'postprocess/fix-v1')/'FULL_SOURCE_MANIFEST.json'
m=json.loads(source_input.read_bytes());tested=json.loads((R/'gate-source-agentd-attempt1/FREEZE.json').read_bytes())
allowed={x['path'] for x in tested['changed_files']}
def content(path):
 p=S/path
 return os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
def git(*args):
 return subprocess.check_output(['/usr/bin/git','-C',str(S),*args])
assert not [x['path'] for x in m['files'] if hashlib.sha256(content(x['path'])).hexdigest()!=x['sha256']]
assert not list(R.glob('GENERATED_*RETIRED*'))
T=R/'target-c3-c4-c5-rust196-main';assert not list(T.glob('GENERATED_*RETIRED*'))
e=dict(os.environ,PATH='/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin',RUSTUP_TOOLCHAIN='1.96.0',CARGO_BUILD_JOBS='2',CARGO_TARGET_DIR=str(T),CARGO_NET_OFFLINE='true',TMPDIR=str(R/'tmp-c3-c4-c5-main'),TMP=str(R/'tmp-c3-c4-c5-main'),TEMP=str(R/'tmp-c3-c4-c5-main'))
cmd=['/opt/homebrew/bin/just',phase]
if phase=='fix':cmd+=['-p','codex-hepta-agentd','-p','codex-hepta-neuron','-p','codex-hepta-intelligence','--locked','--offline']
record={'schema':'hepta.c345.mechanical-postprocess.v1','phase':phase,'input_manifest':str(source_input),'input_manifest_sha256':hashlib.sha256(source_input.read_bytes()).hexdigest(),'input_tree':m['tree'],'command':cmd,'environment':{k:e.get(k) for k in ['PATH','RUSTUP_TOOLCHAIN','CARGO_BUILD_JOBS','CARGO_TARGET_DIR','CARGO_NET_OFFLINE','TMPDIR','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_BUILD_TARGET','CARGO_INCREMENTAL','CARGO_PROFILE_DEV_OPT_LEVEL','CARGO_PROFILE_DEV_DEBUG','CARGO_PROFILE_TEST_OPT_LEVEL','CARGO_PROFILE_TEST_DEBUG']},'functional_tests_run':False,'postprocess_success':False}
if phase=='fmt':
 spec=importlib.util.spec_from_file_location('hepta_format_scope',S/'scripts/format.py');module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
 paths=module.changed_paths();groups=module.scoped_formatter_groups(paths,check=False)
 record['selected_paths']=paths
 record['actual_formatter_commands']=[{'args':list(c.args),'cwd':str(c.cwd)} for g in groups for c in g.commands]
 rustfmt=shutil.which('rustfmt',path=e['PATH']);record['rustfmt_path']=rustfmt
 record['rustfmt_version']=subprocess.check_output([rustfmt,'--version'],env=e,text=True).strip()
 record['rustfmt_binary_sha256']=hashlib.sha256(pathlib.Path(rustfmt).read_bytes()).hexdigest()
start=time.time();u0=resource.getrusage(resource.RUSAGE_CHILDREN);record['start_unix']=start
(O/'START.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True)
rc=1
try:
 with (O/'command.log').open('xb') as log:
  p=subprocess.Popen(cmd,cwd=S/'codex-rs',env=e,stdout=log,stderr=subprocess.STDOUT)
  (O/'CHILD.json').write_text(json.dumps({'pid':p.pid})+'\n');rc=p.wait()
 u1=resource.getrusage(resource.RUSAGE_CHILDREN);raw=(O/'command.log').read_bytes()
 record.update(exit_code=rc,wall_seconds=time.time()-start,child_user_cpu_seconds=u1.ru_utime-u0.ru_utime,child_system_cpu_seconds=u1.ru_stime-u0.ru_stime,child_maxrss_bytes_darwin=u1.ru_maxrss,log_bytes=len(raw),log_sha256=hashlib.sha256(raw).hexdigest())
 changes=[];patch=''
 for old in m['files']:
  path=old['path'];after=content(path)
  if hashlib.sha256(after).hexdigest()==old['sha256']:continue
  before=git('show',m['tree']+':'+path)
  assert hashlib.sha256(before).hexdigest()==old['sha256']
  for label,data in [('before',before),('after-raw',after)]:
   dest=O/label/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
  retained=path in allowed
  if not retained:(S/path).write_bytes(before)
  else:
   dest=O/'after-retained'/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(after)
  changes.append({'path':path,'before_sha256':old['sha256'],'after_raw_sha256':hashlib.sha256(after).hexdigest(),'retained':retained})
  patch+='diff --git a/'+path+' b/'+path+'\n'+''.join(difflib.unified_diff(before.decode().splitlines(keepends=True),after.decode().splitlines(keepends=True),fromfile='a/'+path,tofile='b/'+path))
 (O/'raw-changes.patch').write_text(patch)
 pathspec=O/'source-pathspec.nul';pathspec.write_bytes(b'\0'.join(x['path'].encode() for x in m['files'])+b'\0')
 subprocess.run(['/usr/bin/git','-C',str(S),'add','--all','--force','--pathspec-file-nul','--pathspec-from-file='+str(pathspec)],check=True)
 tree=git('write-tree').decode().strip();files=[]
 for entry in git('ls-tree','-rz',tree).split(b'\0'):
  if not entry:continue
  meta,path=entry.split(b'\t',1);mode,typ,blob=meta.decode().split();path=path.decode();b=content(path)
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blob
  files.append({'path':path,'mode':mode,'type':typ,'blob':blob,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
 assert {x['path'] for x in files}=={x['path'] for x in m['files']}
 next_manifest={'schema':'hepta.full-source-manifest.v1','base_tree':m['base_tree'],'tree':tree,'codex_tree':git('rev-parse',tree+':codex-rs').decode().strip(),'files':files}
 data=(json.dumps(next_manifest,indent=2)+'\n').encode();(O/'FULL_SOURCE_MANIFEST.json').write_bytes(data)
 record.update(changes=changes,output_tree=tree,output_codex_tree=next_manifest['codex_tree'],output_manifest_sha256=hashlib.sha256(data).hexdigest(),raw_patch_sha256=hashlib.sha256(patch.encode()).hexdigest(),retained_changes=sum(x['retained'] for x in changes),reverted_unrelated_changes=sum(not x['retained'] for x in changes),postprocess_success=rc==0)
except BaseException as exc:
 record['error']=traceback.format_exc();record['postprocess_success']=False;rc=1
(O/'RESULT.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True)
if (O/'command.log').exists():print((O/'command.log').read_bytes()[-12000:].decode(errors='replace'),flush=True)
sys.exit(0 if rc==0 and record['postprocess_success'] else (rc or 1))
