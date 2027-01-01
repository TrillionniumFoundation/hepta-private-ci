#!/usr/bin/env python3
"""Create reviewable029 binding from actual artifacts; HOST checks only, no phone calls."""
import argparse,hashlib,json,sys,types
from pathlib import Path
TASK=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
SOURCE=TASK/'product029-flight-async-r1/installer-source-r1/install_hcsn_candidate029_functional_r1.py'
SOURCE_SHA='68d9eb4c0b8d088e7b07cc0ca487384ce6b00c33766f799dd0de6e684752b847'
SIGNING={'path':str(TASK/'release568766029-r1/SIGNING-INPUT.json'),'bytes':9880,'sha256':'e72c7d2341dd366b17d9c8ebe5c82ff2eff2bd64d9a7ac56ad73d176c1612d6e'}
SIGN={'path':str(TASK/'release568766029-r1/sign-r1/RESULT.json'),'bytes':4157,'sha256':'9d936c7c117039d8afac5fe1053121e34f0154725de4452aea6b66ad76e0d7f8'}

def construct():
 raw=SOURCE.read_bytes()
 if len(raw)!=39642 or hashlib.sha256(raw).hexdigest()!=SOURCE_SHA:raise RuntimeError('exact029 installer source required')
 i=types.ModuleType('reviewed_functional029_installer');i.__file__=str(SOURCE);exec(compile(raw,str(SOURCE),'exec'),i.__dict__)
 parent=i.decode(i.pinned(i.PARENT_INSTALL_BINDING));signing=i.decode(i.pinned(SIGNING));signed=i.decode(i.pinned(SIGN))
 build=i.decode(i.pinned(signing['evidence']['actual029_build']))
 b={k:parent[k] for k in ('serial','boot_id','certificate_sha256','dependencies','tools')}
 b.update(schema=i.UPGRADE_SCHEMA,parent_install_binding=i.PARENT_INSTALL_BINDING,parent_install_result=i.PARENT_INSTALL_RESULT,
  installer=i.reference(SOURCE),runtime_config=i.RUNTIME_SNAPSHOT,signature_input=SIGNING,signature_result=SIGN,
  signed_apk=signed['actual_signed_apk'],evidence=signing['evidence'],build_result=signing['evidence']['actual029_build'],
  functional_successor_gate=i.FUNCTIONAL_GATE,current_release_result=i.RELEASE_RESULT,
  current_release_state=i.RELEASE_STATE,current_release_quiescence=i.RELEASE_QUIESCENCE)
 i.need(set(b)==i.UPGRADE_KEYS,'exact final029 input contract required')
 return i,b,{'parent':parent,'signing':signing,'signed':signed,'build':build,
  'installed':i.decode(i.pinned(i.PARENT_INSTALL_RESULT)),'released':i.decode(i.pinned(i.RELEASE_RESULT)),
  'state':i.decode(i.pinned(i.RELEASE_STATE)),'quiet':i.decode(i.pinned(i.RELEASE_QUIESCENCE))}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepare',action='store_true',required=True);parser.parse_args()
 if not (sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize):raise RuntimeError('python3 -I -B required')
 i,b,context=construct();qualification=Path(__file__).resolve().parent/'QUALIFICATION.json'
 result=i.decode(i.read(qualification));i.need(result['schema']=='hepta.029.installer-host-negative-qualification.v1'
  and result['passed'] is True and result['phone_operations']==0 and result['source']==i.reference(SOURCE),
  'actual HOST negative checks must complete before preparing final binding')
 host=i.validate(b)
 target=i.RELEASE/'INSTALL-BINDING.json';i.need(not target.exists(),'new immutable029 install binding required')
 pin=i.write_new(target,b)
 report={'schema':'hepta.029.functional-install-binding-preparation.v1','passed':True,'binding':pin,
  'installer':i.reference(SOURCE),'host_validation':host,'qualification':i.reference(qualification),
  'phone_operations':0,'installed':False,'current_phone_idle_verified':False,
  'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation':True,
  'preflight_only_argv':['/usr/bin/python3','-I','-B',str(SOURCE),'--binding',pin['path'],'--binding-sha256',pin['sha256'],
    '--out',str(i.RELEASE/'preflight-functional029-r1'),'--preflight-only'],
  'install_once_argv':['/usr/bin/python3','-I','-B',str(SOURCE),'--binding',pin['path'],'--binding-sha256',pin['sha256'],
    '--out',str(i.RELEASE/'install-functional029-r1'),'--install-once']}
 proof=i.write_new(i.RELEASE/'INSTALL-PREPARATION-RESULT.json',report)
 print(json.dumps({'passed':True,'binding':pin,'preparation_result':proof,'phone_operations':0}))
 return 0
if __name__=='__main__':raise SystemExit(main())
