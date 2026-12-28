"""Read fixed completed results and assemble a report; no model execution."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,shutil
ROOT=Path(__file__).resolve().parent
def digest(b):return hashlib.sha256(b).hexdigest()
def fraction(row):return F(int(row[0],16),int(row[1],16))
def write(path,obj):path.write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+'\n')
def main():
    original=ROOT/'actual_originals';r=json.loads((original/'run/RESULT.json').read_bytes());worlds=json.loads((original/'run/WORLD_AGGREGATES.private.json').read_bytes())
    if digest((original/'run/RESULT.json').read_bytes())!='92644320a5613975a897ba6803cab08ca4e64ad954871d6b26b9d7a317c97770':raise ValueError('immutable completed result')
    if not(r['status']=='COMPLETED' and r['new_actor_calls']==281960 and r['complete_states']==56392 and r['new_entropy_calls']==1 and len(worlds)==128):raise ValueError('completed panel identity')
    out=ROOT/'public';out.mkdir(exist_ok=False)
    selected=['mean','minimum','maximum','positive_roots','zero_roots','negative_roots','all_state_negative_count','all_state_positive_count','any_negative_state_worlds']
    groups={}
    for group,x in r['summary'].items():
        groups[group]={'worlds':x['worlds'],'paired_laws_not_independent_samples':True,
          'comparisons':{label:{law:{k:v[k] for k in selected} for law,v in row['laws'].items()} for label,row in x['planned_pairwise'].items()},
          'floor':{arm:{'below_floor_any_law_worlds':row['below_floor_any_law_worlds'],'laws':{law:{k:v[k] for k in selected[:6]} for law,v in row['laws'].items()}} for arm,row in x['fixed_endpoint_root_floors'].items()}}
    changed=[];direct_offroot=[];floor_sets={a:[] for a in ['matched_bp4_f32','new_direct_f32','new_autograd_f32']}
    for w in worlds:
        differences={label:{law:row['root_delta_exact'] for law,row in w['pairwise'][label]['laws'].items()} for label in ['direct_minus_autograd','direct_minus_BP4','autograd_minus_BP4']}
        if any(fraction(v) for x in differences.values() for v in x.values()):
            changed.append({'split':w['split'],'index':w['index'],'signature_sha256':w['signature_sha256'],'exact_differences':differences,'per_arm_root_values':{a:{law:v['root_value_exact'] for law,v in row['laws'].items()} for a,row in w['arms'].items()}})
        if any(x['negative_states'] for x in w['pairwise']['direct_minus_BP4']['laws'].values()):direct_offroot.append({'split':w['split'],'index':w['index'],'laws':w['pairwise']['direct_minus_BP4']['laws']})
        for arm in floor_sets:
            if any(row['below_floor'] for row in w['fixed_endpoint_root_floors'][arm].values()):floor_sets[arm].append([w['split'],w['index']])
    calibration_equal=all(w['arms'][a]['laws'][law][metric]==w['arms']['matched_bp4_f32']['laws'][law][metric] for w in worlds for a in ['new_direct_f32','new_autograd_f32'] for law in ['independent','learned'] for metric in ['expected_brier_uniform_states','expected_logloss_uniform_states','logloss_infinite'])
    summary={'schema':'BP4-five-fixed-endpoints-new128-readonly-summary-v1','original_result_sha256':digest((original/'run/RESULT.json').read_bytes()),'protocol_sha256':r['protocol_sha256'],'frozen_commit':'1971bd373d6ff8a4bcf185910d0e71f7c5d9b4d6','groups':groups,'root_changed_worlds':changed,'direct_nonroot_regression_worlds':direct_offroot,'floor_world_sets':floor_sets,'same17_inherited_floor_worlds':floor_sets['matched_bp4_f32']==floor_sets['new_direct_f32']==floor_sets['new_autograd_f32'],'unchanged_Brier_and_logloss_for_BP4_D_T':calibration_equal,'new_Actor':r['new_actor_calls'],'states':r['complete_states'],'value_cost':r['value_cost'],'entropy_calls':r['new_entropy_calls'],'original_proposal_calls':r['original_proposal_calls'],'unique_physical_signatures':r['unique_new_physical_signatures'],'alpha':'0','original_direct_planning_gate':False,'original_gate_rewritten':False,'new_optimization':0,'new_training':0,'claim':'Descriptive fixed-endpoint evaluation. Direct preserves all128 roots relative to BP4 on this panel but has off-root harm; training improves one IID root and harms one OOD root. Neither closes inherited max(P,R) floor failures.'}
    write(out/'SUMMARY.json',summary)
    copies={'run/RESULT.json':'RESULT.json','run/WORLD_AGGREGATES.private.json':'WORLD_AGGREGATES.private.json','EXECUTION_RECEIPT.json':'EXECUTION_RECEIPT.json','run/SAMPLING_RECEIPT.json':'SAMPLING_RECEIPT.json','run/ENTROPY_INTENT.json':'ENTROPY_INTENT.json','run/ENTROPY_COMPLETE.json':'ENTROPY_COMPLETE.json','run/ALL_WORLDS_SAVED_RECEIPT.json':'ALL_WORLDS_SAVED_RECEIPT.json','run/RUN_IDENTITY_BEFORE_ENTROPY.json':'RUN_IDENTITY_BEFORE_ENTROPY.json','ALL_EVIDENCE_MANIFEST.json':'ALL_EVIDENCE_MANIFEST.json','science.stdout.private.log':'science.stdout.private.log','science.stderr.private.log':'science.stderr.private.log'}
    for src,dst in copies.items():shutil.copyfile(original/src,out/dst)
    (out/'management').mkdir()
    for src in sorted((ROOT/'management').glob('*.json')):shutil.copyfile(src,out/'management'/src.name)
    for src in sorted((ROOT/'transfer_critical').glob('error*.json')):shutil.copyfile(src,out/'management'/src.name)
    for name in ['ARCHIVE_ONCE.py','PREPARE_ONCE.py','FREEZE_GITHUB_RECEIPT.json']:shutil.copyfile(ROOT/name,out/'management'/name)
    shutil.copyfile(__file__,out/'management/BUILD_PUBLIC_REPORT.py')
    write(out/'SOURCE_REFERENCE.json',{'frozen_commit':'1971bd373d6ff8a4bcf185910d0e71f7c5d9b4d6','frozen_prefix':'qualification/wsp_bp4_five_endpoint_fresh128_20261218_6016/frozen','protocol_sha256':r['protocol_sha256'],'frozen_review_library_id':'libfile_fde3_f-8a3cccb5603881919dfa2451022992de_8da960a3c0b48191a74898256d846263','critical_library_id':'libfile_fde3_f-d8c0b4907cd88191a42f50aca7a8ce9f_8da960a3c0b48191a74898256d846263','complete_remote_archive':'/tmp/wsp601614-bp4-pair-fresh128-20261218-v1.complete.private.zip','complete_remote_archive_bytes':18125986,'complete_remote_archive_sha256':'1c8a0394d047e56c602a5e319ecb9f1b8af12ca399821c39ea4bffc26a9511ee','complete_library_transfer_owner':'wsp_literature; separate final receipt required','scientific_reruns':0,'transport_failed_chunks_retained':6})
    print(json.dumps({'report_dir':str(out),'root_changed_worlds':len(changed),'floor_equal':summary['same17_inherited_floor_worlds'],'calibration_equal':calibration_equal,'report_read_Actor':0,'report_read_DP':0,'optimizer':0}))
if __name__=='__main__':main()
