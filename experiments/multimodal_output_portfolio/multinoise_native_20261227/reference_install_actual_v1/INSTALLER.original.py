import ast
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time
import traceback
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-multinoise-native-reference-29c21622-20261226-v1')
OUT = ROOT / 'preparation' / 'source_install_v1'
ARCHIVE = ROOT / 'preparation' / 'source_install_v1.original.zip'
RECEIPT = ROOT / 'preparation' / 'SOURCE_INSTALL_RECEIPT.json'
SOURCE_SHA = '6765d653d09b8f561bf7057c0c817029b01a07ac12f8788fe51eb4de2805e6f5'
EXECUTOR_SHA = '6ccf341cee210c70f722e886c824b88a2f08bc9cc5a0e4fb8675d8391a596858'
PACKET_SHA = '34759eba7b50550632e9430ce4f636263fb8a0fc0e92a46a713b0174dd3923b2'
PYTHON_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
TEMPLATE_PINS = {
 'metadata/NORMAL_COMPILE.template.json': (830, 'd0d2d1e3db820c46260bfa64e6f496d3d4a909160d6d1b5f870a9059108fc537'),
 'metadata/PUBLICATION.template.json': (2597, 'bada2515a9bda3bd68aca0b41cd5622a512aacd4bd05c00acd2c765ada62eadb'),
 'metadata/COMPILE_AUTHORIZATION.template.json': (398, '7cb53fe0df01745c5cd15b3776b941768082d3f0ff922f32d89c20247f385c26')
}
START = time.monotonic()
START_UNIX = time.time()
resource.setrlimit(resource.RLIMIT_CPU, (30, 45))
resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
resource.setrlimit(resource.RLIMIT_FSIZE, (16777216, 16777216))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))

def need(ok, message):
 if not ok:
  raise ValueError(message)

def no_symlink(path):
 for p in [path, *path.parents]:
  if p.exists() or p.is_symlink():
   need(not p.is_symlink(), 'Symlink component: ' + str(p))

def identity(path, cap=16777216):
 no_symlink(path)
 fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
 try:
  st = os.fstat(fd)
  need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= cap, 'Regular singleton file/cap')
  sha = hashlib.sha256()
  total = 0
  while True:
   chunk = os.read(fd, 1048576)
   if not chunk:
    break
   total += len(chunk)
   sha.update(chunk)
  end = os.fstat(fd)
  need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns) ==
       (end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns,end.st_ctime_ns), 'File changed while reading')
  need(total == st.st_size, 'Whole-file length')
  return {'path':str(path), 'bytes':total, 'sha256':sha.hexdigest()}
 finally:
  os.close(fd)

def gate():
 need(time.monotonic()-START <= 70, 'Source installation cooperative boundary')

def write(path, data):
 no_symlink(path.parent)
 path.parent.mkdir(parents=True, exist_ok=True)
 no_symlink(path.parent)
 need(not path.exists() and not path.is_symlink(), 'Create-only destination exists: ' + str(path))
 fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
 try:
  with os.fdopen(fd, 'wb', closefd=True) as f:
   f.write(data)
   f.flush()
   os.fsync(f.fileno())
 except BaseException:
  raise
 got=identity(path)
 need(got['bytes']==len(data) and got['sha256']==hashlib.sha256(data).hexdigest(), 'Write readback')
 return got

def jwrite(name, value):
 return write(OUT/name, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode())

def token_row(name, value):
 return dict(name=name, bytes=len(value), sha256=hashlib.sha256(value).hexdigest())

def main():
 raw = sys.stdin.buffer.read(600001)
 need(len(raw)<=600000 and hashlib.sha256(raw).hexdigest()==sys.argv[1], 'Exact bounded stdin')
 data=json.loads(raw)
 need(data['schema']=='repo-audit.multinoise-native-source-install-input.v1', 'Input schema')
 script=data['installer_source'].encode()
 need(hashlib.sha256(script).hexdigest()==sys.argv[2], 'Installer source identity')
 job=os.environ.get('HEPTA_RUNTIME_JOB_ID','')
 need(re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job) is not None, 'Actual normal job id')
 need(sys.executable=='/usr/bin/python3.14', 'Fixed interpreter')
 py=identity(Path(sys.executable),8000000)
 need(py['bytes']==7477160 and py['sha256']==PYTHON_SHA, 'Fixed interpreter identity')
 pbytes=data['source_packet_text'].encode()
 need(len(pbytes)==108945 and hashlib.sha256(pbytes).hexdigest()==PACKET_SHA, 'Exact source packet')
 packet=json.loads(pbytes)
 need(packet['Rust_compiler_calls']==packet['candidate_numeric_executions']==packet['test_executions']==0, 'Source-only packet')
 rows=packet['files']
 need(len(rows)==15 and len({r['name'] for r in rows})==15, 'Fifteen unique packet files')
 values={}
 for r in rows:
  n=r['name']
  need(n.startswith(('source/','execution/')) and '..' not in Path(n).parts and not Path(n).is_absolute(), 'Safe packet member')
  b=r['text'].encode()
  need(len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256'], 'Packet member identity: '+n)
  values[n]=b
 need(hashlib.sha256(values['source/SOURCE_MANIFEST.json']).hexdigest()==SOURCE_SHA, 'Source MF')
 need(hashlib.sha256(values['execution/EXECUTOR_MANIFEST.json']).hexdigest()==EXECUTOR_SHA, 'Executor MF')
 for prefix,mf_name,count in [('source','SOURCE_MANIFEST.json',11),('execution','EXECUTOR_MANIFEST.json',2)]:
  mf=json.loads(values[prefix+'/'+mf_name])
  need(len(mf['files'])==count and len({r['name'] for r in mf['files']})==count, 'Nested manifest count')
  want={prefix+'/'+mf_name}
  for r in mf['files']:
   n=prefix+'/'+r['name']; b=values[n];want.add(n)
   need(len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256'], 'Nested manifest member')
  need(want=={n for n in values if n.startswith(prefix+'/')}, 'Complete nested manifest')
 templates=data['templates']
 need(set(templates)==set(TEMPLATE_PINS)|{'metadata/OPERATOR_INSTRUCTIONS.json'}, 'Four exact templates')
 for n,text in templates.items():
  b=text.encode();pin=data['template_identities'][n]
  need(len(b)==pin['bytes'] and hashlib.sha256(b).hexdigest()==pin['sha256'], 'Template input identity')
  if n in TEMPLATE_PINS:
   need((len(b),hashlib.sha256(b).hexdigest())==TEMPLATE_PINS[n], 'Frozen template pin')
  values[n]=b
 need(json.loads(values['metadata/OPERATOR_INSTRUCTIONS.json'])['fixed_remote_root']==str(ROOT), 'Fixed source root')
 plan=json.loads(values['execution/COMPILE_PLAN.json'])
 need(plan['fixed_root']==str(ROOT), 'Frozen plan root')
 publication=json.loads(values['metadata/PUBLICATION.template.json'])
 need(publication['publication_verified'] is False, 'Template remains unauthorised')
 need(publication['files']==[{k:r[k] for k in ['bytes','name','sha256']} for r in rows], 'Publication complete source files')
 auth=json.loads(values['metadata/COMPILE_AUTHORIZATION.template.json'])
 need(auth['compile_only_authorized'] is False and auth['candidate_execution_authorized'] is False, 'No compiler/science authority')
 expected=[token_row(n,b) for n,b in sorted(values.items())]
 no_symlink(ROOT)
 OUT.mkdir(parents=True, exist_ok=False)
 write(OUT/'INSTALLER.original.py',script)
 write(OUT/'STDIN.original.json',raw)
 jwrite('ENVIRONMENT_BEFORE.json', {'normal_job_id':job,'python':py,'started_unix':START_UNIX,'limits':{'normal_wall':90,'cooperative_wall':70,'cpu_soft_hard':[30,45],'address_space':536870912},'scope':'source installation plus Python AST/compile only','rustc_calls':0,'candidate_imports':0,'numeric_calls':0})
 jwrite('INPUT_EXPECTED.json',expected)
 before=[]
 for n,b in sorted(values.items()):
  path=ROOT/n
  no_symlink(path)
  if path.exists():
   got=identity(path)
   need(got['bytes']==len(b) and got['sha256']==hashlib.sha256(b).hexdigest(), 'Existing destination differs: '+n)
   before.append(dict(name=n,status='EXISTING_EXACT_READ_ONLY',**got))
  else:
   before.append(dict(name=n,status='ABSENT'))
 jwrite('SOURCE_BEFORE.json',before)
 created=[];existing=[]
 for n,b in sorted(values.items()):
  gate();path=ROOT/n
  if path.exists():
   got=identity(path)
   need(got['bytes']==len(b) and got['sha256']==hashlib.sha256(b).hexdigest(), 'Existing changed before install')
   existing.append(n)
  else:
   write(path,b);created.append(n)
 ast_rows=[]
 for n,b in sorted(values.items()):
  if n.endswith('.py'):
   gate()
   tree=ast.parse(b,filename=str(ROOT/n))
   code=compile(tree,str(ROOT/n),'exec',dont_inherit=True)
   del code,tree
   ast_rows.append(dict(name=n,ast_passed=True,compile_only_passed=True,executed=False))
 need([r['name'] for r in ast_rows]==['execution/COMPILE_ONLY.py'], 'Exactly one Python executor check')
 after=[]
 for n,b in sorted(values.items()):
  got=identity(ROOT/n)
  need(got['bytes']==len(b) and got['sha256']==hashlib.sha256(b).hexdigest(), 'Installed exact source: '+n)
  after.append(dict(name=n,**got))
 jwrite('SOURCE_AFTER.json',after)
 result={'schema':'repo-audit.multinoise-native-source-install-result.v1','passed':True,'normal_job_id':job,'fixed_root':str(ROOT),'source_members':15,'template_members':4,'created':created,'existing_exact_untouched':existing,'python_checks':ast_rows,'source_manifest_sha256':SOURCE_SHA,'executor_manifest_sha256':EXECUTOR_SHA,'source_packet_sha256':PACKET_SHA,'rust_compiler_calls':0,'Rust_product_executions':0,'candidate_imports':0,'numeric_or_target_calls':0}
 jwrite('RESULT.json',result)
 return result,values

passed=False;error=None;result=None;values={};archive_info=None;member_rows=[]
try:
 result,values=main();passed=True
except BaseException as exc:
 error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
 if OUT.exists():
  try:jwrite('FAILURE.json',error)
  except BaseException:pass
finally:
 if OUT.exists():
  usage=resource.getrusage(resource.RUSAGE_SELF)
  try:jwrite('PROCESS.json',{'status':'PASSED' if passed else 'FAILED','error':error,'elapsed_seconds':time.monotonic()-START,'cpu_user_seconds':usage.ru_utime,'cpu_system_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,'rustc_calls':0,'numeric_calls':0})
  except BaseException as exc:
   passed=False;error={'type':type(exc).__name__,'message':str(exc),'stage':'PROCESS retention'}
  try:
   members=[(p,'preparation/'+p.name) for p in sorted(OUT.iterdir()) if p.is_file()]
   members += [(ROOT/n,'installed/'+n) for n in sorted(values) if (ROOT/n).is_file()]
   need(len(members)<=48,'Archive member cap')
   for p,n in members:
    row=identity(p);member_rows.append(dict(name=n,**row))
   jwrite('FILE_MANIFEST.json',member_rows)
   members.append((OUT/'FILE_MANIFEST.json','preparation/FILE_MANIFEST.json'))
   no_symlink(ARCHIVE.parent)
   with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p,n in members:z.write(p,n)
   with ARCHIVE.open('rb') as f:os.fsync(f.fileno())
   archive_info=identity(ARCHIVE)
   need(archive_info['bytes']<=16777216,'Archive total cap')
   with zipfile.ZipFile(ARCHIVE) as z:
    need(z.namelist()==[n for p,n in members], 'Archive names/order')
    for p,n in members:
     h=hashlib.sha256();count=0
     with z.open(n) as f:
      while True:
       b=f.read(1048576)
       if not b:break
       count+=len(b);h.update(b)
     original=identity(p)
     need(count==original['bytes'] and h.hexdigest()==original['sha256'],'Archive full member SHA/CRC/EOF')
   receipt={'schema':'repo-audit.multinoise-native-source-install-receipt.v1','passed':passed,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'archive':archive_info,'members':len(members),'all_member_SHA_CRC_EOF_verified':True,'error':error,'output':str(OUT),'source_root':str(ROOT),'rustc_calls':0,'numeric_calls':0}
   write(RECEIPT,(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
  except BaseException as exc:
   passed=False;error={'type':type(exc).__name__,'message':str(exc),'stage':'archive/final receipt','traceback':traceback.format_exc()}
 print(json.dumps({'passed':passed,'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'output':str(OUT),'receipt':str(RECEIPT),'archive':archive_info,'source_members':15 if result else None,'templates':4 if result else None,'python_AST_compile_checks':1 if result else None,'rustc_calls':0,'numeric_calls':0,'error':error},sort_keys=True),flush=True)
sys.exit(0 if passed else 1)
