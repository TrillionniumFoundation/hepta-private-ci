"""Independent finite-learning record audit; original no-isqrt gate is reused.

Does not import the trainer, proposal constructor, actor implementation or risk
constructor. The only mathematical subprocess is the original frozen gate on
already saved witnesses. No DS execution, new roots, target or model calls.
"""
from fractions import Fraction as F
import sys
from pathlib import Path
import at_contract as C
from wa_io import need,fields,parse,pin,raw_json,descriptor,read
from wa_graph import rat,wire,iv
from wa_admission import lifecycle
from at_data import extracted,TrainingFiles
from at_gate import run_gate

FLAGS=('complete_original_training_process_and_all_files_reviewed',
       'same_qualified_DS_extraction_and_fixed_mu_owner_reviewed',
       'independent_parameter_audit_and_original_gate_replay_reviewed')
FEATURES=('constant','flows_over_two','resets_left','cash_over_cap','entry_paid',
          'physical_ticks_over_32','first_atom_zero','first_atom_fifteen','last_transition_reset')

def eq(a,b,message):
    need(raw_json(a)==raw_json(b),message)

def parameters(w):
    fields(w,C.ACTIONS,'Exactly five shared action rows')
    need(all(type(v) is list and len(v)==9 and all(type(x) is int and -64<=x<=64 for x in v)
             for v in w.values()),'Bounded exact integer shared head, no bool or hidden row parameters')
    return w

def feature(n):
    # This separate implementation only reads the declared present metadata.
    h=n['history'];first=h[0][2] if h and h[0][0]=='flow' else None
    x=(F(1),F(n['remaining_flows'],2),F(n['remaining_resets']),16*rat(n['cash']),
       F(int(n['entry_paid'])),F(n['physical_ticks'],32),F(int(first==0)),
       F(int(first==15)),F(int(bool(h) and h[-1]==['reset'])))
    need(len(x)==9 and all(0<=v<=1 for v in x),'Nine bounded observed coordinates')
    return x

def feature_hex(x):
    return raw_json({'schema':'ndu.shared-actor.finite-witness-path.v1.resource-features',
        'names':list(FEATURES),'values':[wire(v) for v in x]}).hex()

def forward(view,w):
    parameters(w);rows=[]
    for row in view['rows']:
        rec={}
        for n in row['nodes']:
            aa=n['legal_actions'];x=feature(n)
            need(aa==[a for a in C.ACTIONS if a in aa] and aa and aa[0]=='stop','Original legal tie order')
            if len(aa)==1:scores=None;choice='stop';hx=None
            else:
                ss={a:sum((F(w[a][j])*x[j] for j in range(9)),F(0)) for a in aa}
                choice=aa[0]
                for a in aa[1:]:
                    if ss[a]>ss[choice]:choice=a
                scores={a:wire(ss[a]) for a in aa};hx=feature_hex(x)
            rec[n['key']]={'identity':n['identity'],'legal_actions':aa,
                'visible_feature_hex':hx,'choice':choice,'scores':scores}
        rows.append({'index':row['index'],'nodes':rec})
    return rows

def sites(view,pred,labels,step):
    rows=[]
    for vr in view['rows']:
        i=vr['index']
        for n in vr['nodes']:
            aa=n['legal_actions']
            if len(aa)<2:continue
            p=pred[i]['nodes'][n['key']];s={a:rat(p['scores'][a]) for a in aa};teacher=labels[(i,n['key'])]
            other=[a for a in aa if a!=teacher];comp=other[0]
            for a in other[1:]:
                if s[a]>s[comp]:comp=a
            margin=s[teacher]-s[comp];gap=1-margin
            if gap>0:rows.append({'row':i,'key':n['key'],'label':teacher,'competitor':comp,
                'margin':wire(margin),'violation':wire(gap),'z':[int(x>=F(1,2)) for x in feature(n)],
                'visible_feature_hex':p['visible_feature_hex']})
    rows=sorted(rows,key=lambda x:(-rat(x['violation']),x['row'],x['key']))
    index=(step-1)%len(rows) if rows else None
    return {'ordered_positive_margin_violations':rows,'selected_index':index,
            'selected':None if index is None else rows[index],'teacher_label_is_true_argmax_claimed':False}

def changed(w,s,eta):
    parameters(w);need(eta in (1,2) and s['z'][0]==1,'Prespecified nonzero integer edit')
    out={a:[w[a][j]+eta*s['z'][j]*(int(a==s['label'])-int(a==s['competitor']))
             for j in range(9)] for a in C.ACTIONS}
    parameters(out);need(out!=w,'Real shared-head word edit');return out

def expected_counts(checked):
    flows=sum(sum(a.startswith('flow:') for a in aa) for row in checked for aa in row[1].values())
    return {'risk_enclosures':3*flows+3,'risk_points':6*flows+6,'isqrt_calls':6*flows+6,
        'centered_variance_terms':96*flows+12,'new_model_native_codec_calls':0,'parameter_updates':0}

def evaluation(tf,pack,label,base,trial,store,check):
    er,_ex,graph,view,teacher,checked,_labels=pack;pre='evaluations/'+label
    summary=tf.json(pre+'/EVALUATION.json');gp=tf.json(pre+'/gate/PROCESS.json',True)
    gate=tf.json(pre+'/GATE_INPUT.json');actor=tf.json(pre+'/ACTOR.json');pm=tf.json(pre+'/PARAMETERS.json')
    orig=tf.json(pre+'/gate/output/RESULT.json',True);fc=parse(tf.raw('VISIBLE_FEATURE_CONTRACT.json'))
    eq(tf.raw('VISIBLE_FEATURE_CONTRACT.json').hex(),(C.PARENT/'data/VISIBLE_FEATURE_CONTRACT.json').read_bytes().hex(),
       'Exact original visible-feature scope, including its historical untrained flag')
    eq(actor,{'schema':C.PROFILE+'.actor-records','evaluation':label,'visible_graph':er['visible_graph'],
        'baseline':forward(view,base),'proposal':forward(view,trial),
        'reads_teacher_reward_p_or_future_children':False},'Separate full current-only actor implementation')
    eq(pm,{'schema':C.PROFILE+'.actor-parameters','evaluation':label,
        'source_manifest':pin((C.ROOT/'SOURCE_MANIFEST.json').read_bytes()),'baseline':base,'proposal':trial,
        'same_parameters_at_all_rows_and_nodes':True,'features':fc,
        'online_integration_or_generalization_qualified':False},'Same shared parameters everywhere')
    fields(gate,('schema','source_manifest_sha256','prerequisites','rows','initial'),'Exact original gate input ABI')
    need(gate['schema']=='ndu.shared-actor.saved-interval-gate.input.v1'
         and gate['source_manifest_sha256']==C.DS_MF,'Same original DS theorem/gate')
    expected={k:{'path':'extract/evidence/'+k+'.json',**p} for k,p in er['gate_originals'].items()}
    expected.update({'visible_feature_contract':{'path':'VISIBLE_FEATURE_CONTRACT.json',**tf.files['VISIBLE_FEATURE_CONTRACT.json']},
        'actor_source_and_parameter_manifest':{'path':pre+'/PARAMETERS.json',**tf.files[pre+'/PARAMETERS.json']},
        'actor_inference_saved_records':{'path':pre+'/ACTOR.json',**tf.files[pre+'/ACTOR.json']}})
    need(len(expected)==8,'Five unchanged originals and three actor/feature prerequisites')
    eq(gate['prerequisites'],expected,'Every exact prerequisite path and byte pin')
    for d in expected.values():eq(pin(tf.raw(d['path'])),{k:d[k] for k in ('bytes','sha256')},'Actual prerequisite body')
    need(type(gate['rows']) is list and len(gate['rows'])==2,'Both actual rows')
    for i,row in enumerate(gate['rows']):
        fields(row,('index','fees','nodes'),'Full gate row');eq(row['index'],i,'Row order');eq(row['fees'],graph['rows'][i]['fees'],'Fees')
        need(type(row['nodes']) is list and len(row['nodes'])==len(graph['rows'][i]['nodes']),'All actual nodes')
        old={n['key']:n for n in teacher['rows'][i]['nodes']}
        for original,n in zip(graph['rows'][i]['nodes'],row['nodes']):
            keys=set(original)-{'physical_ticks'}
            fields(n,keys|{'tables','visible_feature_hex','critic_Q'},'No omitted graph relation or unbound field')
            eq({k:n[k] for k in keys},{k:original[k] for k in keys},'Own children, law, clock, cash and hard reward from same graph')
            fields(n['tables'],('baseline','proposal','optimal'),'Three distinct complete child tables')
            for policy in ('baseline','proposal'):
                prediction=actor[policy][i]['nodes'][n['key']]
                eq(n['tables'][policy]['choice'],prediction['choice'],'Own table choice equals visible actor')
            eq(n['tables']['optimal']['value'],old[n['key']]['optimal_envelope']['value'],'All-option envelope remains original')
            eq(n['visible_feature_hex'],actor['proposal'][i]['nodes'][n['key']]['visible_feature_hex'],'Current visible bytes')
            eq(n['critic_Q'],actor['proposal'][i]['nodes'][n['key']]['scores'],'Actor scores are labels, not teacher values')
    eq(gate['initial']['optimal']['value'],teacher['all_original_comparisons']['dynamic']['value']['measures']['mu']['optimal_envelope']['value'],
       'Same fixed request measure optimal envelope')
    counts=expected_counts(checked);eq(tf.json(pre+'/COUNTS.json'),counts,'Exact new constructor operation counts')
    command=[sys.executable,'-I','-B','-u',str(C.PARENT/'gate/VERIFY_ACTOR_INTERVALS.py'),
        '--input',str(tf.root/pre/'GATE_INPUT.json'),'--evidence-root',str(tf.root),'--output',str(tf.root/pre/'gate/output')]
    request={'args':command,'source':pin((C.PARENT/'gate/VERIFY_ACTOR_INTERVALS.py').read_bytes()),
        'input':tf.files[pre+'/GATE_INPUT.json'],'timeout_seconds':C.GATE_TIMEOUT,'max_output_files':3,
        'max_output_bytes':3*C.GATE_FILE_CAP,'replay_or_retry':False}
    eq(tf.json(pre+'/gate/REQUEST.json'),request,'One registered original gate process')
    fields(gp,('schema','command','source','input','exit_code','error','elapsed_seconds','streams','result','passed',
               'new_model_native_codec_DS_calls','isqrt_calls','automatic_retry'),'Whole original gate process')
    need(gp['schema']==C.PROFILE+'.gate-process' and gp['passed'] is True and type(gp['exit_code']) is int
         and gp['exit_code']==0 and gp['error'] is None and gp['automatic_retry'] is False
         and gp['new_model_native_codec_DS_calls']==gp['isqrt_calls']==0,'Successful zero-new-model checker process')
    eq(gp['command'],command,'Gate exact argv');eq(gp['source'],request['source'],'Gate original source');eq(gp['input'],request['input'],'Gate witness input')
    for stream in ('stdout.original.bin','stderr.original.bin'):
        body=tf.raw(pre+'/gate/'+stream);need(len(body)<=C.GATE_FILE_CAP,'Whole gate stream cap')
        eq(gp['streams'][stream],pin(body),'Untruncated original child stream')
    need(set(gp['streams'])=={'stdout.original.bin','stderr.original.bin'},'Exactly two complete streams')
    eq(gp['result'],tf.files[pre+'/gate/output/RESULT.json'],'Original arithmetic result pin')
    fresh,new_process=run_gate(store,'replay/'+label,tf.root/pre/'GATE_INPUT.json',tf.root,check)
    # Timing is the only deliberately nondeterministic field of the frozen gate.
    eq({k:v for k,v in orig.items() if k!='elapsed_before_close_seconds'},
       {k:v for k,v in fresh.items() if k!='elapsed_before_close_seconds'},'Independent original gate replay of saved arithmetic')
    initial={t:gate['initial'][t]['value'] for t in ('baseline','proposal','optimal')}
    eq(fresh['initial'],initial,'Gate owns the full same-policy recursion and fixed initial aggregation')
    eq(summary,{'schema':C.PROFILE+'.evaluation','label':label,'parameters':tf.files[pre+'/PARAMETERS.json'],
        'actor':tf.files[pre+'/ACTOR.json'],'gate_input':tf.files[pre+'/GATE_INPUT.json'],'gate_result':gp['result'],
        'gate_process':tf.files[pre+'/gate/PROCESS.json'],'initial':initial,'counts':counts,
        'same_origin_for_both_candidates':True,'all_new_witness_risk_arithmetic_independently_checked':True},
       'Whole saved evaluation joined to raw complete actor, witness and gate')
    return summary,{'process':new_process,'arithmetic_counts':fresh['counts']}

def verify(data,store,check,args):
    fields(data,('schema','normal_contract','training_result','training_receipt','training_normal_originals','root_review'),
           'Independent saved-learning input')
    need(data['schema']==C.PROFILE+'.saved-input','Separate saved-reader profile')
    rootraw=descriptor(data['root_review'],4<<20,check);review=parse(rootraw)
    fields(review,('schema','passed','source_manifest_sha256','input_identity','flags','actual_training_job_id','actual_saved'),'Saved root review')
    fields(review['flags'],FLAGS,'Three separate actual/source review decisions')
    need(review['schema']==C.PROFILE+'.saved-root-review' and review['passed'] is True
         and review['source_manifest_sha256']==args.source_sha and review['actual_saved'] is None
         and all(x is True for x in review['flags'].values())
         and review['input_identity']==pin(raw_json({k:v for k,v in data.items() if k!='root_review'}))['sha256'],
         'No future success or source-only review substituted for real training')
    store.write('ROOT_REVIEW.original.json',rootraw)
    tf=TrainingFiles(data['training_result'],data['training_receipt'],check)
    original_input=tf.json('INPUT.original.json',True);original_request=tf.json('REQUEST.json')
    fields(original_input,('schema','normal_contract','extract_result','extract_receipt','root_review'),'Original exact training input')
    fields(original_request,('input','input_sha','source_sha','output'),'Original exact argparse request')
    need(original_input['schema']==C.PROFILE+'.input' and original_request['source_sha']==args.source_sha
         and original_request['output']==str(tf.root)
         and original_request['input_sha']==tf.files['INPUT.original.json']['sha256'],'Original full input and source identity')
    nc=original_input['normal_contract'];fields(nc,('host','executable','cwd','env','idempotency_key','timeout_seconds',
        'memory_max_bytes','cpu_quota_percent','nice'),'Exact original normal contract')
    eq(nc,{'host':'desktop','executable':sys.executable,'cwd':str(tf.root.parent),'env':{'PYTHONHASHSEED':'0'},
        'idempotency_key':C.KEY+'-first','timeout_seconds':1950,'memory_max_bytes':1536<<20,
        'cpu_quota_percent':100,'nice':15},'Original registered process resources and identity')
    expected_normal=dict(nc,args=['-I','-B','-u',str(C.ROOT/'source/RUN_TRAIN.py'),'--input',original_request['input'],
        '--input-sha',original_request['input_sha'],'--source-sha',args.source_sha,'--output',str(tf.root)])
    eq(tf.json('NORMAL_EXPECTED.json'),expected_normal,'Derived actual normal, not a self-reported summary')
    fields(data['training_normal_originals'],('request','start','status','logs'),'Complete original four normal records')
    raws={k:descriptor(d,16<<20,check) for k,d in data['training_normal_originals'].items()}
    need(sum(map(len,raws.values()))<=32<<20,'Whole formal envelopes are bounded, never truncated')
    life=lifecycle(raws,expected_normal,tf.receipt,'training',store)
    need(life['job_id']==review['actual_training_job_id'],'Same real root-reviewed process')
    for n in ('RESULT.json','RECEIPT.json','OUTPUT_MANIFEST.json'):
        store.write('original_training/'+n,read(tf.root/n,4<<20 if n!='RESULT.json' else 16<<20,check))
    inputs=tf.json('INPUT.original.json',True);rr=tf.json('ROOT_REVIEW.original.json')
    eq(tf.files['ROOT_REVIEW.original.json'],{k:inputs['root_review'][k] for k in ('bytes','sha256')},'Original review raw pin')
    fields(rr,('schema','passed','source_manifest_sha256','input_identity','flags','actual_training'),'Original training review')
    fields(rr['flags'],C.FLAGS,'Original five training decisions')
    need(rr['schema']==C.PROFILE+'.root-review' and rr['passed'] is True and rr['actual_training'] is None
         and rr['source_manifest_sha256']==args.source_sha and all(x is True for x in rr['flags'].values()),'Original new source review')
    eq(rr['input_identity'],pin(raw_json({k:v for k,v in inputs.items() if k!='root_review'}))['sha256'],'Original input identity')
    for n,d in (('RESULT.json',inputs['extract_result']),('RECEIPT.json',inputs['extract_receipt'])):
        eq(tf.files['extract/'+n],{k:d[k] for k in ('bytes','sha256')},'Exact whole copied extraction origin')
    pack=extracted({'path':str(tf.root/'extract/RESULT.json'),**tf.files['extract/RESULT.json']},
                   {'path':str(tf.root/'extract/RECEIPT.json'),**tf.files['extract/RECEIPT.json']},check)
    er,ex,graph,view,teacher,checked,labels=pack
    old=parse(ex['evidence/producer_result.json'],allow_float=True)
    eq(tf.json('ORDINARY_J_IDENTITY.json',True),{'schema':C.PROFILE+'.ordinary-J-identity',
        'original_producer_result':pin(ex['evidence/producer_result.json']),'original_ordinary_endpoint':old['ordinary_endpoint'],
        'fixed_W':old['starting_W'],'original_head_sha256':old['fixed_head_sha256'],'ordinary_endpoint_recomputed':False,
        'old_ordinary_J_acceptance_rules_changed':False,'joint_W_training_claimed':False,
        'ordinary_saved_endpoint_unchanged':True,'ordinary_J_improvement_claimed':False},'Old ordinary J retained without new computation')
    current={a:[1 if a=='stop' else 0]+[0]*8 for a in C.ACTIONS}
    eq(tf.json('INITIAL_PARAMETERS.json'),current,'Registered stop-biased shared head')
    first,first_replay=evaluation(tf,pack,'initial',current,current,store,check)
    eq(first['initial']['baseline'],first['initial']['proposal'],'Initial identical own-policy values')
    original=current_value=first['initial']['proposal'];order=['initial'];steps=[];count=updates=nonzero_edits=0
    sums=dict(first['counts']);all_gains=[];replay_counts={'initial':first_replay['arithmetic_counts']}
    for step in range(1,17):
        check();pre='steps/%02d'%step;origin={a:list(w) for a,w in current.items()};ov=current_value
        s=sites(view,forward(view,origin),labels,step)
        proposals=[] if s['selected'] is None else [changed(origin,s['selected'],eta) for eta in (1,2)]
        eq(tf.json(pre+'/PLAN.json'),{'schema':C.PROFILE+'.step-plan','step':step,'origin':origin,'origin_value':ov,
            'margin_sites':s,'step_sizes':[1,2] if proposals else [],'proposals':proposals,
            'both_from_one_origin':True,'no_true_teacher_argmax_claim':True},'Exact deterministic offline heuristic, not a certified teacher argmax')
        cs=[]
        for j,w in enumerate(proposals):
            label='step%02d_candidate%d'%(step,j);count+=1;need(count<=32,'Candidate cap')
            nonzero_edits+=2*sum(s['selected']['z'])
            eq(tf.json(pre+'/CANDIDATE_%d_REGISTERED.json'%j),{'label':label,'origin':origin,'proposal':w,
                'status':'REGISTERED_NOT_YET_EVALUATED'},'Both same-origin parameter matrices recorded before evaluation')
            e,replayed=evaluation(tf,pack,label,origin,w,store,check);order.append(label)
            replay_counts[label]=replayed['arithmetic_counts']
            eq(e['initial']['baseline'],ov,'Both candidate evaluations use identical current policy own children')
            lo,hi=iv(e['initial']['proposal']);ol,oh=iv(ov)
            cs.append({'index':j,'step_size':j+1,'label':label,'parameters':w,
                'evaluation':tf.files['evaluations/'+label+'/EVALUATION.json'],'own_value':e['initial']['proposal'],
                'direct_gain':{'lo':wire(lo-oh),'hi':wire(hi-ol)},'strict_own_interval_eligible':lo>oh})
            for k,v in e['counts'].items():sums[k]+=v
        eligible=[c for c in cs if c['strict_own_interval_eligible']];selected=None
        for c in eligible:
            if selected is None or rat(c['own_value']['lo'])>rat(selected['own_value']['lo']):selected=c
        if selected is not None:
            current=selected['parameters'];current_value=selected['own_value'];updates+=1
            all_gains.append(selected['direct_gain']['lo'])
        for c in cs:
            c['status']='ACCEPTED' if c is selected else 'HOLD'
            c['reason']='strict_own_lower_above_current_upper' if c is selected else (
                'strict_but_other_candidate_has_larger_lower_or_first_tie' if c['strict_own_interval_eligible']
                else 'no_strict_own_interval_separation')
        expected={'schema':C.PROFILE+'.step-result','step':step,'origin':origin,'origin_value':ov,
            'plan':tf.files[pre+'/PLAN.json'],'candidates':cs,'selected_index':None if selected is None else selected['index'],
            'status':'ACCEPTED' if selected is not None else 'HOLD','reason':('no_positive_teacher_margin' if not proposals else
                'strict_own_interval_gate' if selected is not None else 'both_registered_candidates_held'),
            'current':current,'current_value':current_value,'all_attempts_and_unaccepted_results_preserved':True}
        eq(tf.json(pre+'/RESULT.json'),expected,'All sixteen actual decisions including HOLD and unselected eligible candidate')
        steps.append(expected)
    eq(tf.json('COMPLETE_TRAINING_TRACE.json'),{'initial':first,'steps':steps,'evaluation_order':order},'Complete ordered learning trace')
    actual_labels={n.split('/')[1] for n in tf.files if n.startswith('evaluations/')}
    need(actual_labels==set(order) and len(order)<=33 and not any('FAILED' in n for n in tf.files),
         'All evaluations accounted for, no failed prefix upgraded to complete learning')
    eq(tf.json('FINAL_PARAMETERS.json'),{'schema':C.PROFILE+'.deployable-parameters','weights':current,
        'pure_actor_source':'source/at_inference.py:infer_head',
        'training_prediction_source':'dependencies/witness_path/source/wa_actor.py:infer_current',
        'same_5_by_9_parameters_for_all_rows_and_nodes':True,'offline_teacher_inputs_required_at_inference':False,
        'online_runtime_integration_qualified':False,'heldout_or_generalization_qualified':False},'One final target-free head')
    a,b=iv(original);lo,hi=iv(current_value)
    scope=sum(len(aa) for row in checked for aa in row[1].values() if len(aa)>1);passes=2*len(order)+16
    expected={'schema':C.PROFILE+'.result','passed':True,'source_manifest_sha256':args.source_sha,
        'parent_witness_source_manifest_sha256':C.WITNESS_MF,'parent_DS_source_manifest_sha256':C.DS_MF,
        'steps_completed':16,'candidate_count':count,'accepted_updates':updates,'evaluation_order':order,
        'candidate_parameter_words_saved':45*count,'integer_edit_assignments':18*count,
        'nonzero_integer_edit_assignments':nonzero_edits,
        'initial_own_value':original,'final_own_value':current_value,
        'final_minus_initial_direct':{'lo':wire(lo-b),'hi':wire(hi-a)},'counts':sums,
        'actor_prediction_passes':passes,'actor_dot_products':passes*scope,'actor_scalar_products':9*passes*scope,
        'original_gate_invocations':len(order),'final_parameters':tf.files['FINAL_PARAMETERS.json'],
        'complete_trace':tf.files['COMPLETE_TRAINING_TRACE.json'],'ordinary_J_identity':tf.files['ORDINARY_J_IDENTITY.json'],
        'fixed_mu':['1/2','1/2'],'target_free_actor_function_inputs_only':True,'teacher_is_heuristic_not_certified_argmax':True,
        'new_DS_forward_native_codec_calls':0,'shared_W_updates':0,'joint_W_training_claimed':False,
        'all_failed_runs_require_separate_failure_records':True,'independent_saved_reader_actual':None,
        'global_parameter_optimum_Markov_sufficiency_or_generalization_claimed':False}
    eq(tf.result,expected,'Exact complete result, counts, scope and unchanged ordinary objective')
    store.obj('INDEPENDENT_PARAMETER_AND_GATE_AUDIT.json',{'schema':C.PROFILE+'.independent-audit',
        'all_16_rounds_checked':True,'candidates_checked':count,'original_gate_replays':len(order),
        'accepted_step_gain_lowers':all_gains,'sum_accepted_step_gain_lowers':wire(sum(map(rat,all_gains),F(0))),
        'final_parameters':tf.files['FINAL_PARAMETERS.json'],'source_graph':er['graph'],'fixed_mu':['1/2','1/2'],
        'no_isqrt_or_witness_generation_here':True,'original_gate_sha256':C.GATE_SHA,
        'original_gate_arithmetic_counts_by_evaluation':replay_counts,
        'independent_actor_prediction_passes':passes,'independent_actor_dot_products':passes*scope,
        'independent_actor_scalar_products':9*passes*scope})
    return {'schema':C.PROFILE+'.saved-result','passed':True,'source_manifest_sha256':args.source_sha,
        'training_result':data['training_result'],'training_job':life,'whole_training_files':len(tf.files)+2,
        'independently_used_members':len(tf.used),'all_parameter_edits_and_acceptance_rules_checked':True,
        'all_saved_risk_witnesses_rechecked_by_original_gate':True,'original_gate_calls':len(order),
        'original_gate_arithmetic_counts_by_evaluation':replay_counts,
        'independent_actor_prediction_passes':passes,'independent_actor_dot_products':passes*scope,
        'independent_actor_scalar_products':9*passes*scope,
        'new_isqrt_risk_solver_model_native_codec_or_DS_calls':0,'accepted_updates':updates,
        'candidate_count':count,'final_own_value':current_value,'final_parameters':tf.files['FINAL_PARAMETERS.json'],
        'candidate_parameter_words_checked':45*count,'training_integer_edit_assignments_checked':18*count,
        'training_nonzero_integer_edit_assignments_checked':nonzero_edits,
        'offline_finite_fixed_W_learning_only':True,'ordinary_J_or_W_training_improvement_claimed':False,
        'online_integration_Markov_sufficiency_or_generalization_claimed':False}
