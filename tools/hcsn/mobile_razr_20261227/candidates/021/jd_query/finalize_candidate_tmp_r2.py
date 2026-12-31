#!/usr/bin/env python3
"""Freeze the already-qualified JD021 HOST overlay; never build/sign/install."""
from pathlib import Path
import difflib,hashlib,json,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229')
D=R/'jd021-dynamic-home-candidate-r1'
O=Path(__file__).resolve().parent
assert O==Path('/tmp/hepta-jd021-final-e20-20261231')
assert O.is_dir() and not O.is_symlink()
O.chmod(0o700)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):
 p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def require(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def text(p,s):
 with Path(p).open('x',encoding='utf-8') as f:f.write(s)
def main():
 buildp=require(D/'build-r4/RESULT.json','a39f9ab10363d8fc9fae2a9123c47f8ce9330c2300b507abd17f8e03dffa92a3')
 appp=require(D/'qualification-r2/RESULT.json','de245c28dea385e7812a5008c8841c8e0e1185a868265ad3dd92d171b1dbb8fb')
 conp=require(D/'consumer-qualification-r2/RESULT.json','6b1fc57bb0bce09e24653b85ef75604aa47b515358573489fa0152b816eddee9')
 build=json.loads(buildp.read_text());app=json.loads(appp.read_text());con=json.loads(conp.read_text())
 assert build['pass'] is True and app['pass'] is True and con['pass'] is True
 assert build['phone_calls']==app['phone_calls']==con['phone_calls']==0
 assert app['actual_final_jar']==build['jar'] and app['parent']==build['base']
 assert app['full_android_capture_executed'] is False and app['device_success_demonstrated'] is False
 assert con['synthetic_protocol_is_phone_evidence'] is False and con['new_device_success'] is False
 assert con['check_count']==57 and con['rejection_count']==75
 reports={v['label']:v['result'] for v in app['behavior_reports']}
 counts={'prepared-home':68,'legacy-dispatch':34,'legacy-authentication':95,'legacy-new-round':108}
 assert set(reports)==set(counts)
 for k,n in counts.items():assert reports[k]['pass'] is True and reports[k]['check_count']==n
 assert app['boundary']['pass'] is True and app['boundary']['check_count']==50
 assert app['original_accessors']==53
 assert app['related_class_bytes_qualified'] is True and app['legacy_recovery_deadlines_unchanged'] is True
 for v in [build['base'],build['jar'],build['overlay'],app['closure'],app['strict_abi']]:
  require(v['path'],v['sha256'])
 sources=[
 ('source/GeneralAppHcsnJdQuery.java','08e67b1db64ccff6c699e15bd91c7d19611defe058603f1f6cbb8060d6162e90','production-java'),
 ('source/GeneralAppHcsnJdPreparedInput.java','46998092d6aacfde38cf00c419f4a9d679c0258526dbbce46fa98bc2da9064cf','production-java'),
 ('source/ordinary_hcsn_jd_workflow.py','ab86f0283a1094951ca501a253d38d1b55fccb4c100c0a8561628dbbd0917fca','controller-consumer'),
 ('tools/PatchJdPreparedHome.java','a6674544a56172c837fad1b75bc7eabf26232fbbb28e9979025d4bccd631eac1','exact-asm-transform'),
 ('tools/VerifyJdPreparedHomeBoundary.java','ae8426f35f64856d5eca124344870cf57c6a98c67fb6596ad05520ffee1e5a3c','boundary-regression'),
 ('tests/JdPreparedHomeRegression.java','c3075c62586c0afe58a0429afcce895a8fe57e641e0a7de8fe820ece513caba7','actual-jar-regression'),
 ('tests/test_prepared_home_r2.py','648e37aee38b80e47ac45f56ca60ed57d1564e2431a8fd616fd51c109abfb0f4','consumer-regression'),
 ('build_candidate_r4.py','8369306bb831fab3410d17994c4ced7443f073c55fad728173e2a81d16fd41fd','builder'),
 ('qualify_final_jar_r2.py','6cdc319a7daccefde4b67df7ac0dcc3d9cd09e47112a5ed5ebfd95facc04eee0','actual-final-jar-runner')]
 source_rows=[]
 for rel,h,role in sources:
  p=require(D/rel,h);source_rows.append(dict(pin(p),relative_path=rel,role=role))
 # Output-only adapters preserve all original qualification assertions.
 adapters=[]
 for original_name,new_name,old_line,new_line,old_out,new_out in [
  ('qualify_final_jar_r2.py','qualify_final_jar_tmp_r1.py',
   "R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent",
   "R=Path('/home/qq/hepta-razr-final-e20-20261229');D=R/'jd021-dynamic-home-candidate-r1';O=Path(__file__).resolve().parent",
   "out=Path(a.out);assert out.is_relative_to(R) and out.parent.is_dir();out.mkdir()",
   "out=Path(a.out).resolve();assert O==Path('/tmp/hepta-jd021-final-e20-20261231') and out.is_relative_to(O) and out.parent.is_dir();out.mkdir()"),
  ('tests/test_prepared_home_r2.py','test_prepared_home_tmp_r1.py',
   "R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parents[1]",
   "R=Path('/home/qq/hepta-razr-final-e20-20261229');D=R/'jd021-dynamic-home-candidate-r1';O=Path(__file__).resolve().parent",
   "out=Path(a.out);assert out.parent==D;out.mkdir()",
   "out=Path(a.out).resolve();assert O==Path('/tmp/hepta-jd021-final-e20-20261231') and out.parent==O;out.mkdir()")]:
  raw=(D/original_name).read_text()
  assert raw.count(old_line)==raw.count(old_out)==1
  changed=raw.replace(old_line,new_line).replace(old_out,new_out)
  assert changed.replace(new_line,old_line).replace(new_out,old_out)==raw
  text(O/new_name,changed)
  adapters.append({'parent':pin(D/original_name),'derived':pin(O/new_name),
   'permitted_changes':['explicit immutable input directory','canonical private tmpfs output directory'],
   'all_other_text_unchanged':True,'actual_final_combined_run_pending':True})
 save(O/'QUALIFIER-OUTPUT-DERIVATION.json',{'pass':True,'adapters':adapters,
  'production_source_modified':False,'prior_results_modified':False})
 parent_query=require(build['original_query_source']['path'],build['original_query_source']['sha256'])
 parent_consumer=require(con['parent_consumer']['path'],con['parent_consumer']['sha256'])
 for name,old,new in [('QUERY.diff',parent_query,D/'source/GeneralAppHcsnJdQuery.java'),
                       ('CONSUMER.diff',parent_consumer,D/'source/ordinary_hcsn_jd_workflow.py')]:
  text(O/name,''.join(difflib.unified_diff(old.read_text().splitlines(True),new.read_text().splitlines(True),
    fromfile='parent020/'+old.name,tofile='candidate021/'+new.name)))
 overlay_origin=dict(build['overlay'])
 overlay_bytes=Path(overlay_origin['path']).read_bytes()
 with (O/'jd021-qualified-class-overlay.zip').open('xb') as f:f.write(overlay_bytes)
 build['overlay']=pin(O/'jd021-qualified-class-overlay.zip')
 assert build['overlay']['sha256']==overlay_origin['sha256']
 delta=json.loads((D/'build-r4/CLASS-DELTA.json').read_text())
 assert delta['changed']==build['changed'] and delta['added']==build['added']
 assert len(delta['changed'])==5 and len(delta['added'])==2 and delta['retained_count']==2757
 with zipfile.ZipFile(build['jar']['path']) as jar,zipfile.ZipFile(build['overlay']['path']) as overlay:
  names=overlay.namelist();assert len(names)==len(set(names))
  assert set(delta['changed']+delta['added'])<=set(names)
  assert all(overlay.read(n)==jar.read(n) for n in names)
  overlay_members=[dict(name=n,bytes=len(overlay.read(n)),sha256=hashlib.sha256(overlay.read(n)).hexdigest(),
    declared_delta=n in delta['changed']+delta['added']) for n in names]
 save(O/'SOURCE-MANIFEST-JD021.json',{'schema':'hepta.jd021.prepared-home.source-manifest.v1',
  'parent':build['base'],'source_files':source_rows,'asm_parent_class_sha256':'80694925a4aa0fb47d3b03523e524ca7622eeb0ffbfd667cff48fa3b56f259ab',
  'observation_recompiled_from_source':False,'recovered_005_source_used_for_analysis_only':True,
  'actual_class_delta':delta,'overlay_members':overlay_members})
 public_summary={'schema':'hepta.jd021.prepared-home.public-host-summary.v1','pass':True,'scope':'HOST only',
  'actual_jar_sha256':build['jar']['sha256'],'parent020_jar_sha256':build['base']['sha256'],
  'java_behavior_checks':counts,'bytecode_boundary_checks':50,'mutation_counterexamples_in_boundary_count':6,
  'strict_nonprivate_abi_removed':0,'old_accessor_checks':53,
  'consumer_positive_and_preservation_checks':57,'consumer_rejection_cases':75,
  'original_two_width_drift_pairs_still_rejected':True,
  'ordinary_current_target_and_final_input_read_preserved':True,'legacy16s_recovery_preserved':True,
  'original_1_5s_selection_window_clamped_to_existing_proof_scope':True,
  'full_android_capture_executed_on_HOST':False,'synthetic_consumer_protocol_is_phone_evidence':False,
  'device_business_success':False,'external_model_added':False,'new_training_or_checkpoint':False,
  'failure_records_preserved':['build-r2','build-r3','qualification-r1','consumer-qualification-r1']}
 save(O/'PUBLIC-HOST-SUMMARY.json',public_summary)
 readme="""# JD021: prepare before the HOME model proposal

This is an isolated HOST-qualified candidate based on the exact frozen020 application JAR. It has not been installed or accepted on a phone.

## Actual failure and change

The recorded020 search attempt encountered two independent HOME input-target width changes during complete action preparation: 441 to531 and354 to316. Both proposed inputs were rejected before claim. Merely creating another proposal did not close this timing gap.

The candidate performs the original full action preparation before choosing the HOME action. The HCSN model receives that new, live observation. An opaque one-use object retains the actual Request, Run, source graph, original proof objects, gate boundary and deadlines. Original dispatch then obtains a distinct complete AX graph, runs its original target continuity and final input checks, and invokes the original single-use claim.

The effective input ceiling is the minimum of the original16s preparation deadline and both retained proof expiries. The normal1500ms proposal admission window is clamped to that ceiling. No serialized failed graph becomes authority; no input is replayed; no old deadline, recurrent state or budget is reset. Another target change after model selection still rejects.

## Source and bytecode boundary

Two owned Java sources and the controller consumer are supplied. The exact020 Observation class is changed only at the first ordinary capture route and the normal-search deadline route, plus two package bridges. Its Product-only recovery capture remains original. Recovered005 Observation source was inspected but is not recompiled or represented as the full current020 source.

Five existing classes change and two classes are added;2757 parent entries remain byte-identical. Unmodified nested Observation classes, original guards and exception tables are verified. The legacy16s recovery methods remain available and byte-semantically unchanged; the new HOME entry chooses the new preparation-first path.

## Actual HOST qualification

The actual candidate JAR ran68 new production-method checks,34 existing dispatch checks,95 authentication checks and108 previous new-round checks. The bytecode boundary suite passed50 checks including six deliberately damaged boundaries. Strict nonprivate ABI and53 existing-accessor checks passed. Consumer qualification passed57 positive/preservation checks and75 rejection cases. Its new-protocol positive examples are explicitly synthetic protocol fixtures, not new GPU receipts or phone results. Both original020 geometry failures remain rejection controls.

The first Java qualification failed because the HOST fixture tried to instantiate abstract ProfileInstallation. Its replacement uses the real concrete type; production source and JAR did not change. The first consumer fixture supplied a request object where the original parser required the owner string. Both original failures and the two earlier build-tool failures remain preserved.

## Integration and rerun

Use SOURCE-MANIFEST-JD021.json and FREEZE-JD021.json for exact hashes. Merge only the declared JD/Observation class overlay with other independently qualified021 components. Replace the controller consumer with the exact supplied source. Do not recompile the full Observation family from the recovered historical source.

The original R-based actual-final-JAR runner accepts:

    python3 -I -B qualify_final_jar_r2.py --jar FINAL.jar --jar-sha256 ACTUAL_SHA --out NEW_HOST_DIRECTORY

It requires this candidate's related class bytes while allowing unrelated components to be composed. Consumer tests are run with:

    python3 -I -B tests/test_prepared_home_r2.py --out NEW_DIRECTORY_UNDER_THIS_CANDIDATE

The finalizer also creates output-only adapters in the private HOST tmpfs directory. Their input sources and all qualification assertions remain exact; QUALIFIER-OUTPUT-DERIVATION.json records the two permitted path changes. HANDOFF.json gives those actual tmpfs entry points for final composition.\n\nCanonical013 JDK/dependencies and the pinned original020 evidence must be present. No APK/DEX build, phone action, signing or installation is performed by these runners.

## Remaining acceptance

HOST qualification does not establish Android capture latency or phone success. The original proof budget leaves only a few seconds after full preparation in the recorded examples; the new complete AX read and final guard must finish within that unchanged interval. Final combined JAR/DEX qualification and a fresh device attempt remain required. No model weights, language capability or new foundation-model claim are introduced.
"""
 text(O/'README.md',readme)
 failed=[]
 for rel in ['build-r2/RESULT.json','build-r3/RESULT.json','qualification-r1/RESULT.json','consumer-qualification-r1/RESULT.json']:
  p=D/rel;v=json.loads(p.read_text());assert v.get('pass') is False;failed.append(pin(p))
 freeze={'schema':'hepta.jd021.prepared-home.host-freeze.v1','pass':True,'scope':'HOST-qualified candidate; device acceptance pending',
  'phone_calls':0,'signed':False,'installed':False,'device_business_success':False,
  'base':build['base'],'actual_jar':build['jar'],'class_overlay':build['overlay'],'original_class_overlay':overlay_origin,
  'source_manifest':pin(O/'SOURCE-MANIFEST-JD021.json'),'build_result':pin(buildp),
  'actual_jar_qualification':pin(appp),'consumer_qualification':pin(conp),
  'strict_abi':app['strict_abi'],'accessor_closure':app['closure'],'public_summary':pin(O/'PUBLIC-HOST-SUMMARY.json'),
  'readme':pin(O/'README.md'),'query_diff':pin(O/'QUERY.diff'),'consumer_diff':pin(O/'CONSUMER.diff'),
  'preserved_failures':failed,'finalizer':pin(__file__),'qualification_output_adapters':pin(O/'QUALIFIER-OUTPUT-DERIVATION.json'),
  'required_combination':['exact JD class overlay','exact controller consumer','separately owned MainActivity/Ctrip overlays'],
  'forbidden_claims':['all blockers closed','phone success','full current Observation recompiled from source','new model trained']}
 save(O/'FREEZE-JD021.json',freeze)
 argv=['python3','-I','-B',str(O/'qualify_final_jar_tmp_r1.py'),'--jar','<FINAL_COMBINED_JAR>',
   '--jar-sha256','<ACTUAL_FINAL_JAR_SHA256>','--out','<NEW_HOST_QUALIFICATION_DIRECTORY>']
 handoff={'schema':'hepta.jd021.prepared-home.handoff.v1','freeze':pin(O/'FREEZE-JD021.json'),
  'jar':build['jar'],'overlay':build['overlay'],'source_manifest':pin(O/'SOURCE-MANIFEST-JD021.json'),
  'consumer':pin(D/'source/ordinary_hcsn_jd_workflow.py'),'actual_final_jar_argv':argv,
  'consumer_argv':['python3','-I','-B',str(O/'test_prepared_home_tmp_r1.py'),'--out',str(O/'<NEW_CONSUMER_QUALIFICATION_DIRECTORY>')],
  'class_delta':dict(changed=delta['changed'],added=delta['added']),
  'phone_calls':0,'device_acceptance':'pending; preserve original input/proof windows',
  'integration_note':'No MainActivity, Ctrip, NPU, JNI, checkpoint, HIA or other controller source is modified.'}
 save(O/'HANDOFF.json',handoff)
 publication=[dict(v,public_role=v['role']) for v in source_rows]
 for rel in ['README.md','PUBLIC-HOST-SUMMARY.json','QUERY.diff','CONSUMER.diff']:
  publication.append(dict(pin(O/rel),relative_path=rel,public_role='documentation-or-diff'))
 save(O/'PUBLICATION-HANDOFF.json',{'schema':'hepta.jd021.prepared-home.publication-files.v1',
  'files':publication,'file_count':len(publication),'total_bytes':sum(v['bytes'] for v in publication),
  'no_git_operation_performed':True,'exclude':['original phone JSON/UI','raw numeric receipts','SDK/JAR/APK/DEX/SO',
   'signature keys or credentials','.hepta-lock-*','private failure/qualification reports with raw evidence'],
  'status':'HOST candidate only, not device-accepted'})
 print(json.dumps({'pass':True,'freeze':pin(O/'FREEZE-JD021.json'),'handoff':pin(O/'HANDOFF.json'),
  'source_manifest':pin(O/'SOURCE-MANIFEST-JD021.json'),'publication':pin(O/'PUBLICATION-HANDOFF.json')}),
  flush=True)
if __name__=='__main__':main()
