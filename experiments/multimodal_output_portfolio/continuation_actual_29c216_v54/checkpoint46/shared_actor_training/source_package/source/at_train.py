"""Sixteen registered rounds, at most two same-origin integer edits each."""
from fractions import Fraction as F
import at_contract as C
from wa_io import need,pin,raw_json
from wa_graph import rat,wire,iv
from at_data import admit_training
from at_policy import initial,predictions,proposal_site,edit
from at_witness import evaluate

def train(data,store,check,args):
    pack=admit_training(data,args,store,check);er,ex,graph,view,teacher,checked,labels=pack
    store.write('VISIBLE_FEATURE_CONTRACT.json',(C.PARENT/'data/VISIBLE_FEATURE_CONTRACT.json').read_bytes())
    current=initial();store.obj('INITIAL_PARAMETERS.json',current)
    first=evaluate(pack,current,current,'initial',store,check)
    need(first['initial']['baseline']==first['initial']['proposal'],'Initial identical policy self-evaluation')
    initial_value=first['initial']['proposal'];current_value=initial_value
    steps=[];evaluations=['initial'];updates=0;candidate_count=0;nonzero_edits=0
    sums=dict(first['counts']);scope_actions=sum(len(aa) for row in checked for aa in row[1].values() if len(aa)>1)
    for step in range(1,C.STEPS+1):
        check();origin={a:list(w) for a,w in current.items()};origin_value=current_value
        predicted=predictions(view,origin);sites=proposal_site(view,predicted,labels,step)
        prefix='steps/%02d'%step
        proposed=[] if sites['selected'] is None else [edit(origin,sites['selected'],size) for size in C.STEP_SIZES]
        plan={'schema':C.PROFILE+'.step-plan','step':step,'origin':origin,'origin_value':origin_value,
              'margin_sites':sites,'step_sizes':list(C.STEP_SIZES) if proposed else [],
              'proposals':proposed,'both_from_one_origin':True,'no_true_teacher_argmax_claim':True}
        store.obj(prefix+'/PLAN.json',plan)
        candidates=[]
        for j,weights in enumerate(proposed):
            label='step%02d_candidate%d'%(step,j);candidate_count+=1
            nonzero_edits+=2*sum(sites['selected']['z'])
            need(candidate_count<=C.CANDIDATES,'At most32 registered finite candidates')
            store.obj(prefix+'/CANDIDATE_%d_REGISTERED.json'%j,{'label':label,'origin':origin,
                'proposal':weights,'status':'REGISTERED_NOT_YET_EVALUATED'})
            try:ev=evaluate(pack,origin,weights,label,store,check)
            except BaseException as exc:
                try:store.obj(prefix+'/CANDIDATE_%d_FAILED.json'%j,{'label':label,'status':'FAILED',
                    'error':repr(exc),'current_parameters_unchanged':origin,'not_admitted':True})
                except BaseException as later:exc.add_note('Candidate failure artifact: '+repr(later))
                raise
            evaluations.append(label);need(len(evaluations)<=C.EVALUATIONS,'One initial plus at most32 gates')
            need(ev['initial']['baseline']==origin_value,'Both trial baselines equal the current own value')
            lo,hi=iv(ev['initial']['proposal']);blo,bhi=iv(origin_value)
            candidates.append({'index':j,'step_size':C.STEP_SIZES[j],'label':label,
                'parameters':weights,'evaluation':store.files['evaluations/'+label+'/EVALUATION.json'],
                'own_value':ev['initial']['proposal'],'direct_gain':{'lo':wire(lo-bhi),'hi':wire(hi-blo)},
                'strict_own_interval_eligible':lo>bhi})
            for k,v in ev['counts'].items():sums[k]+=v
        eligible=[v for v in candidates if v['strict_own_interval_eligible']]
        chosen=max(eligible,key=lambda v:rat(v['own_value']['lo'])) if eligible else None
        if chosen is not None:
            current=chosen['parameters'];current_value=chosen['own_value'];updates+=1
        for v in candidates:
            v['status']='ACCEPTED' if v is chosen else 'HOLD'
            v['reason']='strict_own_lower_above_current_upper' if v is chosen else (
                'strict_but_other_candidate_has_larger_lower_or_first_tie' if v['strict_own_interval_eligible']
                else 'no_strict_own_interval_separation')
        result={'schema':C.PROFILE+'.step-result','step':step,'origin':origin,'origin_value':origin_value,
            'plan':store.files[prefix+'/PLAN.json'],'candidates':candidates,
            'selected_index':None if chosen is None else chosen['index'],
            'status':'ACCEPTED' if chosen else 'HOLD','reason':('no_positive_teacher_margin' if not proposed else
                'strict_own_interval_gate' if chosen else 'both_registered_candidates_held'),
            'current':current,'current_value':current_value,'all_attempts_and_unaccepted_results_preserved':True}
        store.obj(prefix+'/RESULT.json',result);steps.append(result)
    need(updates<=16 and candidate_count<=32,'Finite actual shared-head update count')
    store.obj('FINAL_PARAMETERS.json',{'schema':C.PROFILE+'.deployable-parameters','weights':current,
        'pure_actor_source':'source/at_inference.py:infer_head',
        'training_prediction_source':'dependencies/witness_path/source/wa_actor.py:infer_current',
        'same_5_by_9_parameters_for_all_rows_and_nodes':True,'offline_teacher_inputs_required_at_inference':False,
        'online_runtime_integration_qualified':False,'heldout_or_generalization_qualified':False})
    store.obj('COMPLETE_TRAINING_TRACE.json',{'initial':first,'steps':steps,'evaluation_order':evaluations})
    lo,hi=iv(current_value);a,b=iv(initial_value)
    return {'schema':C.PROFILE+'.result','passed':True,'source_manifest_sha256':args.source_sha,
        'parent_witness_source_manifest_sha256':C.WITNESS_MF,'parent_DS_source_manifest_sha256':C.DS_MF,
        'steps_completed':16,'candidate_count':candidate_count,'accepted_updates':updates,
        'candidate_parameter_words_saved':45*candidate_count,'integer_edit_assignments':18*candidate_count,
        'nonzero_integer_edit_assignments':nonzero_edits,
        'evaluation_order':evaluations,'initial_own_value':initial_value,'final_own_value':current_value,
        'final_minus_initial_direct':{'lo':wire(lo-b),'hi':wire(hi-a)},'counts':sums,
        'actor_prediction_passes':2*len(evaluations)+16,
        'actor_dot_products':(2*len(evaluations)+16)*scope_actions,
        'actor_scalar_products':9*(2*len(evaluations)+16)*scope_actions,
        'original_gate_invocations':len(evaluations),'final_parameters':store.files['FINAL_PARAMETERS.json'],
        'complete_trace':store.files['COMPLETE_TRAINING_TRACE.json'],
        'ordinary_J_identity':store.files['ORDINARY_J_IDENTITY.json'],'fixed_mu':['1/2','1/2'],
        'target_free_actor_function_inputs_only':True,'teacher_is_heuristic_not_certified_argmax':True,
        'new_DS_forward_native_codec_calls':0,'shared_W_updates':0,'joint_W_training_claimed':False,
        'all_failed_runs_require_separate_failure_records':True,'independent_saved_reader_actual':None,
        'global_parameter_optimum_Markov_sufficiency_or_generalization_claimed':False}

