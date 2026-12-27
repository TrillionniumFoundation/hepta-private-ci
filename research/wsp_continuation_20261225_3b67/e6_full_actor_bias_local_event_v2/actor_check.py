"""One parent and one complete original candidate Actor per supplied old state."""
import copy
import struct
import capture_head
import selection_contract as contract

need=contract.need

def packed(values,n,label):
    need(type(values) is list and len(values)==n and all(type(v) is float for v in values),
         label+'_EXACT_PYTHON_FLOAT_AXIS')
    raw=struct.pack('<'+'d'*n,*values)
    contract.words(raw,n)
    return raw

def prediction_bytes(prediction):
    need(type(prediction) is dict and set(prediction)=={'q','belief','mass','bank','logit'},
         'ORIGINAL_PREDICTION_SCHEMA')
    q=packed(prediction['q'],6,'SIX_ACTION_SCORES')
    p=packed([prediction['belief']],1,'BELIEF')
    logit=packed([prediction['logit']],1,'LOGIT')
    need(q[:8]==bytes(8) and 0<=contract.decode_word(contract.words(p,1)[0])<=1,
         'STOP_POSITIVE_ZERO_AND_BELIEF_DOMAIN')
    return {'out4':q[8:32]+logit,'q6':q,'belief':p,
            'mass':packed(prediction['mass'],33,'MASS'),
            'bank':packed(prediction['bank'],9,'BANK')}

def actor_fingerprint(np,actor):
    need(actor.family=='renewal' and type(actor.n_grid) is int and actor.n_grid==31,
         'EXACT_ORIGINAL_E6_RENEWAL_FAMILY')
    network=capture_head.check_network(np,actor.network)
    arrays={}
    for name,value,shape in (('confusion',actor.confusion,(2,2)),('mask',actor.mask,(33,3))):
        need(type(value) is np.ndarray and value.shape==shape and value.flags.c_contiguous
             and value.flags.aligned,'FIXED_CORE_ARRAY_LAYOUT')
        if name=='confusion':
            need(value.dtype.str=='<f8','F64_CONFUSION')
            capture_head.finite_words(value.tobytes(order='C'),4,'CONFUSION')
        else:
            need(value.dtype.str=='|b1','BOOLEAN_THRESHOLD_MASK')
        arrays[name]={'shape':list(shape),'dtype':value.dtype.str,
                      'words':contract.pin(value.tobytes(order='C'))}
    need(type(actor.tables) is dict and 1<=len(actor.tables)<=128,'ORIGINAL_COMPLETE_TABLE_SET')
    tables=[]
    for (dt,drive),value in sorted(actor.tables.items()):
        need(type(dt) in (int,float) and type(drive) in (int,float) and drive in (-1,0,1)
             and 0<float(dt)<=2,'ORIGINAL_TABLE_KEY')
        capture_head.layout(np,value,(33,33),'FULL_TRANSITION_TABLE')
        raw=value.tobytes(order='C');capture_head.finite_words(raw,1089,'TRANSITION_TABLE')
        tables.append({'dt_word':struct.pack('<d',float(dt)).hex(),'drive':int(drive),'words':contract.pin(raw)})
    return {'network':network,'core_arrays':arrays,'tables':tables,
            'artifact':contract.pin(contract.canonical(actor.artifact))}

def construct(np,policy_class,artifact,candidate_raw,parent_head,counts):
    need(type(artifact) is dict and artifact['family']=='renewal' and artifact['n_grid']==31
         and artifact['schema']=='joint-policy-v1','ORIGINAL_E6_ARTIFACT')
    original_artifact_bytes=contract.canonical(artifact)
    changed=copy.deepcopy(artifact)
    need(contract.pin(struct.pack('<4d',*artifact['network']['b2']))==contract.PARENT_BIAS_PIN,
         'CHECKPOINT_BIAS_DIRECT_EXTRACTION')
    contract.words(candidate_raw,4)
    changed['network']['b2']=list(struct.unpack('<4d',candidate_raw))
    parent_without=copy.deepcopy(artifact);candidate_without=copy.deepcopy(changed)
    parent_without['network']['b2']=None;candidate_without['network']['b2']=None
    need(contract.canonical(parent_without)==contract.canonical(candidate_without),
         'ONLY_FOUR_BIAS_STORAGE_WORDS_SUBSTITUTED')
    actors=[]
    for name,item in (('parent',artifact),('candidate',changed)):
        counts[name+'_full_actor_constructor_attempts']+=1
        actor=policy_class(item)
        counts[name+'_full_actor_constructor_returns']+=1
        actors.append(actor)
    parent,candidate=actors
    before=(actor_fingerprint(np,parent),actor_fingerprint(np,candidate))
    for name in ('w1','w2','b1','b2'):
        need(before[0]['network'][name]['words']==parent_head['network'][name]['words'],
             'ORIGINAL_FULL_NETWORK_WORD_IDENTITIES')
        actual_layout=dict(before[0]['network'][name]['layout'])
        saved_layout=dict(parent_head['network'][name]['layout'])
        actual_layout.pop('address_mod_64');saved_layout.pop('address_mod_64')
        need(contract.canonical(actual_layout)==contract.canonical(saved_layout),
             'ORIGINAL_LAYOUT_WITH_NEW_ALLOCATION_ADDRESS_RECORDED_SEPARATELY')
        expected=contract.pin(candidate_raw) if name=='b2' else before[0]['network'][name]['words']
        need(before[1]['network'][name]['words']==expected,'CANDIDATE_NETWORK_WORD_EXTENT')
    need(before[0]['core_arrays']==before[1]['core_arrays'] and before[0]['tables']==before[1]['tables'],
         'UNCHANGED_RENEWAL_CORE_AND_DECODER_ARRAYS')
    need(contract.canonical(artifact)==original_artifact_bytes,'PARENT_ARTIFACT_OBJECT_UNCHANGED')
    return parent,candidate,before

def verify_one(np,parent,candidate,original_legal,original_action,public,state,mask,row,
               parent_expected,candidate_expected,admission,fenv,controls,counts,emit):
    counts['state_pair_attempts']+=1
    need(type(mask) is list and len(mask)==6 and all(type(v) is bool for v in mask) and any(mask),
         'EXACT_SIX_BOOLEAN_MASK')
    legal=tuple(i for i,v in enumerate(mask) if v)
    need(list(legal)==row['legal'] and original_legal(public,state)==mask
         and state['terminal'] is False and state['tick']==row['tick'],
         'ORIGINAL_LEGAL_FUNCTION_AND_STATE')
    state_before=contract.canonical(state);public_before=contract.canonical(public)
    observations=[]
    for label,actor,expected,bias in (
            ('parent',parent,parent_expected,admission['parent_words']),
            ('candidate',candidate,candidate_expected,admission['candidate_words'])):
        need(contract.words(actor.network['b2'].tobytes(order='C'),4)==bias,'BOUND_ACTUAL_ACTOR_BIAS')
        observed_before=fenv.observe()
        need(observed_before['controls']==controls,'ACTUAL_FLOAT_CONTROLS_BEFORE_PREDICT')
        emit({'phase':'FULL_ACTOR_PREDICT_INTENT','world':row['world'],'physical_id':row['physical_id'],
              'actor':label,'state':contract.pin(state_before),'public':contract.pin(public_before)})
        counts[label+'_full_Actor_predict_attempts']+=1
        prediction=actor.predict(public,state)
        counts[label+'_full_Actor_predict_returns']+=1
        observed_after=fenv.observe()
        need(observed_after['controls']==controls,'ACTUAL_FLOAT_CONTROLS_AFTER_PREDICT')
        raw=prediction_bytes(prediction)
        emit({'phase':'FULL_ACTOR_PREDICT_RETURN','world':row['world'],'physical_id':row['physical_id'],
              'actor':label,'out4_f64le_hex':raw['out4'].hex(),'q6_f64le_hex':raw['q6'].hex(),
              'belief_f64le_hex':raw['belief'].hex(),'mass_f64le_hex':raw['mass'].hex(),
              'bank_f64le_hex':raw['bank'].hex(),'floating_controls_before':observed_before,
              'floating_controls_after':observed_after})
        need(raw['out4']==expected,label.upper()+'_ALL_FOUR_OUTPUT_WORDS_EXACT')
        counts[label+'_four_output_words_verified']+=4
        counts[label+'_original_argmax_attempts']+=1
        action=original_action(prediction,mask)
        counts[label+'_original_argmax_returns']+=1
        exact=contract.exact_argmax(contract.words(raw['q6'],6),legal)
        need(type(action) is int and action==exact and mask[action],'EXACT_LOW_INDEX_TIE_AND_MASK')
        need(contract.canonical(state)==state_before and contract.canonical(public)==public_before,
             'ORIGINAL_PUBLIC_AND_STATE_WORDS_UNCHANGED')
        observations.append((raw,action))
    (p,old),(c,new)=observations
    need(old==row['parent_action'],'ORIGINAL_CACHED_ACTION_REPLAY')
    need(p['out4'][24:]==c['out4'][24:] and p['belief']==c['belief']
         and p['q6'][:8]+p['q6'][32:]==c['q6'][:8]+c['q6'][32:]
         and p['mass']==c['mass'] and p['bank']==c['bank'],
         'ACTUAL_BELIEF_TERMINAL_AND_REPRESENTATION_OUTPUTS_UNCHANGED')
    terminal=contract.exact_argmax(contract.words(p['q6'],6),tuple(a for a in legal if a in contract.TERMINAL))
    need(terminal==row['terminal_action']
         and contract.words(p['q6'],6)[terminal]==row['terminal_word'],'ACTUAL_TERMINAL_SCORE_AND_WINNER')
    expected_action=contract.event_action(row,admission['parameter_word'])
    need(new==expected_action and (new==old or new in contract.TERMINAL),
         'ACTUAL_CANDIDATE_ACTION_EQUALS_EVENT_PREFIX_POLICY')
    counts['state_pairs_verified']+=1
    counts['prefix_preserving_actions_verified']+=1
    return {'world':row['world'],'physical_id':row['physical_id'],'tick':row['tick'],'legal':list(legal),
        'parent_action':old,'candidate_action':new,'event_predicted_action':expected_action,
        'threshold_word':row['threshold_word'],'parameter_word':admission['parameter_word'],
        'state_identity':contract.pin(state_before),'public_identity':contract.pin(public_before),
        'parent4_actual_f64le_hex':p['out4'].hex(),'candidate4_actual_f64le_hex':c['out4'].hex(),
        'candidate4_reference_f64le_hex':candidate_expected.hex(),
        'parent_q6_f64le_hex':p['q6'].hex(),'candidate_q6_f64le_hex':c['q6'].hex(),
        'four_word_parent_and_candidate_gates':True,'six_action_tie_and_mask_gates':True,
        'actual_continuation_prefix_preserved':True,'hidden_not_separately_extracted':True,
        'decision':None,'adoption_authorized':False}

