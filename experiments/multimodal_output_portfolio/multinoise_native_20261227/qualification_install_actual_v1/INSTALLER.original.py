import ast,hashlib,json,os,re,resource,stat,sys,time,traceback,zipfile
from pathlib import Path
ROOT=Path('/home/qian-qi/work/ndu-multinoise-native-qualification-29c21622-20261226-v1')
OUT=ROOT/'preparation/source_install_v1'
ZIP=ROOT/'preparation/source_install_v1.original.zip'
RECEIPT=ROOT/'preparation/SOURCE_INSTALL_RECEIPT.json'
PACKET_SHA='0cc3ddee1054b752310a32fc3b354d63725b77ff2f3c5f8763bf189297348f94'
SOURCE_SHA='8d9eb48577d7502a771f3c87a29c9af09e2bcf914990697e7f624fa806bbb3fe'
start=time.monotonic();values={};passed=False;failure=None;archive=None;errors=[]
resource.setrlimit(resource.RLIMIT_CPU,(30,45));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
def need(ok,message):
 if not ok:raise ValueError(message)
def gate():need(time.monotonic()-start<=70,'Before-next-source-operation wall bound')
def safe(p):
 for q in (p,*p.parents):need(not q.is_symlink(),'No symlink path')
def ident(p,cap=16777216):
 safe(p);h=hashlib.sha256();n=0
 with p.open('rb') as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,'Bounded regular single-link file')
  while True:
   b=f.read(1048576)
   if not b:break
   h.update(b);n+=len(b)
  z=os.fstat(f.fileno())
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and n==a.st_size,'Stable complete file')
 return {'path':str(p),'bytes':n,'sha256':h.hexdigest()}
def write(p,b):
 safe(p);p.parent.mkdir(parents=True,exist_ok=True);safe(p)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 got=ident(p);need(got['bytes']==len(b) and got['sha256']==hashlib.sha256(b).hexdigest(),'Full write readback')
 return got
def save(n,d):return write(OUT/n,(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2)+chr(10)).encode())
try:
 raw=sys.stdin.buffer.read(300001)
 need(len(raw)<=300000 and hashlib.sha256(raw).hexdigest()==sys.argv[1],'Exact bounded stdin')
 data=json.loads(raw);need(data['schema']=='repo-audit.native-qualification-source-install-input.v1','Input schema')
 installer=data['installer_source'].encode();need(hashlib.sha256(installer).hexdigest()==sys.argv[2],'Exact installer source')
 job=os.environ.get('HEPTA_RUNTIME_JOB_ID','');need(re.fullmatch('[0-9a-f]+-[0-9a-f]+-[0-9a-f]+',job) is not None,'Actual normal job')
 need(sys.executable=='/usr/bin/python3.14','Fixed Python')
 py=ident(Path(sys.executable),8000000)
 need(py['bytes']==7477160 and py['sha256']=='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41','Actual interpreter pin')
 pbytes=data['source_packet_text'].encode()
 need(len(pbytes)==63848 and hashlib.sha256(pbytes).hexdigest()==PACKET_SHA,'Original qualification packet')
 packet=json.loads(pbytes);need(packet['candidate_executions']==0 and packet['future_actual_compile_binding_present'] is False,'No actual compile binding')
 rows=packet['files'];need(len(rows)==len({r['name'] for r in rows})==13,'Thirteen exact members')
 for r in rows:
  n=r['name'];need(not Path(n).is_absolute() and '..' not in Path(n).parts and n.startswith(('source/','metadata/')),'Safe fixed member')
  b=r['text'].encode();need(len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256'],'Packet member identity')
  values[n]=b
 mf=json.loads(values['source/SOURCE_MANIFEST.json'])
 need(hashlib.sha256(values['source/SOURCE_MANIFEST.json']).hexdigest()==SOURCE_SHA,'Qualification source MF')
 need(len(mf['files'])==8 and {r['name'] for r in mf['files']}=={'NATIVE_BINDING.json','PLAN.json','README_ZH.md','qbuild.py','qio.py','qtests.py','qwire.py','run_qualification.py'},'Exact eight payloads')
 for r in mf['files']:
  b=values['source/'+r['name']];need(len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256'],'Nested source identity')
 binding=json.loads(values['metadata/COMPILE_BINDING.template.json'])
 need(binding['normal_job_id'] is None and binding['compile_commit'] is None and binding['normal_status']['path'] is None and binding['normal_logs']['path'] is None,'Compile success stays unknown')
 need(all(binding['artifacts'][r]['bytes'] is None and binding['artifacts'][r]['sha256'] is None for r in ('worker','tests')),'No fabricated ELF')
 auth=json.loads(values['metadata/QUALIFICATION_AUTHORIZATION.template.json'])
 need(auth['execution_authorized'] is False and auth['compile_binding_sha256'] is None and auth['recompile'] is False,'Qualification remains unauthorized')
 pub=json.loads(values['metadata/PUBLICATION.template.json'])
 need(pub['publication_verified'] is False and pub['commit'] is None and pub['tree'] is None,'Publication remains template')
 req=json.loads(values['metadata/NORMAL_QUALIFICATION.template.json'])
 need(req['cwd']==str(ROOT) and req['args'][2]==str(ROOT/'source/run_qualification.py'),'Frozen future root')
 safe(ROOT);OUT.mkdir(parents=True,exist_ok=False)
 write(OUT/'INSTALLER.original.py',installer);write(OUT/'STDIN.original.json',raw)
 save('ENVIRONMENT_BEFORE.json',{'normal_job_id':job,'python':py,'operation':'source-copy-and-AST-only','candidate_imports':0,'test_worker_calls':0,'rustc_calls':0})
 before=[]
 for n,b in sorted(values.items()):
  safe(ROOT/n);need(not (ROOT/n).exists(),'Create-only member already exists: '+n)
  before.append({'name':n,'status':'ABSENT'})
 save('SOURCE_BEFORE.json',before)
 save('INPUT_EXPECTED.json',[{'name':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in sorted(values.items())])
 for n,b in sorted(values.items()):gate();write(ROOT/n,b)
 ast_rows=[]
 for n,b in sorted(values.items()):
  if n.endswith('.py'):
   gate();tree=ast.parse(b,filename=str(ROOT/n));del tree
   ast_rows.append({'name':n,'AST_passed':True,'imported_or_executed':False})
 need(len(ast_rows)==5,'Five AST only')
 after=[]
 for n,b in sorted(values.items()):
  got=ident(ROOT/n);need(got['bytes']==len(b) and got['sha256']==hashlib.sha256(b).hexdigest(),'Exact installed member')
  after.append({'name':n,**got})
 save('SOURCE_AFTER.json',after)
 result={'schema':'repo-audit.native-qualification-source-install-result.v1','passed':True,'normal_job_id':job,'fixed_root':str(ROOT),'source_payloads':8,'source_members_including_manifest':9,'templates':4,'created_members':13,'AST_checks':ast_rows,'source_manifest_sha256':SOURCE_SHA,'source_packet_sha256':PACKET_SHA,'actual_compile_binding_present':False,'candidate_imports':0,'test_worker_calls':0,'rustc_calls':0,'numeric_target_calls':0}
 save('RESULT.json',result);passed=True
except BaseException as e:
 failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
 if OUT.exists():
  try:save('FAILURE.json',failure)
  except BaseException as inner:errors.append({'stage':'failure_save','error':repr(inner)})
finally:
 if OUT.exists():
  try:
   if not (OUT/'SOURCE_AFTER.json').exists():
    save('SOURCE_AFTER.json',[{'name':n,**ident(ROOT/n)} for n in sorted(values) if (ROOT/n).is_file()])
   use=resource.getrusage(resource.RUSAGE_SELF)
   save('PROCESS.json',{'status':'PASSED' if passed else 'FAILED','error':failure,'wall_seconds':time.monotonic()-start,'user_seconds':use.ru_utime,'system_seconds':use.ru_stime,'max_rss_kib':use.ru_maxrss,'rustc_calls':0,'candidate_calls':0})
   members=[(p,'preparation/'+p.name) for p in sorted(OUT.iterdir()) if p.is_file()]
   members += [(ROOT/n,'installed/'+n) for n in sorted(values) if (ROOT/n).is_file()]
   need(len(members)<=40,'Static archive member cap')
   mfrows=[{'name':n,**ident(p)} for p,n in members]
   save('FILE_MANIFEST.json',mfrows);members.append((OUT/'FILE_MANIFEST.json','preparation/FILE_MANIFEST.json'))
   with zipfile.ZipFile(ZIP,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p,n in members:z.write(p,n)
   with ZIP.open('rb') as f:os.fsync(f.fileno())
   archive=ident(ZIP)
   with zipfile.ZipFile(ZIP) as z:
    need(z.namelist()==[n for p,n in members],'Exact static archive names/order')
    for p,n in members:
     h=hashlib.sha256();size=0
     with z.open(n) as f:
      while True:
       b=f.read(1048576)
       if not b:break
       h.update(b);size+=len(b)
     original=ident(p);need(size==original['bytes'] and h.hexdigest()==original['sha256'],'All static member SHA/CRC/EOF')
   receipt={'schema':'repo-audit.native-qualification-source-install-receipt.v1','passed':passed and failure is None and not errors,'error':failure,'finalization_errors':errors,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'archive':archive,'members':len(members),'all_SHA_CRC_EOF_verified':True,'source_root':str(ROOT),'output':str(OUT),'rustc_calls':0,'candidate_calls':0}
   write(RECEIPT,(json.dumps(receipt,sort_keys=True,indent=2)+chr(10)).encode())
  except BaseException as e:passed=False;errors.append({'stage':'finalization','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
 print(json.dumps({'passed':passed and failure is None and not errors,'error':failure,'finalization_errors':errors,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'archive':archive,'receipt':str(RECEIPT),'output':str(OUT),'rustc_calls':0,'candidate_calls':0},sort_keys=True),flush=True)
sys.exit(0 if passed and failure is None and not errors else 1)
