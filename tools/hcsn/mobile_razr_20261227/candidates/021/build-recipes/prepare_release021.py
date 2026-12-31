#!/usr/bin/env python3
"""Prepare current021 signing/installation inputs; never access the phone or credentials."""
from pathlib import Path
import argparse,copy,hashlib,json,os,stat,zipfile
import xml.etree.ElementTree as ET
R=Path('/home/qq/hepta-razr-final-e20-20261229')
T=Path('/tmp/hepta-root021-final-e20-20261231')
REL=T/'release568766021-r1'
B=T/'app-candidate021-unsigned-r1/build-r1'
CERT='202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
def need(x,msg):
 if not x:raise RuntimeError(msg)
def raw(p):
 p=Path(p);s=p.lstat()
 need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'canonical input')
 b=p.read_bytes();a=p.lstat()
 need(len(b)==s.st_size and all(getattr(a,k)==getattr(s,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'changed input')
 return b
def pin(p):
 b=raw(p);return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def checked(p,h):
 need(pin(p)['sha256']==h,'input digest: '+str(p));return Path(p)
def refcheck(r):
 v=pin(r['path']);need(all(v[k]==r[k] for k in ('path','bytes','sha256')),'input pin');return Path(r['path'])
def load(p):return json.loads(raw(p))
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 os.chmod(p,0o600);return pin(p)
def archive(p):
 with zipfile.ZipFile(p) as z:
  names=z.namelist();need(len(names)==len(set(names)) and names,'archive duplicates')
  need(all(not n.startswith('/') and '..' not in Path(n).parts for n in names),'unsafe archive')
  return {n:z.read(n) for n in names}
def inventory(p):return {n:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest()) for n,b in archive(p).items()}
def contains(v,ref):
 if type(v) is dict:
  if all(v.get(k)==value for k,value in ref.items()):return True
  return any(contains(x,ref) for x in v.values())
 return type(v) is list and any(contains(x,ref) for x in v)
def common():
 build=load(checked(B/'BUILD-RESULT.json','b8485af7483a5454f670f25652feb277ffd59bd707a59e7e31472beda5c2df1d'))
 need(build['pass'] is True and build['version_code']==568766021 and build['version_name']=='0.568766021.0-hcsn-local-bg','current built version')
 refcheck(build['compiled_jar']);refcheck(build['apk']);refcheck(build['source_manifest'])
 comp=load(refcheck(build['composition']))
 need(comp['pass'] is True and comp['jar']==build['compiled_jar'] and comp['class_count']==2768,'composed current JAR')
 for row in build['final_qualifications']:
  q=load(refcheck(row['file']));need(q[row['pass_key']] is True and contains(q,build['compiled_jar']),'current actual JAR qualification: '+row['name'])
 for c in comp['components']:
  for s in c['source_files']:refcheck(s)
 checked(T/'sign_hcsn_candidate021.py','a1f8706296e6cb881b4afc1ce379128695df56bef9fcea0c40dd099e216b3d4e')
 checked(T/'install_hcsn_candidate021.py','810cf42659c3989b3a60e5c95cc90a80f21176db3d05df1b6ef0790d70da78f1')
 checked(T/'RELEASE-HELPER-DERIVATION.json','e0b7603a7cb7b275a0616cddc3bae4deae2f65b94df51e59e900c5ceb4911a68')
 return build,comp
def signing():
 build,comp=common();need(not REL.exists(),'new release required');REL.mkdir(mode=0o700)
 old=archive(refcheck(comp['parent']));new=archive(refcheck(comp['jar']))
 delta={n:hashlib.sha256(b).hexdigest() for n,b in new.items() if n not in old or b!=old[n]}
 expected={}
 for c in comp['components']:
  need(not(set(expected)&set(c['class_delta_sha256'])),'component overlap');expected.update(c['class_delta_sha256'])
 need(set(old)<=set(new) and delta==expected and len(delta)==18 and len(set(new)-set(old))==6,'independent class composition')
 crep=save(REL/'INDEPENDENT-COMPOSITION.json',dict(**{'pass':True},actual_final_jar=comp['jar'],parent=comp['parent'],changed=12,added=6,preserved=2750,phone_operations=0))
 parent=load(checked(T/'PARENT020-PACKAGE-INPUTS.json','78f1eb875cce5ede95c2da9e01292b14c1d10fc00a7730bc8f5b7dff40c5478a'))
 before=archive(refcheck(parent['apk']));after=archive(refcheck(build['apk']))
 changed={n for n in before if before[n]!=after.get(n)}
 need(set(before)==set(after) and changed=={'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'},'independent APK payload')
 a=ET.fromstring(raw(refcheck(parent['manifest_source'])));b=ET.fromstring(raw(B/'AndroidManifest.xml'));ns='{http://schemas.android.com/apk/res/android}'
 need(b.get(ns+'versionCode')=='568766021' and b.get(ns+'versionName')=='0.568766021.0-hcsn-local-bg','manifest version')
 for k in ('versionCode','versionName'):b.set(ns+k,a.get(ns+k))
 need(ET.tostring(a)==ET.tostring(b),'manifest scope change')
 need(not any(n.get(ns+'name')=='android.permission.INTERNET' for n in b.iter()),'internet permission')
 arep=save(REL/'INDEPENDENT-APK-PAYLOAD-COMPARISON.json',dict(**{'pass':True},parent=parent['apk'],actual_unsigned_apk=build['apk'],changed=sorted(changed),all_other_payloads_equal=True,permissions_unchanged=True,phone_operations=0))
 payload=save(REL/'REVIEWED-APK-PAYLOAD.json',inventory(build['apk']['path']))
 original=checked(R/'release568766020-r1/SIGNING-INPUT.json','17b323d48ecd9f12867db5b5c481eae7899ffdd3e9b16c1f26730a0f8c1e235f')
 value=copy.deepcopy(load(original))
 value.update(version_code=568766021,version_name='0.568766021.0-hcsn-local-bg',output_dir=str(REL/'sign-r1'),
  source_revision='app-candidate021-unsigned-r1/build-r1',unsigned_apk=pin(build['apk']['path']),payload_manifest=payload,
  qualification_ready=True,source_complete=False,source_restoration_claimed=False,business_phone_qualified=False,
  independent_byte_reproducibility_claimed=False,general_foundation_completion_claimed=False,
  all_required_behavior_groups_executed=True,current_qualification_scope='three changed components plus432 inherited HOST core checks; other020 classes preserved',
  original_full_suites_all_pass=False,retained_structural_refusals=1,legacy_model_admission=False)
 toolroot=str(Path(value['tools']['apksigner']['path']).parent)
 if toolroot not in value['tool_roots']:value['tool_roots'].append(toolroot)
 value['historical_evidence_scope']='Prior020 lineage only; no old phone or HOST result is claimed as a new021 run.'
 value['evidence']={'actual_production_build':pin(B/'BUILD-RESULT.json'),'actual_class_composition':build['composition'],
  'source_manifest':build['source_manifest'],'source_lineage':comp['source_lineage'],'independent_composition':crep,
  'independent_apk_comparison':arep,'signer_source':pin(T/'sign_hcsn_candidate021.py'),'installer_source':pin(T/'install_hcsn_candidate021.py'),
  'preparer_source':pin(Path(__file__).resolve()),'helper_derivation':pin(T/'RELEASE-HELPER-DERIVATION.json'),'parent020_signing_input':pin(original)}
 for q in build['final_qualifications']:value['evidence']['current_'+q['name']]=q['file']
 for n in ('APK-PAYLOAD-PRESERVATION.json','JSON-ABI-APK.json','JSON-ABI-JAR.json','STRICT-ABI-PRESERVATION.json','SYNTHETIC-ACCESSOR-CLOSURE.json','SYNTHETIC-ACCESSOR-DEX.json'):
  value['evidence'][n]=pin(B/n)
 for r in value['evidence'].values():refcheck(r)
 signing_input=save(REL/'SIGNING-INPUT.json',value)
 gates=save(REL/'HOST-GATE-QUALIFICATION.json',dict(schema='hepta021.current-release-host-gates.v1',**{'pass':True},
  actual_final_jar=build['compiled_jar'],actual_unsigned_apk=build['apk'],final_qualifications=build['final_qualifications'],
  source_complete=False,phone_operations=0,private_credential_files_read=False,signed=False,installed=False,
  original_refusal_retained=True,signing_input=signing_input))
 result=save(REL/'SIGNING-PREPARATION-RESULT.json',dict(prepared=True,signing_input=signing_input,gates=gates,phone_operations=0,
  private_credential_files_read=False,signing_executed=False,installer_executed=False))
 print(json.dumps(dict(prepared=True,result=result,signing_input=signing_input)),flush=True)
def installation():
 build,comp=common();signed=load(REL/'sign-r1/RESULT.json');si=load(REL/'SIGNING-INPUT.json')
 need(signed['passed'] is True and signed['signed'] is True and signed['signer_invocations']==1 and signed['certificate_sha256']==CERT,'actual signing')
 need(signed['input_sha256']==pin(REL/'SIGNING-INPUT.json')['sha256'] and signed['original_payload_unchanged'] is True and signed['no_internet_permission'] is True,'signing input link')
 refcheck(signed['actual_signed_apk'])
 original=checked(R/'release568766020-r1/INSTALL-BINDING.json','fb15cd2beb0a4ca4a46d598009ebeb72442e99a40edee7e75707a92c10eab1e2')
 binding=copy.deepcopy(load(original))
 binding.update(installer=pin(T/'install_hcsn_candidate021.py'),signature_result=pin(REL/'sign-r1/RESULT.json'),signed_apk=signed['actual_signed_apk'])
 binding['evidence']=dict(si['evidence'],signing_input=pin(REL/'SIGNING-INPUT.json'),parent020_install_binding=pin(original))
 for table in ('dependencies','tools','evidence'):
  for r in binding[table].values():refcheck(r)
 refcheck(binding['runtime_config'])
 out=save(REL/'INSTALL-BINDING.json',binding)
 result=save(REL/'INSTALL-PREPARATION-RESULT.json',dict(prepared=True,binding=out,phone_operations=0,
  expected_source_apk_sha256='d1a6dcfcc78f028d3aef2b1179c6e61157a4288e9a2fb429be9dc95861e741ee',
  runtime_config_preserved=True,device_and_mutex_guards_unchanged=True,all_parent020_dependency_bytes_preserved=True,
  signature_result=binding['signature_result'],signed_apk=binding['signed_apk'],installer=binding['installer'],installer_executed=False))
 print(json.dumps(dict(prepared=True,result=result,binding=out)),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--mode',choices=('signing','install'),required=True);a=p.parse_args()
 signing() if a.mode=='signing' else installation()
