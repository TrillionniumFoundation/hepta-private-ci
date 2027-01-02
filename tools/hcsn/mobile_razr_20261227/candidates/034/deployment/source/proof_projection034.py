"""Pure HOST projection for the already verified signed034 controller input."""
import copy, hashlib, json, stat, types
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
GATE={'path':str(ROOT/'source-gate-r1/controller_factory_functional_gate034.py'),'bytes':12979,'sha256':'89e7bb9be0540c42108ca95d568f393a6157d92e99e14a0b3a5961a37235a1c6'}

def need(ok,why):
 if not ok:raise RuntimeError('PROJECTION034_'+why)
def short(row):return {k:row[k]for k in('path','bytes','sha256')}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read_ref(row):
 need(type(row)is dict and set(row)=={'path','bytes','sha256'},'closed file pin')
 p=Path(row['path']);s=p.lstat()
 need(p.is_absolute()and p.resolve()==p and stat.S_ISREG(s.st_mode)and s.st_nlink==1,'regular file')
 raw=p.read_bytes();z=p.lstat()
 need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
      and len(raw)==row['bytes']and sha(raw)==row['sha256'],'unchanged pinned input')
 return raw
def ref(p):
 raw=p.read_bytes();return {'path':str(p),'bytes':len(raw),'sha256':sha(raw)}
def verify_actual034(request):
 raw=read_ref(GATE);g=types.ModuleType('projection034_original_gate');g.__file__=GATE['path']
 exec(compile(raw,GATE['path'],'exec'),g.__dict__)
 original=g.verify_actual034(request);proof=copy.deepcopy(original)
 need(proof['passed']is True and proof['phone_operations']==0,'original proof')
 observed={k:read_ref(proof['actual_refs'][k])for k in('build_result','sign_result','signing_input')}
 b=json.loads(observed['build_result']);s=json.loads(observed['sign_result']);cfg=json.loads(observed['signing_input'])
 bc=ref(ROOT/'build-r1/BUILD-COMPLETE.json');vc=ref(ROOT/'verify-r2/VERIFICATION-COMPLETE.json')
 build_complete=json.loads(read_ref(bc));verify_complete=json.loads(read_ref(vc))
 need(build_complete['passed']is True and short(build_complete['result'])==proof['actual_refs']['build_result']
      and short(build_complete['apk'])==proof['unsigned_apk_ref'],'actual build completion')
 need(verify_complete['passed']is True and short(verify_complete['report'])==proof['actual_refs']['functional_verification']
      and verify_complete['candidate_apk']==proof['unsigned_apk_ref'],'actual verification completion')
 commands=[x for x in s['commands']if x['label']=='signed-certificate']
 need(len(commands)==1 and commands[0]['returncode']==0 and commands[0]['network_disabled']is True,'original signature command')
 c=commands[0]
 proof['actual_refs'].update(build_complete=bc,verification_complete=vc)
 proof['signature_verification']={'evidence_source':'actual_passed_functional034_signer_signed-certificate_command',
  'new_verification_invocation':False,'sign_result_ref':proof['actual_refs']['sign_result'],
  'tool':short(cfg['tools']['apksigner']),'java':short(cfg['tools']['java']),
  'stdout':{'bytes':c['stdout_bytes'],'sha256':c['stdout_sha256']},
  'stderr':{'bytes':c['stderr_bytes'],'sha256':c['stderr_sha256']},'exit_code':0,'timed_out':False,
  'certificate_sha256':s['certificate_sha256'],'apk_sha256':proof['product']['apk']['sha256']}
 for k,old in observed.items():need(read_ref(proof['actual_refs'][k])==old,'evidence unchanged')
 read_ref(bc);read_ref(vc);need(read_ref(GATE)==raw,'gate unchanged')
 proof['controller_projection_source']=ref(Path(__file__).resolve())
 proof['controller_projection_phone_operations']=0
 need({k:proof[k]for k in original}=={**original,'actual_refs':proof['actual_refs']},'original fields preserved except additional completion refs')
 return proof
