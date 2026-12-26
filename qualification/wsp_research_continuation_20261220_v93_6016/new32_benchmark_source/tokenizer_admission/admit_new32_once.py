"""Private CPU-only tokenizer qualification; no model weights or target capability."""
import concurrent.futures,email,hashlib,json,os,pathlib,resource,shutil,signal,stat,subprocess,sys,threading,time,traceback,urllib.parse,urllib.request,venv,zipfile
MIB=1024**2
def enc(o):return (json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def need(x,why):
 if not x:raise ValueError(why)
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(90,91))
 resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(32*MIB,32*MIB))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 start=time.monotonic();cpu=time.process_time();usage=resource.getrusage(resource.RUSAGE_CHILDREN)
 need(len(sys.argv)==3,'spec and exact SHA required')
 sp=pathlib.Path(sys.argv[1]);sb=sp.read_bytes()
 need(hashlib.sha256(sb).hexdigest()==sys.argv[2],'spec identity')
 spec=json.loads(sb);stage=sp.parent;root=pathlib.Path(spec['root'])
 need(root.is_absolute() and not root.exists(),'new private root only')
 need(sys.version.split()[0]=='3.12.3' and sys.platform.startswith('linux') and sys.byteorder=='little','fixed CPU producer')
 need(os.uname().machine=='x86_64','wheel architecture')
 for rel,p in spec['stage_inputs'].items():
  path=stage/rel;need(not path.is_symlink() and path.is_file(),'stage regular input')
  b=path.read_bytes();need(len(b)==p['bytes'] and hashlib.sha256(b).hexdigest()==p['sha256'],'stage identity')
 bp=pathlib.Path(spec['base_python']['path']);bb=bp.read_bytes()
 need(len(bb)==spec['base_python']['bytes'] and hashlib.sha256(bb).hexdigest()==spec['base_python']['sha256'],'base interpreter identity')
 need(pathlib.Path(sys.executable).resolve()==bp.resolve(),'exact base interpreter')
 root.mkdir(mode=0o700)
 for n in ('wheels','model','logs','tmp'):(root/n).mkdir(mode=0o700)
 lock=threading.Lock()
 cost={'logical_GET_started':0,'logical_GET_completed':0,'network_body_bytes':0,'redirects':0,
       'cache_objects_reused':0,'cache_bytes_reused':0,'hash_input_bytes':len(bb),'venv_creations':0,
       'pip_install_attempts':0,'pip_check_attempts':0,'tokenizer_child_attempts':0,'target_calls':0,'editor_calls':0,'training_calls':0}
 children=[];failure=None;completed=False;paths={}
 def event(event_name,**data):
  with lock:
   row={'event':event_name,'elapsed':time.monotonic()-start,**data}
   with (root/'TRANSPORT_EVENTS.jsonl').open('ab') as f:f.write(enc(row));f.flush();os.fsync(f.fileno())
 def put(path,b):
  need(len(b)<=4*MIB,'small result bound')
  with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 def deadline(cap=330):need(time.monotonic()-start<cap,'whole preparation cooperative deadline')
 def verify(path,rec):
  need(path.is_file() and not path.is_symlink() and path.stat().st_size==rec['bytes'],'regular exact-sized object')
  h=hashlib.sha256();g=hashlib.sha1(b'blob '+str(rec['bytes']).encode()+b'\0');count=0
  with path.open('rb') as f:
   while True:
    b=f.read(MIB)
    if not b:break
    count+=len(b);h.update(b);g.update(b)
  with lock:
   cost['hash_input_bytes']+=count;need(cost['hash_input_bytes']<=256*MIB,'parent hash work bound')
  need(count==rec['bytes'],'complete object')
  if 'sha256' in rec:need(h.hexdigest()==rec['sha256'],'object full SHA256')
  if 'git_blob' in rec:need(g.hexdigest()==rec['git_blob'],'frozen Git object')
  return {'bytes':count,'sha256':h.hexdigest()}
 class Redirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,req,fp,code,msg,headers,newurl):
   u=urllib.parse.urlsplit(newurl)
   need(u.scheme=='https' and u.hostname in ('files.pythonhosted.org','huggingface.co','cdn-lfs.huggingface.co','cdn-lfs-us-1.hf.co','cdn-lfs-eu-1.hf.co','cas-bridge.xethub.hf.co'),'official HTTPS redirect')
   n=getattr(req,'wsp_redirect_count',0)+1;need(n<=5,'redirect cap per object')
   out=super().redirect_request(req,fp,code,msg,headers,newurl);out.wsp_redirect_count=n
   with lock:cost['redirects']+=1
   event('REDIRECT',from_url=req.full_url,to_url=newurl,status=code,ordinal=n);return out
 def obtain(rec,kind):
  deadline(240)
  old=pathlib.Path(spec['read_only_prior_cache_root'])
  cache=(old/'wheels'/rec['filename']) if kind=='wheel' else old/'resources'/rec['local']
  dest=(root/'wheels'/rec['filename']) if kind=='wheel' else root/'model'/pathlib.Path(rec['local']).name
  if cache.exists():
   identity=verify(cache,rec)
   with lock:cost['cache_objects_reused']+=1;cost['cache_bytes_reused']+=rec['bytes']
   if kind=='model_tokenizer':
    with cache.open('rb') as src,dest.open('xb') as dst:
     shutil.copyfileobj(src,dst,MIB);dst.flush();os.fsync(dst.fileno())
    os.chmod(dest,0o600);verify(dest,rec);chosen=dest
   else:chosen=cache
   event('CACHE_REUSED',kind=kind,path=str(cache),identity=identity,used_path=str(chosen));return chosen
  url=rec['url'];u=urllib.parse.urlsplit(url)
  need(u.scheme=='https' and u.hostname in ('files.pythonhosted.org','huggingface.co'),'fixed official origin')
  partial=dest.with_name(dest.name+'.partial')
  with lock:
   cost['logical_GET_started']+=1;need(cost['logical_GET_started']<=25,'GET cap')
  event('GET_BEGIN',kind=kind,url=url,expected_bytes=rec['bytes'])
  req=urllib.request.Request(url,headers={'User-Agent':'Hepta-frozen-tokenizer-admission-v93','Accept-Encoding':'identity'})
  request_start=time.monotonic();count=0
  try:
   with urllib.request.build_opener(Redirect()).open(req,timeout=30) as response,partial.open('xb') as f:
    need(response.status==200,'one full original object GET')
    length=response.headers.get('Content-Length')
    if length is not None:need(int(length)==rec['bytes'],'content-length identity')
    while True:
     deadline(240);need(time.monotonic()-request_start<90,'per-object cooperative wall')
     b=response.read(MIB)
     if not b:break
     count+=len(b);need(count<=rec['bytes'],'object extent')
     f.write(b)
     with lock:
      cost['network_body_bytes']+=len(b);need(cost['network_body_bytes']<=spec['maximum_download_bytes'],'total payload cap')
    f.flush();os.fsync(f.fileno())
   identity=verify(partial,rec);os.rename(partial,dest);os.chmod(dest,0o600)
   with lock:cost['logical_GET_completed']+=1
   event('GET_COMPLETE',kind=kind,identity=identity,elapsed=time.monotonic()-request_start);return dest
  except BaseException as error:
   event('GET_FAILED',kind=kind,url=url,received_body_bytes=count,type=type(error).__name__,message=str(error));raise
 def check_disk():
  total=0
  for directory,dirs,files in os.walk(root,followlinks=False):
   for name in files:
    p=pathlib.Path(directory)/name
    if p.is_symlink():
     need(p.is_relative_to(root/'venv'),'only venv symlinks permitted');continue
    need(p.is_file(),'private regular file');total+=p.stat().st_size
  need(total<=512*MIB,'private work bytes cap');return total
 def child(label,argv,wall,cpucap):
  deadline();event('CHILD_BEGIN',label=label,argv=argv)
  child_start=time.monotonic();proc=None;failure_local=None
  record={'label':label,'started':False,'returned':False,'cpu_soft_seconds':cpucap}
  def limits():resource.setrlimit(resource.RLIMIT_CPU,(cpucap,cpucap+1))
  env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0','USE_TORCH':'0','USE_TF':'0','USE_FLAX':'0',
       'HF_HOME':str(root/'tmp/huggingface'),'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_HUB_DISABLE_XET':'1',
       'HF_HUB_DISABLE_TELEMETRY':'1','TOKENIZERS_PARALLELISM':'false','PIP_NO_CACHE_DIR':'1',
       'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'}
  try:
   with (root/'logs'/(label+'.stdout')).open('xb') as so,(root/'logs'/(label+'.stderr')).open('xb') as se:
    try:
     proc=subprocess.Popen(argv,cwd=root,stdin=subprocess.DEVNULL,stdout=so,stderr=se,env=env,
                           start_new_session=True,preexec_fn=limits)
     record.update(started=True,pid=proc.pid);event('CHILD_STARTED',label=label,pid=proc.pid)
     while proc.poll() is None:
      if time.monotonic()-child_start>=wall or time.monotonic()-start>=330 or os.fstat(so.fileno()).st_size>MIB or os.fstat(se.fileno()).st_size>MIB:
       record['deadline_or_stream_limit']=True
       os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=2)
       raise TimeoutError(label+' fixed child/stream/whole deadline')
      time.sleep(.1)
     record.update(returned=True,exit_code=proc.returncode)
    finally:
     if proc is not None and proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=2)
     if proc is not None:record['exit_code']=proc.returncode
     so.flush();se.flush();os.fsync(so.fileno());os.fsync(se.fileno())
  except BaseException as error:
   failure_local=error;record['failure']={'type':type(error).__name__,'message':str(error)}
  finally:
   record['wall_seconds']=time.monotonic()-child_start
   children.append(record);event('CHILD_END',**record)
  if failure_local is not None:raise failure_local
  need(record.get('exit_code')==0,'child failed:'+label);check_disk()
 try:
  need(len(spec['packages'])==19 and len(spec['public_objects'])==6,'minimal closure cardinality')
  need(sum(r['bytes'] for r in spec['packages'])+sum(r['bytes'] for r in spec['public_objects'])==spec['maximum_download_bytes']==53781293,'exact optional GET bytes')
  need(all(pathlib.Path(r['local']).name not in ('model.safetensors','pytorch_model.bin') for r in spec['public_objects']),'no model weight object')
  need(os.statvfs(root).f_bavail*os.statvfs(root).f_frsize>=1024**3,'private admission disk capacity')
  tasks=[(r,'wheel') for r in spec['packages']]+[(r,'model_tokenizer') for r in spec['public_objects']]
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
   fs={ex.submit(obtain,r,k):(r,k) for r,k in tasks}
   try:
    for f in concurrent.futures.as_completed(fs):
     r,k=fs[f];paths[r['name'] if k=='wheel' else r['local']]=f.result()
   except BaseException:
    for f in fs:f.cancel()
    raise
  check_disk();deadline()
  packages={p['name']:p for p in spec['packages']};pipwheel=paths['pip']
  sys.path.insert(0,str(pipwheel))
  from pip._vendor.packaging.markers import default_environment
  from pip._vendor.packaging.requirements import Requirement
  from pip._vendor.packaging.utils import canonicalize_name
  environment=default_environment();members=0;unpacked=0;metadata=[]
  for name,row in packages.items():
   verify(paths[name],row)
   with zipfile.ZipFile(paths[name]) as z:
    infos=z.infolist();need(len({i.filename for i in infos})==len(infos),'wheel unique members')
    for i in infos:
     p=pathlib.PurePosixPath(i.filename)
     need(not p.is_absolute() and '..' not in p.parts and '\\' not in i.filename and not stat.S_ISLNK((i.external_attr>>16)&0xffff),'wheel member safety')
     members+=1;unpacked+=i.file_size;need(members<=16384 and unpacked<=256*MIB,'wheel expansion cap')
    entries=[i for i in infos if i.filename.endswith('.dist-info/METADATA')]
    need(len(entries)==1 and entries[0].file_size<=MIB,'bounded wheel METADATA')
    raw=z.read(entries[0]);m=email.message_from_bytes(raw)
    need(canonicalize_name(m['Name'])==name and str(m['Version'])==row['version'],'exact wheel name/version')
    active=[]
    for text in m.get_all('Requires-Dist',[]):
     req=Requirement(text)
     if req.marker is None or req.marker.evaluate({**environment,'extra':''}):
      n=canonicalize_name(req.name)
      need(req.url is None and n in packages and req.specifier.contains(packages[n]['version']) and not req.extras,'complete no-target dependency closure')
      active.append(str(req))
    metadata.append({'name':name,'metadata_sha256':hashlib.sha256(raw).hexdigest(),'active_requires_dist':active})
  put(root/'WHEEL_METADATA_AUDIT.json',enc({'packages':metadata,'members':members,'unpacked_bytes':unpacked}))
  deadline();cost['venv_creations']+=1
  venv.EnvBuilder(system_site_packages=False,clear=False,symlinks=True,with_pip=False).create(root/'venv')
  python=root/'venv/bin/python'
  requirements='\n'.join('%s @ %s --hash=sha256:%s'%(name,paths[name].as_uri(),row['sha256']) for name,row in packages.items())+'\n'
  put(root/'requirements.lock',requirements.encode())
  bootstrap="import runpy,sys;p=sys.argv.pop(1);sys.path.insert(0,p);runpy.run_module('pip',run_name='__main__')"
  cost['pip_install_attempts']+=1
  child('PIP',[str(python),'-I','-B','-c',bootstrap,str(pipwheel),'--isolated','--disable-pip-version-check','install',
       '--no-index','--no-deps','--no-cache-dir','--no-compile','--require-hashes','--report',str(root/'PIP_REPORT.json'),'-r',str(root/'requirements.lock')],90,60)
  need((root/'PIP_REPORT.json').stat().st_size<=4*MIB,'pip report bound')
  report=json.loads((root/'PIP_REPORT.json').read_bytes())
  actual={canonicalize_name(x['metadata']['name']):str(x['metadata']['version']) for x in report['install']}
  need(actual=={n:r['version'] for n,r in packages.items()},'pip exact19 versions')
  for item in report['install']:
   need(item['download_info']['archive_info']['hashes']['sha256']==packages[canonicalize_name(item['metadata']['name'])]['sha256'],'pip wheel SHA')
  cost['pip_check_attempts']+=1;child('PIP_CHECK',[str(python),'-I','-B','-m','pip','--isolated','check'],15,10)
  cost['tokenizer_child_attempts']+=1
  child('TOKENIZER',[str(python),'-I','-B',str(stage/'tokenizer_only_worker.py'),str(sp),sys.argv[2]],60,45)
  token=json.loads((root/'outputs/TOKENIZER_ADMISSION.json').read_bytes())
  need(token['completed'] is True and token['target_calls']==0,'qualification completed');completed=True
 except BaseException as error:
  failure={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
 finally:
  after=resource.getrusage(resource.RUSAGE_CHILDREN)
  result={'schema':'new32-tokenizer-setup-and-admission-result-v1','completed':completed,'failure':failure,
   'source_spec_sha256':hashlib.sha256(sb).hexdigest(),'costs':cost,'children':children,
   'parent_wall_before_evidence_seconds':time.monotonic()-start,'parent_own_CPU_seconds':time.process_time()-cpu,
   'waited_child_CPU_seconds':(after.ru_utime-usage.ru_utime)+(after.ru_stime-usage.ru_stime),
   'parent_peak_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
   'resource_scope':'normal configured-host CPU job; no GPU lease or target evaluation',
   'download_scope':'at most25 logical GET; redirects separate; valid prior-cache objects reused read-only',
   'automatic_retries':0,'model_weights_read_or_downloaded':False,'new_target_editor_candidate_or_training':0}
  put(root/'SETUP_RESULT.private.json',enc(result))
  print(json.dumps({'completed':completed,'failure':failure,'costs':cost,'through_fsync_wall_seconds':time.monotonic()-start}),flush=True)
 return 0 if completed else 2
if __name__=='__main__':raise SystemExit(main())
