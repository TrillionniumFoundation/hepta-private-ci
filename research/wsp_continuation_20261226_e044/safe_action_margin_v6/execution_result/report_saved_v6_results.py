"""Read-only summary of already completed v6 artifacts; no Actor or optimizer."""
from pathlib import Path
from fractions import Fraction as F
import csv
import hashlib
import json
import math

HERE=Path(__file__).resolve().parent
RESULT=HERE/'result'
def read(name):return json.loads((RESULT/name).read_bytes())
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def number(x):return float(F(x))

def main():
    index=json.loads((HERE/'ARTIFACT_INDEX.raw.json').read_bytes())
    compiled=read('COMPILED.json');train=read('TRAIN_VALIDATION.json');seal=read('CANDIDATES_SEALED.json')
    rows=[]
    for name in sorted(index):
        if not name.startswith('FIT_'):continue
        raw=(RESULT/name).read_bytes();assert pin(raw)==index[name]['identity']
        fit=json.loads(raw);label=fit['label'];anchor=compiled['anchors'][fit['anchor']]
        # Every safety RHS is nonpositive at zero. Only anchor rows contribute.
        assert compiled['all_zero_safety_feasible']
        rhs=[F(float(F(x))) for x in anchor.get('compiled_anchor_rhs_exact_before_F64',[])]
        base_objective=sum((max(x,F(0))**2/F(2) for x in rhs),F(0))
        candidate=fit['candidate'];cert=fit['realized_certificate'];requested=fit['requested_certificate']
        edit=candidate['edit'] if candidate is not None else None
        t=train['summaries'].get(label);s=seal['summaries'].get(label)
        row={'label':label,'family':fit['family'],'anchor':fit['anchor'],'fit_status':fit['status'],
             'optimizer_termination':fit['optimizer'].get('termination','fixed_iteration_cap'),
             'fit_error':fit['error'],'anchor_available':anchor['available'],
             'solver_CPU_seconds':fit['optimizer']['CPU_seconds'],'fit_stage_CPU_seconds':fit['CPU_seconds'],
             'base_objective_exact':str(base_objective),'base_objective':float(base_objective),
             'realized_objective':number(cert['objective']) if cert else None,
             'realized_lower_bound':number(cert['lower_bound']) if cert else None,
             'realized_gap_upper':number(cert['gap_upper_bound']) if cert else None,
             'requested_objective':number(requested['objective']) if requested else None,
             'saved_norm_squared_exact':edit['actual_norm_squared'] if edit else None,
             'saved_norm':math.sqrt(number(edit['actual_norm_squared'])) if edit else None,
             'actual_ball_feasible':cert['feasible'] if cert else False,
             'active_soft_hinges':cert.get('active_hinges') if cert else None,
             'saved_changed_coordinates':edit['changed_saved_coordinates'] if edit else None,
             'saved_checkpoint_same_as_fit_base':candidate['identity']==candidate['edit']['base'] if candidate else None,
             'protected_4177_word_receipt':edit['protected_network_words'] if edit else None,
             'train_gates':train['gates'][label],'selection_gates':seal['gates'][label],
             'rejection_reasons':[key for key,value in seal['gates'][label].items() if not value],
             'raw_full_checkpoint_materialized':False,
             'raw_full_checkpoint_note':'Only the predeclared selected aliases were materialized as complete original checkpoints.'}
        for split,summary in [('train',t),('selection',s)]:
            row[split+'_J_gain_exact']=summary['actual_J_gain'] if summary else None
            row[split+'_J_gain']=number(summary['actual_J_gain']) if summary else None
            row[split+'_unsafe_all_states']=summary['unsafe_all_states'] if summary else None
            row[split+'_unsafe_reachable_states']=summary['unsafe_reachable_states'] if summary else None
            for key in ('J','mean','cvar','calls'):
                row[split+'_'+key]=number(summary['candidate'][key]) if summary else None
                row[split+'_delta_'+key]=number(F(summary['candidate'][key])-F(summary['baseline'][key])) if summary else None
        if not anchor['available']:row['causal_category']='No positive safe TRAIN witness; explicit zero edit, not optimizer infeasibility.'
        elif row['fit_error'] is not None:row['causal_category']='Recorded fitting or serialization failure.'
        elif row['selection_J_gain_exact']=='0':row['causal_category']='Fresh selection pooled J exactly ties baseline; strict-improvement gate fails independently of safety.'
        else:row['causal_category']='Selection quality or safety gate fails; inspect exact per-state certificates.'
        rows.append(row)
    result={'schema':'hepta-v6-existing-results-readonly-summary','rows':rows,'selected':seal['selected'],
        'selection_notes':seal['selection_notes'],'baseline':{split:{k:number(obj['summaries']['e6']['candidate'][k]) for k in ('J','mean','cvar','calls')} for split,obj in [('train',train),('selection',seal)]},
        'compile':{key:compiled[key] for key in ('classes','safety_rows','old_occupancy_safety_rows','positive_opportunities')},
        'all_raw_fit_receipts_complete':len(rows)==20,'test_worlds':0,'test_entropy_generated':False,
        'read_only':True,'new_Actor_calls':0,'new_worlds':0,'new_fits':0,
        'margin_scope':'Hinge penalty is a soft common surrogate; active_hinges is not a hard margin gate. Actor safety/J gates decide selection.',
        'rounding_scope':'Requested and actual saved-word objectives/norms are reported separately. No serialization failure was suppressed.',
        'no_global_infeasibility_claim':True,'no_population_equivalence_claim':True}
    with (HERE/'ALL20_RAW_SUMMARY.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    columns=['label','fit_status','optimizer_termination','saved_norm','saved_changed_coordinates','base_objective','realized_objective','realized_gap_upper','active_soft_hinges','train_J_gain','train_unsafe_all_states','train_unsafe_reachable_states','selection_J_gain','selection_unsafe_all_states','selection_unsafe_reachable_states','solver_CPU_seconds','fit_stage_CPU_seconds']
    with (HERE/'ALL20_RAW_SUMMARY.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    print(json.dumps({'baseline':result['baseline'],'compile':result['compile'],'rows':[{k:row[k] for k in columns} for row in rows],'selected':result['selected']},indent=2))

if __name__=='__main__':main()
