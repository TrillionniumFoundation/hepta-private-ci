"""Consume fixed normal CPU600 owner receipts; no allocation or admission grant."""
import hashlib,json,os,resource,stat,sys
from pathlib import Path
OWNER_PROTOCOL_SHA256='1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9'
REQUEST_PROFILE='private-ml-cpu600-as16g-art96m-v1'
PROCESS_PROFILE={'name':'private-cpu-process-600-as16g-v1','wall_seconds':600,
 'cpu_soft_seconds':550,'cpu_hard_seconds':560,'address_space_bytes':16<<30,
 'file_bytes':4<<20,'nofile':64,'core_bytes':0,'nice':15,'affinity_count':1,
 'scope':'scientific-child-process','cgroup_enforced':False,
 'aggregate_memory_or_CPU_quota_claimed':False}
IDENTITY_KEYS=('job_id','payload_sha256','endpoint','kernel_id','session_id')
INPUT_NAME='hepta-input-attestation.json'
RESOURCE_NAME='hepta-process-resources.json'
LINK_NAME='OWNER_RECEIPTS.before.private.json'
def need(ok,message):
 if not ok:raise ValueError(message)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def decode(raw):
 def pairs(items):
  out={}
  for k,v in items:
   need(k not in out,'Duplicate receipt key');out[k]=v
  return out
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'Nonfinite JSON'))
def open_dir(path):
 p=Path(path);need(p.is_absolute() and p.as_posix()==str(path) and '..' not in p.parts,'Canonical absolute directory')
 fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
 try:
  for part in p.parts[1:]:
   n=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);os.close(fd);fd=n
  return fd
 except BaseException:os.close(fd);raise
def read_regular(path,cap,private=True):
 p=Path(path);parent=open_dir(p.parent)
 try:fd=os.open(p.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
 finally:os.close(parent)
 try:
  a=os.fstat(fd)
  need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==os.geteuid(),'Owned regular single-link file')
  need(not private or not a.st_mode&0o077,'Private mode')
  need(0<a.st_size<=cap,'Bounded file')
  with os.fdopen(os.dup(fd),'rb') as f:raw=f.read(cap+1)
  b=os.fstat(fd)
  need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink')),'Changed file')
  return raw
 finally:os.close(fd)
def proc_identity(pid):
 need(type(pid) is int and pid>0,'Positive PID')
 with open('/proc/'+str(pid)+'/stat','rb') as f:raw=f.read(65537)
 need(len(raw)<=65536,'Proc bound')
 tail=raw.decode().rsplit(')',1)[1].split()
 return {'pid':pid,'starttime_ticks':int(tail[19])}
def actual_limits():
 return {n:list(resource.getrlimit(k)) for n,k in (
  ('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),('FSIZE',resource.RLIMIT_FSIZE),
  ('NOFILE',resource.RLIMIT_NOFILE),('CORE',resource.RLIMIT_CORE))}
def scientific_limits():
 return {'CPU':[550,560],'AS':[512<<20,512<<20],'FSIZE':[4<<20,4<<20],'NOFILE':[64,64],'CORE':[0,0]}
def hex_digest(v):
 return type(v) is str and len(v)==64 and all(c in '0123456789abcdef' for c in v)
def expected_inventory(protocol,raw):
 names=[('frozen-sources.zip',protocol['source_archive']['identity']),
  ('original-basis.npz',protocol['input']['basis']['identity']),
  ('global-contract.json',protocol['input']['global_contract']['identity']),
  ('batch-contract.json',protocol['input']['batch_contract']['identity']),
  ('batch-protocol.json',identity(raw))]
 rows=[]
 for name,spec in names:
  need(set(spec)=={'bytes','sha256'} and type(spec['bytes']) is int and 0<spec['bytes']<=4<<20 and hex_digest(spec['sha256']),'Frozen flat input identity')
  rows.append({'name':name,**spec})
 need(sum(x['bytes'] for x in rows)<=8<<20,'Normal private total input cap')
 return sorted(rows,key=lambda x:x['name'])
def check_contract(protocol,raw,protocol_sha):
 need(hex_digest(protocol_sha) and identity(raw)['sha256']==protocol_sha and canonical(protocol)==raw,'Frozen canonical protocol')
 need(protocol['schema']=='pft.real-physical-prior-normal-owner-contract.v2'
      and protocol['state']=='FROZEN_OWNER_RECEIPTS_REQUIRED','Preparation does not admit science')
 need(protocol['requested_resource_profile']==REQUEST_PROFILE,'Normal request profile')
 need('normal_runtime_binding' not in protocol and 'allocation_identity_observed' not in protocol,'No prefilled allocation claim')
 runtime=protocol['expected_runtime']
 need(type(runtime) is dict and type(runtime.get('python_version')) is str
      and type(runtime.get('distribution_versions')) is dict
      and all(k in runtime['distribution_versions'] for k in ('numpy','threadpoolctl')),'Actual metadata-frozen runtime required')
 exp=protocol['owner_expectations']
 need(exp=={'protocol_module_sha256':OWNER_PROTOCOL_SHA256,'process_profile':PROCESS_PROFILE,
       'manifest_binding':'entry-constant-sha256','entry_binding':'normal-owner-code-sha256',
       'completion':'external-normal-terminal-and-after-input-receipt'},'Reviewed normal owner contract')
def require_identity(v):
 need(type(v) is dict and set(v)==set(IDENTITY_KEYS),'Normal owner identity fields')
 need(all(type(v[k]) is str and 0<len(v[k])<=8192 for k in IDENTITY_KEYS),'Bounded owner identity')
 need(hex_digest(v['payload_sha256']),'Payload SHA')
def verify_receipt_values(inp,res,protocol,raw,manifest_sha,entry_pin,input_root):
 need(type(inp) is dict and set(inp)==set(IDENTITY_KEYS)|{'schema','manifest_sha256','files','total_bytes','router_binding','all_file_bytes_verified_before_child','all_file_bytes_unchanged_after_child','input_root'},'Exact normal input receipt fields')
 need(type(res) is dict and set(res)=={'schema','profile','identity','code_sha256','actual_rlimits','affinity','nice','python','python_executable','pid','cgroup_enforced','source_imports_before_limits'},'Exact normal resource receipt fields')
 need(inp['schema']=='hepta-colab-private-input-attestation-cpu600-v1','Normal input schema')
 need(inp['all_file_bytes_verified_before_child'] is True and inp['all_file_bytes_unchanged_after_child'] is None,'Owner before phase')
 need(hex_digest(manifest_sha) and inp['manifest_sha256']==manifest_sha,'Externally fixed manifest SHA')
 need(inp['input_root']==str(input_root),'Normal input root')
 rows=expected_inventory(protocol,raw)
 need(type(inp['files']) is list and sorted(inp['files'],key=lambda x:x['name'])==rows,'All five original input identities')
 need(type(inp['total_bytes']) is int and inp['total_bytes']==sum(x['bytes'] for x in rows),'Input byte total')
 kernel={k:inp[k] for k in IDENTITY_KEYS};require_identity(kernel)
 need(res['identity']==kernel,'Same owner job/kernel/session')
 router=inp['router_binding']
 need(type(router) is dict and set(router)=={'task_id','intent_sha256','account_identity_sha256'}
      and router['task_id']==protocol['request_identity']
      and hex_digest(router['intent_sha256']) and hex_digest(router['account_identity_sha256']),'Normal router binding')
 need(res['schema']=='hepta-colab-private-process-resource-cpu600-v1'
      and res['profile']==PROCESS_PROFILE and res['cgroup_enforced'] is False
      and res['source_imports_before_limits'] is False,'Normal resource schema/profile')
 need(res['code_sha256']==entry_pin['sha256'],'Normal owner entry source SHA')
 need(type(res['pid']) is int and res['pid']>0,'Owner source PID')
 need(type(res['affinity']) is list and len(res['affinity'])==1
      and type(res['affinity'][0]) is int and res['affinity'][0]>=0
      and type(res['nice']) is int and res['nice']==15,'Normal one-core/nice15')
 limits=res['actual_rlimits'];need(type(limits) is dict and set(limits)==set(scientific_limits()),'Resource limit roster')
 for name,values in limits.items():
  need(type(values) is list and len(values)==2 and all(type(x) is int and x>=0 for x in values),'Finite integer rlimits')
  if name=='AS':
   need(512<<20<=values[0]<=values[1]<=16<<30,'Normal address-space cap with child headroom')
  else:need(values==scientific_limits()[name],'Required inherited limit')
 need(res['python']==sys.version and res['python_executable']==sys.executable,'Same owner Python identity')
 return {'owner_job_identity':kernel,'router_binding':router,
  'manifest_sha256':manifest_sha,'source_code_sha256':entry_pin['sha256'],
  'owner_process_pid':res['pid'],'process_profile':PROCESS_PROFILE,
  'external_normal_terminal_required':True}
def load_owner_files(work):
 ip=work/INPUT_NAME;rp=work/RESOURCE_NAME
 need(os.environ.get('HEPTA_PRIVATE_INPUT_ATTESTATION')==str(ip),'Normal attestation environment path')
 ib=read_regular(ip,65536);rb=read_regular(rp,65536)
 return ib,rb,decode(ib),decode(rb)
def check_input_bytes(input_root,protocol,raw):
 directory=open_dir(input_root)
 try:
  s=os.fstat(directory);need(s.st_uid==os.geteuid() and not s.st_mode&0o077,'Private owner input directory')
 finally:os.close(directory)
 expected=expected_inventory(protocol,raw)
 need({p.name for p in input_root.iterdir()}=={x['name'] for x in expected},'Exact private input namespace')
 for spec in expected:
  b=read_regular(input_root/spec['name'],4<<20)
  need(identity(b)=={k:spec[k] for k in ('bytes','sha256')},'Original private input bytes')
def capture_before(protocol,raw,protocol_sha,manifest_sha,source_path,work,input_root):
 check_contract(protocol,raw,protocol_sha)
 need(work==Path.cwd() and os.environ.get('HEPTA_PRIVATE_INPUT_ROOT')==str(input_root),'Normal source work/input roots')
 ib,rb,inp,res=load_owner_files(work)
 code=read_regular(source_path,4<<20,private=False);entry_pin=identity(code)
 binding=verify_receipt_values(inp,res,protocol,raw,manifest_sha,entry_pin,input_root)
 need(res['pid']==os.getpid() and res['actual_rlimits']==actual_limits()
      and res['affinity']==sorted(os.sched_getaffinity(0)) and res['nice']==os.getpriority(os.PRIO_PROCESS,0),'Actual bootstrap process resources')
 check_input_bytes(input_root,protocol,raw)
 return {'schema':'pft.normal-owner-before-link.v2','protocol_sha256':protocol_sha,
  'normal_owner_protocol_expected_sha256':OWNER_PROTOCOL_SHA256,
  'entry_path':str(source_path),'entry_identity':entry_pin,'work':str(work),'input_root':str(input_root),
  'source_process':proc_identity(os.getpid()),'binding':binding,
  'input_before_identity':identity(ib),'resource_identity':identity(rb),
  'input_before':inp,'resource_before':res,'scientific_completion_admitted':False}
def verify_chain(root,protocol,raw,protocol_sha,role):
 check_contract(protocol,raw,protocol_sha)
 need(role in ('supervisor','worker'),'Owner-chain role')
 lp=Path(os.environ['PFT_OWNER_LINK_PATH']);ls=os.environ['PFT_OWNER_LINK_SHA256']
 need(lp==root/LINK_NAME and hex_digest(ls),'Fixed owner-link path/SHA')
 lb=read_regular(lp,65536);need(identity(lb)['sha256']==ls,'Owner-link bytes')
 link=decode(lb);need(canonical(link)==lb and link['schema']=='pft.normal-owner-before-link.v2','Canonical owner link')
 need(link['protocol_sha256']==protocol_sha
      and link['normal_owner_protocol_expected_sha256']==OWNER_PROTOCOL_SHA256
      and link['scientific_completion_admitted'] is False,'Owner link is not completion')
 work=Path(link['work']);inputs=Path(link['input_root'])
 expected_root=work/('prior_science_'+protocol['parent']+'_'+str(protocol['batch_index']))
 need(work==Path.cwd() and root==expected_root
      and os.environ.get('HEPTA_PRIVATE_INPUT_ROOT')==str(inputs),'Original source/input roots')
 ib,rb,inp,res=load_owner_files(work)
 need(identity(ib)==link['input_before_identity'] and identity(rb)==link['resource_identity'],'Original owner receipt bytes unchanged')
 need(inp==link['input_before'] and res==link['resource_before'],'Owner receipt values')
 code=read_regular(Path(link['entry_path']),4<<20,private=False)
 need(identity(code)==link['entry_identity'],'Normal entry source bookend')
 binding=verify_receipt_values(inp,res,protocol,raw,link['binding']['manifest_sha256'],link['entry_identity'],inputs)
 need(binding==link['binding'],'Observed owner binding')
 parent_pid=os.getpid() if role=='supervisor' else os.getppid()
 need(res['pid']==parent_pid and proc_identity(parent_pid)==link['source_process'],'Live same-PID entry/supervisor identity')
 if role=='supervisor':need(actual_limits()==res['actual_rlimits'],'Actual supervisor limits')
 else:need(actual_limits()==scientific_limits(),'Actual science child limits')
 need(sorted(os.sched_getaffinity(0))==res['affinity'] and os.getpriority(os.PRIO_PROCESS,0)==15,'Actual affinity/nice')
 check_input_bytes(inputs,protocol,raw)
 need(proc_identity(parent_pid)==link['source_process'],'Parent process bookend')
 return {'link_identity':identity(lb),'binding':binding,'source_process':link['source_process'],
         'observer_process':proc_identity(os.getpid()),'role':role,
         'input_before_identity':identity(ib),'resource_identity':identity(rb)}
def compare_after_input_receipt(link,after_input_raw,resource_raw):
 need(link['schema']=='pft.normal-owner-before-link.v2','Owner before link')
 expected=dict(link['input_before']);expected['all_file_bytes_unchanged_after_child']=True
 need(decode(after_input_raw)==expected,'Exactly the normal after-input transition')
 need(identity(resource_raw)==link['resource_identity'],'Unchanged normal resource receipt')
 return {'after_input_identity':identity(after_input_raw),'resource_identity':identity(resource_raw),
         'external_normal_terminal_and_payload_contract_still_required':True,
         'scientific_completion_admitted':False}
