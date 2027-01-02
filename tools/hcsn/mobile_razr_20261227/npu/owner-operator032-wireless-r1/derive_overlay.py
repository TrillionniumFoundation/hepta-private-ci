#!/usr/bin/env python3
"""Derive only changed HOST sources from frozen r3/r4; no phone commands."""
from pathlib import Path
import argparse,difflib,hashlib,json
BASE_HOST=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/instrumentation-owner-operator-source-r3')
BASE_MANIFEST='260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219'
R4_SHA='6f444afc71bf8b4478304d7e1d5c89fe5a5146f8e733a7c77b44549d4469ba47'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,why):
 if not ok:raise RuntimeError(why)
def one(s,a,b):
 need(s.count(a)==1,'unique frozen replacement: '+a);return s.replace(a,b,1)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--basis',type=Path,required=True);p.add_argument('--r4',type=Path,required=True);args=p.parse_args()
 here=Path(__file__).resolve().parent;raw=(args.basis/'SOURCE-MANIFEST.json').read_bytes()
 need(sha(raw)==BASE_MANIFEST,'published r3 manifest');manifest=json.loads(raw)
 rows={Path(x['path']).name:x for x in manifest['sources']};old={}
 for name,row in rows.items():
  if name.endswith('.py'):
   raw=(args.basis/name).read_bytes();need(len(raw)==row['bytes']and sha(raw)==row['sha256'],'frozen r3 '+name);old[name]=raw.decode()
 new={}
 s=one(old['operator_common.py'],'import hashlib,json,os,re,shlex,stat,subprocess,time,types','import hashlib,json,os,re,shlex,stat,subprocess,time,types\nfrom wireless_transport import guarded_shell')
 new['operator_common.py']=one(s,"argv=[self.cfg['adb'],'-s',self.cfg['serial'],'shell','-T',shlex.join(args)]",'argv=guarded_shell(self.cfg,args)')
 s=one(old['install_test_v3.py'],'from accessibility_contract import snapshot,before_required,final_required','from accessibility_contract import snapshot,before_required,final_required\nfrom wireless_transport import guarded_shell,install_command,verified_apk_input')
 for old_text,new_text in [('latest030_release','latest_original030_emergency_release'),('installed030','installed032'),('main030','main032'),('latest_released030_and_exact_signed_test_v3_bound','actual032_and_original030_emergency_exact_test_v3_bound'),('actual030_observers_imported','frozen_readonly_observers_imported')]:s=s.replace(old_text,new_text)
 s=one(s,"argv=[cfg['adb'],'-s',cfg['serial'],'install','-t','-r','--user','0',apk['path']]","command=install_command(apk);phone.lock_check();phone.admit_call('install-test-v3-stream',command)\n  argv=guarded_shell(cfg,command)")
 s=one(s,"with(out/'install.stdout').open('xb')as stdout,(out/'install.stderr').open('xb')as stderr:","with verified_apk_input(apk)as source,(out/'install.stdout').open('xb')as stdout,(out/'install.stderr').open('xb')as stderr:")
 new['install_test_v3.py']=one(s,'child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True)','child=subprocess.Popen(argv,stdin=source,stdout=stdout,stderr=stderr,start_new_session=True)')
 new['run_qualification.py']=old['run_qualification.py'].replace('main030','main032').replace('actual030','actual032')
 s=one(old['recover_owner.py'],"'hepta.same-owner-qualification-operator030.v1'","'hepta.same-owner-qualification-operator032-wireless.v1'")
 new['recover_owner.py']=s.replace('actual030','actual032')
 r4=(args.r4/'qualification_contract.py').read_bytes();need(sha(r4)==R4_SHA,'published r4 admission source');r4=r4.decode()
 tail=r4[r4.index(" need(cfg['native_build']['sha256']==BUILD_SHA"):]
 constants='\n'.join(line for line in r4.splitlines()if line.startswith(('STAGE_MAIN=','BUILD_SHA=','SIGN_SHA=','CERT=','KEYS=')))
 new['qualification_contract.py']='"""Actual032 admission and unchanged r4 native/test/staging contracts."""\nimport shlex\nfrom operator_common import need,checked,PKG,TEST\nfrom recovery_protocol import SELF,TEST_SHA,decode as _decode\nfrom dual_root_contract import host_alias_contract\nfrom admission032 import ROOT,MAIN032 as MAIN,admit\n'+constants+'\ndef decode(raw):return _decode(raw,maximum=2097152)\ndef host_contract(cfg,require_installed=True):\n authority,original_recovery,transition=admit(cfg)\n'+tail
 for name,s in new.items():compile(s,str(here/name),'exec')
 delta=[]
 for name,s in new.items():
  target=here/name
  if target.exists():need(target.read_text()==s,'existing generated source differs: '+name)
  else:target.write_text(s)
  previous=r4 if name=='qualification_contract.py'else old[name]
  delta.append(''.join(difflib.unified_diff(previous.splitlines(True),s.splitlines(True),fromfile='frozen/'+name,tofile='wireless032/'+name)))
 (here/'DELTA.patch').write_text(''.join(delta))
 evidence={'schema':'hepta.numeric032.wireless-source-basis.v1','phone_operations':0,'original_r3_manifest_sha256':BASE_MANIFEST,'original_r4_qualification_sha256':R4_SHA,'base_host':str(BASE_HOST),'original_sources':list(rows.values()),'derived_files':[{'name':n,'bytes':len(s.encode()),'sha256':sha(s.encode())}for n,s in sorted(new.items())],'native_jni_sdk_or_test_apk_rebuilt':False,'original_numeric_tolerance_or_owner_protocol_changed':False}
 (here/'SOURCE-BASIS.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n');print(json.dumps({'passed':True,'phone_operations':0,'derived':evidence['derived_files']}))
if __name__=='__main__':main()
