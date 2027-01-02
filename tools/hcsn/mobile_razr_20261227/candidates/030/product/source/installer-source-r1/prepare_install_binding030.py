#!/usr/bin/env python3
"""Create reviewable030 binding from actual artifacts; HOST checks only, no phone calls."""
import argparse,hashlib,json,sys,types
from pathlib import Path
TASK=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
SOURCE=TASK/'product030-monitor-completion-r1/installer-source-r1/install_hcsn_candidate030_functional_r1.py'
SOURCE_SHA='95e200c7587dcc6512cacfac02e8987c828603b70ce992ea5f3cd72748d27719'
SIGNING={'path':str(TASK/'release568766030-r1/SIGNING-INPUT.json'),'bytes':10045,'sha256':'fc8015741ec9296d040788e3444e77a0361915693db2e8ecd4e1f8a3540a6df2'}
SIGN={'path':str(TASK/'release568766030-r1/sign-r1/RESULT.json'),'bytes':4169,'sha256':'b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487'}

def construct():
 raw=SOURCE.read_bytes()
 if len(raw)!=44105 or hashlib.sha256(raw).hexdigest()!=SOURCE_SHA:raise RuntimeError('exact030 installer source required')
 i=types.ModuleType('reviewed_functional030_installer');i.__file__=str(SOURCE);exec(compile(raw,str(SOURCE),'exec'),i.__dict__)
 parent=i.decode(i.pinned(i.PARENT_INSTALL_BINDING));signing=i.decode(i.pinned(SIGNING));signed=i.decode(i.pinned(SIGN))
 build=i.decode(i.pinned(signing['evidence']['actual030_build']))
 b={k:parent[k] for k in ('serial','boot_id','certificate_sha256','dependencies','tools')}
 b.update(schema=i.UPGRADE_SCHEMA,parent_install_binding=i.PARENT_INSTALL_BINDING,parent_install_result=i.PARENT_INSTALL_RESULT,
  installer=i.reference(SOURCE),runtime_config=i.RUNTIME_SNAPSHOT,signature_input=SIGNING,signature_result=SIGN,
  signed_apk=signed['actual_signed_apk'],evidence=signing['evidence'],build_result=signing['evidence']['actual030_build'],
  functional_successor_gate=i.FUNCTIONAL_GATE,current_release_result=i.RELEASE_RESULT,
  current_release_state=i.RELEASE_STATE,current_release_quiescence=i.RELEASE_QUIESCENCE,
  accessibility_binding_gate=i.ACCESSIBILITY_MODULE,accessibility_restoration=i.ACCESSIBILITY_RESTORATION)
 i.need(set(b)==i.UPGRADE_KEYS,'exact final030 input contract required')
 return i,b,{'parent':parent,'signing':signing,'signed':signed,'build':build,
  'installed':i.decode(i.pinned(i.PARENT_INSTALL_RESULT)),'released':i.decode(i.pinned(i.RELEASE_RESULT)),
  'state':i.decode(i.pinned(i.RELEASE_STATE)),'quiet':i.decode(i.pinned(i.RELEASE_QUIESCENCE)),
  'restore':i.decode(i.pinned(i.ACCESSIBILITY_RESTORATION))}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepare',action='store_true',required=True);parser.parse_args()
 if not (sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize):raise RuntimeError('python3 -I -B required')
 i,b,context=construct();qualification=Path(__file__).resolve().parent/'QUALIFICATION.json'
 result=i.decode(i.read(qualification));i.need(result['schema']=='hepta.030.installer-host-negative-qualification.v1'
  and result['passed'] is True and result['phone_operations']==0 and result['source']==i.reference(SOURCE),
  'actual HOST negative checks must complete before preparing final binding')
 host=i.validate(b)
 target=i.RELEASE/'INSTALL-BINDING.json';i.need(not target.exists(),'new immutable030 install binding required')
 pin=i.write_new(target,b)
 report={'schema':'hepta.030.functional-install-binding-preparation.v1','passed':True,'binding':pin,
  'installer':i.reference(SOURCE),'host_validation':host,'qualification':i.reference(qualification),
  'phone_operations':0,'installed':False,'current_phone_idle_verified':False,
  'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation':True,
  'preflight_only_argv':['/usr/bin/python3','-I','-B',str(SOURCE),'--binding',pin['path'],'--binding-sha256',pin['sha256'],
    '--out',str(i.RELEASE/'preflight-functional030-r1'),'--preflight-only'],
  'install_once_argv':['/usr/bin/python3','-I','-B',str(SOURCE),'--binding',pin['path'],'--binding-sha256',pin['sha256'],
    '--out',str(i.RELEASE/'install-functional030-r1'),'--install-once']}
 proof=i.write_new(i.RELEASE/'INSTALL-PREPARATION-RESULT.json',report)
 print(json.dumps({'passed':True,'binding':pin,'preparation_result':proof,'phone_operations':0}))
 return 0
if __name__=='__main__':raise SystemExit(main())
