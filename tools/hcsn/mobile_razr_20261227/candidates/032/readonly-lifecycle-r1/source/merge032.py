#!/usr/bin/env python3
"""Join two disjoint, qualified032 donors onto the exact actual031 JAR."""
from pathlib import Path
import copy,hashlib,json,zipfile
ROOT=Path('/home/qq/hepta-razr-d1b5e200-readonly032-combined-r1')
CUSTODY=Path('/home/qq/hepta-razr-d1b5e200-readonly032-custody-r1')
ERRORS=Path('/home/qq/hepta-razr-d1b5e200-readonly032-errors-r1/delivery-r1')
PARENT=Path('/home/qq/hepta-razr-daf91a-20261231/release022/product031-current-history-r1/build-r2/hepta-031-classes.jar')
P='org/trillionnium/hepta/background/';L='org/trillionnium/hepta/local/'
TARGETS={P+'BackgroundDisplayBroker.class',P+'RetainedProfileCleanupAttempt.class',P+'ProfileDisplayCustody.class',
 L+'ExplicitReadOnlyRecoveryClient.class',L+'ExplicitReadOnlySession.class',L+'ExplicitReadOnlySession$Run.class'}
ADDED={P+'BackgroundDisplayBroker$ExplicitUnlaunchedProbe032.class',P+'RetainedProfileCleanupAttempt$ExplicitUnlaunchedWork032.class',
 *{P+'ExplicitReadOnlyUnlaunchedDisplayCleanup'+x+'.class' for x in ('','$1','$ApiEntry','$Probe','$Proof','$State')},
 L+'ExplicitReadOnlyErrorEvidence.class'}
observed=[]
def need(v,s):
 if not v:raise RuntimeError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def checked(p,n,h):
 need(p.resolve(strict=True)==p and not p.is_symlink(),'canonical input required')
 ref=pin(p);need(ref['bytes']==n and ref['sha256']==h,'input pin '+str(p));observed.append(ref);return p.read_bytes()
def readref(r):return checked(Path(r['path']),r['bytes'],r['sha256'])
def readj(r):return json.loads(readref(r))
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if isinstance(b,str):b=b.encode()
 need(not p.exists(),'fresh output '+str(p));p.write_bytes(b);return pin(p)
def objectfile(p,j):return write(p,json.dumps(j,ensure_ascii=False,indent=2)+'\n')
def entries(raw):
 import io
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  names=z.namelist();need(len(names)==len(set(names)),'duplicate class entry')
  return {n:z.read(n) for n in names}
parent=checked(PARENT,8345783,'0adea4181c11ad099144d8d89c34f19576ffd38dccacfb2d7f1b690067cf4ab7')
old=entries(parent);need(len(old)==2830,'actual031 class count')
cp_path=CUSTODY/'overlay-r3/OVERLAY-PROOF.json';cp=json.loads(cp_path.read_bytes());observed.append(pin(cp_path))
need(cp['schema']=='hepta.032.explicit-unlaunched-overlay.v1' and cp['passed'] is True and cp['actual031']=={'bytes':len(parent),'sha256':sha(parent)},'custody proof')
need(cp['old_methods_modified']==8 and cp['unchanged_old_methods']==326 and cp['old_class_methods_added']==24 and cp['unchanged_original_entries']==2826,'custody minimal delta')
for k in ('original_broker_method_bodies_preserved_after_hook_removal','general_policy_classes_unchanged','previous_product_overlays_unchanged'):need(cp[k] is True,k)
need(cp['old_phone_owner_resolved'] is False and cp['phone_operations']==0,'HOST scope')
cd_path=CUSTODY/'overlay-r3/hepta032-explicit-unlaunched-donor.jar'
cd=entries(checked(cd_path,139525,'42b910673b15f3dad2b10b1dd43743bd5606f6d689e2ed33cf3af6dd93eb49a0'))
need(cp['donor']=={k:pin(cd_path)[k] for k in ('bytes','sha256')},'custody donor proof')
need(set(cd)=={r['entry'] for r in cp['entries']},'custody entry proof set')
for row in cp['entries']:need({'bytes':len(cd[row['entry']]),'sha256':sha(cd[row['entry']])}=={k:row[k] for k in ('bytes','sha256')},'custody entry pin')
core_ref={'path':str(CUSTODY/'test-r4/RESULT.json'),'bytes':14335,'sha256':'fb9034abf9aded9c035b2dd02d19480020230c68ab2c968eb8831822acf9c718'}
flow_ref={'path':str(CUSTODY/'flow-r1/RESULT.json'),'bytes':6828,'sha256':'aaffdfef2054bb37daaf2e5eab0630fcf05f300832dddb4ac3a977c0390ac2c6'}
core=readj(core_ref);flow=readj(flow_ref)
need(core['passed'] is True and flow['passed'] is True and core['phone_operations']==flow['phone_operations']==0,'actual HOST regressions')
need(all(r['exit_code']==0 for r in core['commands']+flow['commands']),'HOST subprocess gate')
outcomes={r['name']:json.loads(r['stdout']) for r in core['commands'] if r['name'] in ('baseline','fixed')}
need(outcomes['baseline']['checks']==2 and outcomes['fixed']['checks']==141 and outcomes['fixed']['expected_refusals']==74,'actual custody regression counts')
flow_out=json.loads(flow['commands'][-1]['stdout']);need(flow_out['passed'] is True and flow_out['checks']==24,'actual retained finally paths')
ed_ref={'path':str(ERRORS/'DELIVERY.json'),'bytes':4693,'sha256':'7886508331f452a10f202dc06e9e1bc1fc0a8a6fc4eaadac3422e346a65fe5e9'}
ed=readj(ed_ref);need(ed['passed'] is True and ed['input_actual031']==pin(PARENT),'error donor actual031')
for k in ('phone_qualified','business_qualified','device_cleanup_proven','old_failure_evidence_rewritten','action_authority_added'):need(ed[k] is False,'error scope '+k)
need(ed['checks']=={'original_failure_reproduced':7,'fixed_actual_methods':79,'tested_method_identity':7},'error regression')
need(ed['optional_aosp_r3']['qualification']=='UNKNOWN_NOT_PASSED','do not relabel unknown AOSP job')
ep=readj(ed['overlay_proof']);reg=readj(ed['host_regression']);identity=readj(ed['tested_method_identity'])
need(identity.get('passed') is True,'tested production method identity')
need(ep['passed'] is True and reg['passed'] is True and ep['modified_methods']==3 and ep['preserved_methods']==41,'error actual method proof')
er=entries(readref(ed['donor']));need(set(er)=={r['name'] for r in ed['donor_entries']},'exact three error entries')
for row in ed['donor_entries']:need({'bytes':len(er[row['name']]),'sha256':sha(er[row['name']])}=={k:row[k] for k in ('bytes','sha256')},'error class pin')
need(not(set(er)&set(cd)),'donors overlap')
union={**cd,**er};need(set(union)==TARGETS|ADDED and len(TARGETS)==6 and len(ADDED)==9,'exact final production class set')
need(TARGETS<=set(old) and not(ADDED&set(old)),'parent class set differs')
for row in cp['classes']:
 need({'bytes':len(old[row['entry']]),'sha256':sha(old[row['entry']])}==row['before'],'custody original class bytes')
need(sha(old[L+'MainActivity.class'])=='685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16','Main028 identity')
out=ROOT/'merge-r1';out.mkdir(parents=True,exist_ok=True)
candidate=out/'hepta-actual031-combined032-candidate.jar'
need(not candidate.exists(),'fresh candidate')
with zipfile.ZipFile(PARENT) as original,zipfile.ZipFile(candidate,'x') as dest:
 for item in original.infolist():dest.writestr(copy.copy(item),union.get(item.filename,old[item.filename]))
 for name in sorted(ADDED):
  item=zipfile.ZipInfo(name,(1980,1,1,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED;item.external_attr=0o644<<16;dest.writestr(item,union[name])
merged=entries(candidate.read_bytes());need(set(merged)==set(old)|ADDED and {n for n in old if old[n]!=merged[n]}==TARGETS,'merged delta')
need(all(merged[n]==union[n] for n in union),'merged donor equality')
donor=out/'hepta032-combined-production-donor.jar'
with zipfile.ZipFile(donor,'x') as dest:
 for name in sorted(union):
  item=zipfile.ZipInfo(name,(1980,1,1,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED;item.external_attr=0o644<<16;dest.writestr(item,union[name])
sources=[];fixtures=[]
def mirror(src,rel,fixture=False):
 b=src.read_bytes();observed.append(pin(src));dst=ROOT/'sources'/rel;write(dst,b)
 (fixtures if fixture else sources).append(pin(dst))
for group in ('baseline','candidate-r2'):
 for src in sorted((CUSTODY/group).rglob('*.java')):mirror(src,Path('custody')/group/src.relative_to(CUSTODY/group))
for rel in ('tools/prepare_compile032.py','source-r3/prepare_compile032.py','source-r3/build_overlay032.py','source-r2/ApplyExplicitUnlaunched032.java'):
 mirror(CUSTODY/rel,Path('custody')/rel)
for group in ('tests-r4','flow-source-r1'):
 for src in sorted((CUSTODY/group).rglob('*.java')):mirror(src,Path('custody')/group/src.relative_to(CUSTODY/group),True)
for rel in ('source-r3/test032_r4.py','source-r3/test_finally032.py'):mirror(CUSTODY/rel,Path('custody')/rel,True)
source_index=readj(ed['source_index'])
for row in source_index['files']:
 rel=Path(row['relative'])
 if (str(rel).startswith('production/') and rel.suffix=='.java') or (str(rel).startswith('reproduce/') and rel.suffix=='.py'):
  readref(row);mirror(Path(row['path']),Path('errors')/rel)
 elif str(rel).startswith(('test-r1/source/','test-src/')) and rel.suffix=='.java':
  readref(row);mirror(Path(row['path']),Path('errors')/rel,True)
source_manifest=objectfile(out/'SOURCE-PINS.json',{'schema':'hepta.032.combined-source-pins.v1','sources':sources,'fixtures':fixtures,'fixtures_are_production_payload':False,'phone_operations':0})
changes=[{'entry':n,'before':{'bytes':len(old[n]),'sha256':sha(old[n])},'after':{'bytes':len(union[n]),'sha256':sha(union[n])}} for n in sorted(TARGETS)]
entrypins=[{'name':n,'bytes':len(union[n]),'sha256':sha(union[n])} for n in sorted(union)]
for ref in observed:need(pin(Path(ref['path']))==ref,'input changed during merge')
result={'schema':'hepta.032.combined-runtime-donor.v1','passed':True,'scope':'FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE','actual031':pin(PARENT),
 'donor':pin(donor),'candidate':pin(candidate),'entries':entrypins,'changed_classes':changes,'added_classes':sorted(ADDED),
 'unchanged_original_entries':2824,'modified_old_methods':11,'unchanged_old_methods_in_changed_classes':367,'added_methods_in_old_classes':28,
 'custody_overlay_proof':pin(cp_path),'custody_regression':core_ref,'retained_finally_regression':flow_ref,'error_delivery':ed_ref,
 'error_overlay_proof':ed['overlay_proof'],'error_regression':ed['host_regression'],'error_tested_method_identity':ed['tested_method_identity'],
 'source_manifest':source_manifest,'sources':sources,'fixtures':fixtures,'parent_and_other_entries_preserved':True,'main028_preserved':True,
 'previous_async029_monitor030_history031_and_8_prepared_overlays_preserved':True,'general_old_policy_classes_unchanged':True,
 'original_lease_rpc_and_freshness_deadlines_preserved':True,'old_phone_owner_resolved':False,'phone_qualified':False,'phone_operations':0,'git_operations':0,
 'optional_error_aosp_r3':'UNKNOWN_NOT_PASSED','fixture_jar_packaging_allowed':False}
receipt=objectfile(out/'DELIVERY.json',result)
print(json.dumps({'passed':True,'delivery':receipt,'candidate':pin(candidate),'donor':pin(donor),'source_manifest':source_manifest,'targets':len(TARGETS),'added':len(ADDED),'sources':len(sources),'fixtures':len(fixtures),'phone_operations':0}))
