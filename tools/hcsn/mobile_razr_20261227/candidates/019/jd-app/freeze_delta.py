#!/usr/bin/env python3
"""Freeze only the reviewed, qualified JD019 class delta; no phone or APK work."""
from pathlib import Path
import hashlib,json,zipfile
D=Path(__file__).resolve().parent
R=Path('/home/qq/hepta-razr-final-e20-20261229')
PREFIX='org/trillionnium/hepta/local/GeneralAppHcsnJdQuery'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):
 p=Path(p);assert p.is_file() and not p.is_symlink(),str(p)
 return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def exact(rel,digest):
 p=D/rel;v=pin(p);assert v['sha256']==digest,(str(p),v);return p
def save(rel,obj):
 with (D/rel).open('x',encoding='utf-8') as f:json.dump(obj,f,ensure_ascii=False,indent=2);f.write('\n')
def family(n):return n==PREFIX+'.class' or n.startswith(PREFIX+'$') and n.endswith('.class')
def main():
 assert D==R/'jd019-new-round-app-recovered-r1'
 source=exact('source/src/org/trillionnium/hepta/local/GeneralAppHcsnJdQuery.java','30980a465fdd60184f7850c2b21fe0be7f32fe1e08c4ae4d52c0c2c72d74dcdf')
 diff=exact('candidate.diff','424c0fb1ab319cb1ad22669dc435954b018d4bce33073055450289e772816a04')
 build_path=exact('build-r1/RESULT.json','c598a03515cf8933c23fc1c239bd25156a63fdb8722a0205353803ab897aab6d')
 qual_path=exact('qualification-r2/RESULT.json','7d3f4c150fda0c63497aed61e0d80100ab4832a6dfaccdbe5cc77cb24f1342e1')
 build=json.loads(build_path.read_text());qual=json.loads(qual_path.read_text())
 assert build['pass'] and qual['pass'] and build['phone_calls']==qual['phone_calls']==0
 assert qual['source']==pin(source)
 assert qual['original_java_checks']==129 and qual['new_java_checks']==108 and qual['frozen_counterexample_checks']==14
 assert qual['static_boundary_checks']==519 and len(qual['unchanged_guard_classes'])==106
 new_boundary=qual['boundaries'][1]['result']
 for k,v in {'unchanged_original_methods':61,'retained_nonprivate_methods':25,'retained_nonprivate_fields':37,'unchanged_synthetic_methods':9,'cleanup_mutation_controls':6}.items():assert new_boundary[k]==v,(k,new_boundary[k])
 J=exact('build-r1/compiled-app.jar','fbaf0ba6cb91d83442d0c2d486632e14620b4bbac4cd1a326b4eedb01be1ac3a')
 overlay=exact('build-r1/class-overlay.zip','d3bb9f160cad23191dc774b0d8d4a5c5e8f1f95d8f356ea4c20f4a6bd491374e')
 assert build['jar']==qual['jar']==pin(J)
 assert build['overlay']==pin(overlay)
 with zipfile.ZipFile(J) as z,zipfile.ZipFile(overlay) as o:
  assert set(o.namelist())==set(qual['qualified_class_family']) and len(o.namelist())==8
  for name,digest in qual['qualified_class_family'].items():
   assert family(name) and z.read(name)==o.read(name)
   assert hashlib.sha256(z.read(name)).hexdigest()==digest
   assert sha(D/'build-r1/classes'/name)==digest
 runner=exact('qualify_final_jar_r2.py','1e5ff2c1f345ad482f83a3aa96e2733393168b381d15bf9efc841705dbfb54cc')
 inputs=exact('QUALIFICATION-INPUTS-r2.json','aa34e1c05d634408446d81ee141c0c08dd8a956e1add98417ef4a6e56d5c20a4')
 for name,digest in json.loads(inputs.read_text())['owned_files'].items():exact(name,digest)
 review=exact('INDEPENDENT-SOURCE-REVIEW.json','d20d225503a3c80640dc3bc19eb73a70af1c0b7432aad32e13d2684eb1b74dc0')
 assert not json.loads(review.read_text())['remaining_concrete_source_mismatch_found']
 failure=exact('qualification-r1/RESULT.json','c2b062bc68db16a391cf54f9606b8717bc3ebf94efa174197a3224c1712c2478')
 assert not json.loads(failure.read_text())['pass']
 method=exact('bytecode-audit-r1/retireHomeProposalForNewRound.javap','d54b14e6b9162df30a38fb71f5b05dd835e25b206fdcc8dc084c0435f325209a')
 old=R/'app-candidate018/build-r3/compiled-app.jar';assert sha(old)=='3ecdd3bcb73614e482ab0879d7ccc2556cc3ba56a0c7f544563b74480f18bcdf'
 names=['source/src/org/trillionnium/hepta/local/GeneralAppHcsnJdQuery.java','candidate.diff','build_candidate.py','qualify_final_jar.py','QUALIFICATION-INPUTS.json','qualify_final_jar_r2.py','QUALIFICATION-INPUTS-r2.json','tests/JdNewRoundRetirementRegression.java','tools/VerifyJdAuthenticationBoundary019.java','tools/VerifyJdNewRoundBoundary.java','tools-r2/VerifyJdNewRoundBoundary.java','INDEPENDENT-SOURCE-REVIEW.json','README.md','freeze_delta.py']
 summary={'schema':'hepta.jd019.qualified-isolated-app-delta.v1','pass':True,'scope':'HOST actual-class qualification; not a complete workflow or a phone outcome',
  'parent_jar':pin(old),'parent_source_sha256':'aa982ed541f04dbcc087552aadb125cc1b01456c5af371de129a9401f68fcdd6',
  'source':pin(source),'source_diff':pin(diff),'qualified_jar':pin(J),'class_overlay':pin(overlay),
  'class_family':qual['qualified_class_family'],'new_class_names':build['new_class_names'],'unchanged_parent_entries':build['preserved_parent_entry_count'],
  'changed_old_methods':['GeneralAppHcsnJdQuery$Request.dispatchHome','GeneralAppHcsnJdQuery$Request.commit','GeneralAppHcsnJdQuery$Request.dispatch'],
  'guard_classes_preserved':qual['unchanged_guard_classes'],
  'checks':{'inherited_java':129,'new_java':108,'frozen018_counterexample':14,'bytecode_boundary':519,'cleanup_mutation_controls_in_boundary_total':6},
  'preservation':{k:new_boundary[k] for k in ['unchanged_original_methods','retained_nonprivate_methods','retained_nonprivate_fields','unchanged_synthetic_methods']},
  'build_receipt':pin(build_path),'qualification_receipt':pin(qual_path),'independent_source_review':pin(review),
  'failed_r1_checker_receipt_preserved':pin(failure),'actual_finally_bytecode_evidence':pin(method),
  'r1_to_r2_production_changes':False,'r1_to_r2_checker_reason':'Java finally is duplicated for normal and exceptional exits; revised static check verifies both exact custody branches and rejects six corrupt in-memory variants',
  'matching_consumer':{'sha256':'265cddcf5998a7e046226e6f613476081a859a164058deced2aa9593467a17a4','freeze_sha256':'09ab91f2c695582941415212411a4f8294852005174b3d3b2db718e6ba4a9266','must_merge':True,'frozen_C18_unchanged':True},
  'new_events':['unclaimed_home_proposal_retired_for_new_round','fresh_home_new_round_read','new_home_round_proposal_selected','new_home_round_dispatch_admitted'],
  'unchanged_budgets':{'old_proposal_deadline_retained':True,'new_selection_ms':1500,'new_preparation_cap_ms':16000,'original_task_and_lease_caps_retained':True,'original_round_budget_retained_without_refund':True,'max_retirements':1},
  'final_jar_qualification':{'runner':pin(runner),'inputs':pin(inputs),'argv':['/usr/bin/python3','-B',str(runner),'--jar','FINAL_COMBINED_JAR','--jar-sha256','ACTUAL_SHA256','--out',str(D/'qualification-final-019-r1')]},
  'phone_calls':0,'signed':False,'deployed':False,'model_weights_changed':False,'full_run_capture_or_model_executed':False,'phone_success_demonstrated':False,
  'known_limitations':['No new complete phone query has been run for this delta.','This overlay does not add a text/image encoder, train a foundation checkpoint, or change model weights.','The new consumer must be bound to the eventual actual signed APK by ROOT.','The missing-source observation implementation remains untouched and retains its frozen baseline dependency.'],
  'owned_files':[pin(D/n) for n in names]}
 save('FREEZE-JD019-APP.json',summary)
 handoff={'schema':'hepta.jd019.app-handoff.v1','pass':True,'freeze':pin(D/'FREEZE-JD019-APP.json'),'source':pin(source),'class_overlay':pin(overlay),'qualified_jar':pin(J),'qualification':pin(qual_path),'matching_consumer':summary['matching_consumer'],'final_jar_qualification':summary['final_jar_qualification'],'phone_calls':0,'phone_success_demonstrated':False,'complete_phone_goal_claimed':False}
 save('HANDOFF.json',handoff)
 print(json.dumps({'pass':True,'freeze':pin(D/'FREEZE-JD019-APP.json'),'handoff':pin(D/'HANDOFF.json'),'overlay':pin(overlay),'phone_calls':0},ensure_ascii=False))
if __name__=='__main__':main()
