import json,sys,os,hashlib,stat,subprocess,time
from pathlib import Path
v=json.load(sys.stdin);src=v['source'].encode();m=v['manifest']
assert len(src)==20027 and hashlib.sha256(src).hexdigest()=='15775ae6c405bb74c8e556cff3517d350dfd16fa5f82d5c18b3e0ab9bfe41480'
assert os.geteuid()==1000 and Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
S=Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-native-source-r1')
O=Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-native-r1')
def digest(p):
 p=Path(p);a=p.stat();h=hashlib.sha256()
 with p.open('rb')as f:
  while True:
   b=f.read(1048576)
   if not b:break
   h.update(b)
 z=p.stat();assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 return {'path':str(p),'resolved_path':str(p.resolve()),'bytes':a.st_size,'sha256':h.hexdigest(),'dev':a.st_dev,'inode':a.st_ino,'mtime_ns':a.st_mtime_ns,'ctime_ns':a.st_ctime_ns}
def inputs():
 rows=[]
 for e in m['required_input_pins']:
  p=Path(e['path']);s=p.lstat();assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1
  r=digest(p);assert (r['bytes'],r['sha256'])==(e['bytes'],e['sha256']);rows.append(r)
 return rows
before=inputs();assert not S.exists() and not O.exists()
clang=Path(m['compiler_argv'][0]);base=clang.parent.parent;ndk=clang.parents[5]
env=dict(os.environ)
for k in ['LD_PRELOAD','LD_LIBRARY_PATH','CPATH','C_INCLUDE_PATH','CPLUS_INCLUDE_PATH','LIBRARY_PATH','COMPILER_PATH','GCC_EXEC_PREFIX']:env.pop(k,None)
pr=subprocess.run([str(clang),'-print-resource-dir'],capture_output=True,env=env,timeout=10);assert pr.returncode==0
resource=Path(pr.stdout.decode().strip());assert resource.resolve().is_relative_to(base.resolve())
def closure():
 paths=[ndk/'source.properties',clang,clang.parent/'ld.lld']
 roots=[base/'sysroot/usr/include',base/'sysroot/usr/lib/aarch64-linux-android/31',resource/'include']
 for root in roots:
  assert root.is_dir();paths.extend(p for p in root.rglob('*') if p.is_file())
 common=base/'sysroot/usr/lib/aarch64-linux-android'
 paths.extend(p for p in common.iterdir() if p.is_file())
 paths.extend(p for p in (resource/'lib').rglob('*aarch64*') if p.is_file())
 paths=sorted(set(paths),key=str);assert len(paths)<=50000
 rows=[]
 for p in paths:
  assert p.resolve().is_relative_to(ndk.resolve());rows.append(digest(p))
 assert sum(r['bytes'] for r in rows)<1073741824
 return rows
toolchain=closure();S.mkdir(mode=0o700,exist_ok=False)
def put(name,b):
 with (S/name).open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
put('build_native032_host.py',src)
put('INPUT-PREFLIGHT.json',(json.dumps({'inputs':before,'toolchain':toolchain,'resource_query':{'argv':[str(clang),'-print-resource-dir'],'stdout':pr.stdout.decode(),'stderr':pr.stderr.decode()},'old_job_id':'1a2d4a162ba-5600-405f','old_job_status':'UNKNOWN','new_build_identity':True,'phone_calls':0},sort_keys=True,indent=2)+'\n').encode())
start=time.monotonic()
r=subprocess.run([sys.executable,'-I','-B',str(S/'build_native032_host.py')],cwd=S,env=env,capture_output=True,timeout=90)
put('build.stdout',r.stdout);put('build.stderr',r.stderr)
assert inputs()==before and closure()==toolchain
b=(O/'NATIVE-BUILD.json').read_bytes()
result={'schema':'hepta.razr.r8.new-native-host-build.v1','returncode':r.returncode,'host_started':start,'host_finished':time.monotonic(),'old_job_id':'1a2d4a162ba-5600-405f','old_job_status':'UNKNOWN','old_job_replayed':False,'result':{'path':str(O/'NATIVE-BUILD.json'),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},'input_and_toolchain_unchanged':True,'toolchain_files':len(toolchain),'phone_calls':0,'binary_executed':False}
put('RESULT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(result,sort_keys=True));sys.exit(r.returncode)
