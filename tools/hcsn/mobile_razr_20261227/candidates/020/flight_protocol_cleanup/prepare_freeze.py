#!/usr/bin/env python3
"""Pin the already built exact joint overlay and prepare a final-JAR qualification input set."""
from pathlib import Path
import hashlib,json,zipfile
D=Path(__file__).resolve().parent;R=D.parent
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,v):
 with p.open('x') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 b=json.loads((D/'budget-build-r1/RESULT.json').read_text());n=json.loads((D/'normal-build-r2/RESULT.json').read_text());assert b['pass'] and n['pass']
 parent=Path(b['parent']['path']);jar=Path(n['jar']['path']);assert ref(parent)==b['parent'] and ref(jar)==n['jar']
 changes=b['changed_classes']+n['changed_classes'];adds=b['added_classes']+n['added_classes'];expected=set(changes+adds)
 with zipfile.ZipFile(parent) as p,zipfile.ZipFile(jar) as z:
  assert len(z.namelist())==len(set(z.namelist()));assert set(z.namelist())==set(p.namelist())|set(adds)
  assert {x for x in p.namelist() if p.read(x)!=z.read(x)}==set(changes)
  rows=[{'entry':x,'kind':'changed' if x in changes else 'added','before_sha256':hashlib.sha256(p.read(x)).hexdigest() if x in changes else None,'after_sha256':hashlib.sha256(z.read(x)).hexdigest(),'bytes':len(z.read(x))} for x in sorted(expected)]
  overlay=D/'qualified-class-overlay.zip'
  with zipfile.ZipFile(overlay,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as out:
   for row in rows:i=zipfile.ZipInfo(row['entry'],(2026,12,30,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;out.writestr(i,z.read(row['entry']))
 put(D/'CLASS-DELTA.json',{'schema':'hepta.flight020-qualified-class-delta.v1','parent':ref(parent),'jar':ref(jar),'overlay':ref(overlay),'classes':rows,'all_other_parent_entries_byte_identical':True,'changed_original_methods':3,'added_original_class_methods':3,'original_fields_and_nonprivate_members_preserved':True,'no_phone_operations':True})
 pins=json.loads((R/'app-candidate016/inputs-r2.json').read_text())['pins']
 files={x:ref(pins[x]['path']) for x in ('java','javac','android_jar')}
 for x in files:assert files[x]['sha256']==pins[x]['sha256']
 files.update({k:ref(v) for k,v in {
  'original019':parent,'original018':R/'app-candidate018/build-r3/compiled-app.jar',
  'aosp_json':R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar',
  'budget_patcher':D/'tools/PatchPrepareBrokerBudget.java','budget_verifier':D/'tools/VerifyPrepareBrokerBudget.java',
  'normal_patcher':D/'tools-r2/PatchNormalEmptyClose.java','normal_verifier':D/'tools-r2/VerifyNormalEmptyClose.java',
  'budget_test':D/'tests/PrepareBrokerBudgetRegression.java','normal_test':D/'tests/NormalEmptyCloseRegression.java',
  'clock_port':R/'flight019-prepare-budget-candidate-r1/tests/android/os/SystemClock.java',
  'journal':R/'controller568766019-r1/controller/source/sessions/flight019-a1/entry-1798683035846741423-capture/after-capture-general-01.json',
  'permission_start':R/'flight019-a1-readonly-diagnostics-r2/owned-GENERAL-PERMISSION-START-json.stdout',
 }.items()})
 tests=R/'flight019-prepare-budget-candidate-r1/build-r1/test-classes';tools=R/'flight019-prepare-budget-candidate-r1/build-r1/tool-classes'
 tree=[ref(p) for d in (tests,tools) for p in sorted(d.rglob('*')) if p.is_file()]
 put(D/'QUALIFIER-INPUTS.json',{'schema':'hepta.flight020-final-jar-inputs.v1','files':files,'tree_files':tree,'qualified_class_sha256':{x['entry']:x['after_sha256'] for x in rows},'original_client_test_dir':str(tests),'original_client_tool_dir':str(tools),'phone_operations':0})
 source_files=[ref(p) for p in sorted((D/'source').rglob('*.java'))]+[ref(D/x) for x in ['tools/PatchPrepareBrokerBudget.java','tools/VerifyPrepareBrokerBudget.java','tools-r2/PatchNormalEmptyClose.java','tools-r2/VerifyNormalEmptyClose.java','tests/PrepareBrokerBudgetRegression.java','tests/NormalEmptyCloseRegression.java','build_budget.py','build_normal_r2.py','qualify_final_jar.py','prepare_freeze.py']]
 put(D/'SOURCE-MANIFEST.json',{'schema':'hepta.flight020-source-manifest.v1','parent_jar':ref(parent),'jar':ref(jar),'owned_sources_and_tools':source_files,'class_delta':ref(D/'CLASS-DELTA.json'),'qualifier_inputs':ref(D/'QUALIFIER-INPUTS.json'),'build_results':[ref(D/'budget-build-r1/RESULT.json'),ref(D/'normal-build-r2/RESULT.json')],'original_failed_build_preserved':ref(D/'normal-build-r1/RESULT.json'),'method_sources':'Original class bytecode retained; exact ASM clones and route hooks only. No reconstructed missing Java sources.','raw_phone_fixture_publishable':False})
 print(json.dumps({'class_delta':ref(D/'CLASS-DELTA.json'),'sources':ref(D/'SOURCE-MANIFEST.json'),'inputs':ref(D/'QUALIFIER-INPUTS.json'),'overlay':ref(overlay),'qualifier':ref(D/'qualify_final_jar.py'),'jar':ref(jar)}),flush=True)
if __name__=='__main__':main()
