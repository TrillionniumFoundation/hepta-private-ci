"""Live-source bridge for the exact published N2 finite hard table.
Call AFTER the existing 192-payload seal, actual target release, score_released,
and the original objective rows. This module never calls a codec or a model.
The caller's normal/whole-typed-readback admission remains a separate gate.
"""
import hashlib,json,struct,sys
from pathlib import Path
from de_contract import *
SOURCE_FILE=Path(__file__).with_name('SOURCE_PINS.json')
def modules():
    pins=json.loads(SOURCE_FILE.read_bytes())['producer_modules']
    result={}
    for name,pin in pins.items():
        m=sys.modules.get(name)
        if m is None:raise ValueError('Actual producer must already have loaded pinned module '+name)
        path=Path(m.__file__)
        raw=path.read_bytes()
        if len(raw)!=pin['bytes'] or digest(raw)!=pin['sha256']:raise ValueError('Pinned actual producer module '+name)
        result[name]=m
    return result
def array_words(a,shape=None):
    if getattr(getattr(a,'dtype',None),'str',None)!='<f8':raise TypeError('Original little-endian F64 array')
    if shape is not None and tuple(a.shape)!=shape:raise ValueError('Actual array shape')
    raw=a.tobytes(order='C')
    if len(raw)%8:raise ValueError('Whole words')
    out=[]
    for j in range(0,len(raw),8):
        b=raw[j:j+8]
        if (int.from_bytes(b,'little')>>52)&2047==2047:raise ValueError('Finite endpoint words')
        out.append({'$f64':b.hex()})
    return out
def _record_receipts(record):
    if record.get('failed') is not False:raise ValueError('Completed original recording phase required')
    rows=record['rows']
    for x in rows:
        if not all(x.get(k) is True for k in ('reservation_accepted','request_retained','operator_entered','returned','return_retained')):raise ValueError('No incomplete named operation')
        receipt(x['request_receipt']);receipt(x['return_receipt'])
    hard=[x for x in rows if x['label']=='modal.actual_hard_reward']
    if len(hard)!=48:raise ValueError('Exactly this fresh two-row hard phase, not an accumulated other phase')
    return hard
def capture_n2(*,base,actuator,rows,closed,release_return,score_rows,objective_rows,price_policy,source_binding,recorder,directory):
    """Create an all-output capsule from exact live objects; no new generation.
    source_binding contains only already-existing pre-run source/request/freeze
    identities. Future archive/readback identities live in a separate post-run
    origin admission, avoiding a hash cycle. It does not grant authority.
    """
    mods=modules();table=mods['modal_finite_table'];objective=mods['modal_finite_objective'];critic=mods['visible_modal_critic']
    table.verify_closed(rows,closed)
    base.validate();actuator.validate()
    for row in rows:
        if row['metadata']['base_identity']!=base.identity or row['metadata']['actuator_identity']!=actuator.identity:raise ValueError('Actual shared owner identities')
        mods['modal_execution'].validate(base,actuator,row['packet'],row['root'])
    if len(score_rows)!=2 or len(objective_rows)!=2:raise ValueError('Fixed N2')
    if release_return['generation_identity']!=closed['identity']:raise ValueError('This exact post-generation release')
    released=release_return['returned'];receipt(release_return['target_return_receipt'])
    if tuple(released['observation_identities'])!=tuple(r['metadata']['packet_identity'] for r in rows):raise ValueError('Same released cohort')
    if source_binding['profile']!=PROFILE or source_binding['exposure_stage']!='development_exposed':raise ValueError('Explicit new exposed-development profile')
    if source_binding['cohort_identity']!=closed['value']['cohort_identity']:raise ValueError('Actual cohort admission')
    expected={'profile','exposure_stage','cohort_identity','producer_source_manifest_sha256','producer_request_sha256','target_manifest_sha256','pre_target_freeze_sha256'}
    if set(source_binding)!=expected:raise ValueError('Pre-existing source bindings only; no future archive/readback hash')
    for k in expected-{'profile','exposure_stage'}:sha(source_binding[k])
    if source_binding['target_manifest_sha256']!=released['target_manifest_sha256']:raise ValueError('Actual target source')
    record=recorder.record();hard_calls=_record_receipts(record)
    target_calls=[x for x in record['rows'] if x['label']=='modal.target_release']
    if len(target_calls)!=1 or target_calls[0]['return_receipt']!=release_return['target_return_receipt']:raise ValueError('Exact original target-call request and return')
    target_request=receipt(target_calls[0]['request_receipt'])
    native_calls=[x for x in record['rows'] if x['label']=='modal.native_C0_record']
    policy_calls=[x for x in record['rows'] if x['label']=='modal.visible_policy']
    critic_calls=[x for x in record['rows'] if x['label']=='modal.visible_critic']
    if (len(native_calls),len(policy_calls),len(critic_calls))!=(8,2,2):raise ValueError('Actual fresh8 C0 and2 target-free policy/critic returns')
    store=Files(directory);saved_rows=[]
    try:
        for i,(row,scores,obj) in enumerate(zip(rows,score_rows,objective_rows)):
            if scores['row_identity']!=row['identity'] or obj['row_identity']!=row['identity']:raise ValueError('Actual row join')
            if scores['target_law_identity']!=released['target_law_identity']:raise ValueError('Common target law')
            if set(scores['scores'])!=set(KEYS):raise ValueError('All24 exact hard returns')
            if tuple(row['policy_return']['allowed'])!=(True,)*5:raise ValueError('This first endpoint profile fixes all5 actions')
            critic.validate_return(row['critic_return']);critic.validate_policy(row['policy_return'],row['critic_return']['identity'])
            if row['policy_return']['inverse_temperature']!=4.0:raise ValueError('Frozen eta4 routing')
            fid=objective.fee_identity(obj['fees'])
            if fid!=obj['fee_identity'] or obj['stop_mask']!=15:raise ValueError('Original fee/Stop15 binding')
            fee_record=mods['mm4_fees'].record(row['packet'],obj['fees'],price_policy)
            state=b''.join(a.tobytes(order='C') for a in row['root'].state.arrays())
            if len(state)!=400*8:raise ValueError('Complete actual root400')
            state_file=store.put('data/row%02d/root_state.f64le'%i,state,'root400')
            entries=[]
            for j,key in enumerate(KEYS):
                frame=row['frames'][key];emission=row['emitted'][key];hard=scores['scores'][key]
                mods['modal_execution'].validate(base,actuator,row['packet'],frame)
                if set(hard)!={'per_modality','joint','objective','quality_is_exact_rational','soft_gradient_claimed'} or type(hard['joint']) is not Fraction:raise ValueError('Exact original hard-return schema')
                if hard['quality_is_exact_rational'] is not True or hard['soft_gradient_claimed'] is not False or hard['objective']!='mean(quality)/2+min(quality)/2':raise ValueError('Original exact hard return')
                qs=hard['per_modality']
                if type(qs) is not tuple or len(qs)!=4 or any(type(x) is not Fraction or not 0<=x<=1 for x in qs):raise ValueError('Four actual qualities')
                if hard['joint']!=(sum(qs,Fraction())/4+min(qs))/2:raise ValueError('Original joint score relation')
                payloads=[];outputs=[]
                for m in range(4):
                    raw=emission['emitted']['payloads'][m]
                    if type(raw) is not bytes or len(raw)>HARD_PAYLOAD_CAP:raise TypeError('Actual complete bounded emitted bytes')
                    payloads.append(store.put('data/row%02d/key%02d/m%d.payload'%(i,j,m),raw,'hard_payload'))
                    a=frame.output.rows[m];array_words(a,SHAPES[m])
                    b=a.tobytes(order='C')
                    if len(b)!=WORDS[m]*8:raise ValueError('Full original modal output shape')
                    f=store.put('data/row%02d/key%02d/m%d.output.f64le'%(i,j,m),b,'output_f64')
                    f['shape']=list(a.shape);outputs.append(f)
                c=hard_calls[24*i+j]
                entries.append({'key':list(key),'frame_identity':frame.identity,'output_identity':frame.output.identity,
                    'generation_return_receipt':receipt(emission['complete_return_receipt']),
                    'hard_call':{'id':c['id'],'request_receipt':receipt(c['request_receipt']),'return_receipt':receipt(c['return_receipt'])},
                    'hard_return':project(hard),'payloads':payloads,'output_words':outputs})
            actual=row['policy_return'];ct=row['critic_return']
            policy={'identity':actual['identity'],'critic_identity':ct['identity'],'owner_identity':ct['owner'].identity,
                'allowed':list(actual['allowed']),'log_words':array_words(actual['log_policy'],(5,)),
                'machine_probability_words':array_words(actual['policy'],(5,)),
                'inverse_temperature':word(actual['inverse_temperature']),
                'features':array_words(ct['features'],(1,22)),'raw':array_words(ct['raw'],(1,5)),
                'sigmoid':array_words(ct['sigmoid'],(1,5)),'values':array_words(ct['values'],(1,5)),
                'original_policy_call':{k:policy_calls[i][k] for k in ('id','request_receipt','return_receipt')},
                'original_critic_call':{k:critic_calls[i][k] for k in ('id','request_receipt','return_receipt')},
                'owner_weight':array_words(ct['owner'].weight,(22,5)),'owner_bias':array_words(ct['owner'].bias,(5,))}
            native=tuple(obj['native_records'])
            if len(native)!=4:raise ValueError('All4 actual node preference/law records')
            saved_rows.append({'row_identity':row['identity'],'observation_identity':row['metadata']['packet_identity'],
                'root_identity':row['root'].identity,'base_identity':row['metadata']['base_identity'],
                'actuator_identity':row['metadata']['actuator_identity'],'kernel_identity':row['metadata']['kernel_identity'],
                'root_state_file':state_file,'policy':policy,'fee_identity':fid,'fees':project(obj['fees']),'fee_record':project(fee_record),
                'native_records':project(native),'native_calls':[{k:x[k] for k in ('id','request_receipt','return_receipt')} for x in native_calls[4*i:4*i+4]],'hard_entries':entries})
        binding_capture={'source_binding':source_binding,'generation_identity':closed['identity'],'rows':saved_rows,
            'resource_ledger':project(record),'fee_policy':project(price_policy),'target_law_identity':released['target_law_identity']}
        capture_receipt=receipt(recorder.snapshot('endpoint.complete_word_binding',binding_capture))
        value={'schema':'ndu.digital-endpoint.capsule.v1','profile':PROFILE,
            'declaration':{'eta':4,'action_law':'exact_normalized_exp_of_saved_log_words','context_law':'exact_uniform_N2',
                'event_law':'exact_normalized_saved_positive_raw_weights','cubic_linear':'exact_1_plus_saved_rho',
                'fees':'original_exact_fractions_in_original_positions','H':'four_gross_path_CE_no_cash_deduction',
                'IEEE_equivalence':False,'generator_derivative':False},
            'source_binding':source_binding,
            'generation':{'identity':closed['identity'],'receipt':receipt(closed['receipt']),'value':project(closed['value'])},
            'release':{'generation_identity':release_return['generation_identity'],'binding_identity':release_return['binding_identity'],
                'stage':release_return['stage'],'target_manifest_sha256':released['target_manifest_sha256'],
                'target_law_identity':released['target_law_identity'],'request_receipt':target_request,'receipt':receipt(release_return['target_return_receipt'])},
            'fee_policy':project(price_policy),'resource_ledger':project(record),'rows':saved_rows,'files':list(store.files),'capture_receipt':capture_receipt}
        raw=encoded(value)
        if len(raw)>META_CAP:raise ValueError('Complete bounded capsule metadata')
        return {'capsule':store.put('CAPSULE.json',raw,'capsule'),'bytes_total':store.total,'files':len(store.files),
            'actual_target_reads_by_bridge':0,'new_model_codec_native_calls':0,'fee_metadata_revalidations':2,'root_runtime_admission_required':True}
    except BaseException as error:
        try:recorder.snapshot('endpoint.capture_failed_prefix',{'type':type(error).__name__,'message':str(error),'files':tuple(store.files),'bytes':store.total})
        except BaseException as secondary:error.add_note('Endpoint prefix retention failed: '+repr(secondary))
        raise
