"""Independent capsule bytes/receipt reader; no model, codec or targets.
Original normal+typed provenance is separately root-admitted, never fabricated.
"""
from fractions import Fraction
import json
from pathlib import Path
from de_contract import *
SOURCE_FIELDS={'profile','exposure_stage','cohort_identity','producer_source_manifest_sha256',
 'producer_request_sha256','target_manifest_sha256','pre_target_freeze_sha256'}
RESOURCE_KEYS=('input','initial','readout','head4','actor','kernel','q_step','actuator',
 'scalar_multiply','scalar_add','tanh','sigmoid','critic','routing_policy','serialize','decode','visible_check','compose')
DECLARATION={'eta':4,'action_law':'exact_normalized_exp_of_saved_log_words','context_law':'exact_uniform_N2',
 'event_law':'exact_normalized_saved_positive_raw_weights','cubic_linear':'exact_1_plus_saved_rho',
 'fees':'original_exact_fractions_in_original_positions','H':'four_gross_path_CE_no_cash_deduction',
 'IEEE_equivalence':False,'generator_derivative':False}
def r(word):return Fraction(*word.ratio())
def fee_id(fees):
    required={'static_total','terminal','current','dynamic_root','critic','resource_policy_sha256','old_fee_record_sha256','hardware_time_calibrated'}
    if set(fees)!=required:raise ValueError('Original complete fee fields')
    for k,n in (('static_total',16),('terminal',4),('current',4)):
        if type(fees[k]) is not tuple or len(fees[k])!=n:raise ValueError('Exact fee alternatives')
    for x in (*fees['static_total'],*fees['terminal'],*fees['current'],fees['dynamic_root'],fees['critic']):
        if type(x) is not Fraction or not 0<=x<=1:raise ValueError('Exact original fee domain')
    if fees['static_total'][15]+fees['critic']>Fraction(1,4):raise ValueError('Stop fee bound')
    if any(fees['terminal'][m]+fees['current'][m]+fees['dynamic_root']+fees['critic']>Fraction(1,4) for m in range(4)):raise ValueError('Full path fee bound')
    sha(fees['resource_policy_sha256']);sha(fees['old_fee_record_sha256'])
    if fees['hardware_time_calibrated'] is not False:raise ValueError('Original normative price scope')
    plain={k:([str(x) for x in v] if type(v) is tuple else str(v) if type(v) is Fraction else v) for k,v in fees.items()}
    return digest(json.dumps(plain,sort_keys=True,separators=(',',':')).encode())
def fixed_fee_rule(policy,row):
    if set(policy)!={'value','identity','extra','emit','refine'}:raise ValueError('Full original price policy')
    value=policy['value']
    if digest(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode())!=sha(policy['identity']):raise ValueError('Exact preregistered price-policy identity')
    fixed={'schema':'ndu.modal4.fixed-fee-policy.v1','price_nominal':'1/2000',
        'static_base_units':6,'dynamic_base_units':7,'emit_units':9,'refine_units':18,
        'new_whole_modal_units':(1,1,1,1),'new_critic_units':1,'setup':'1/1024','copy_price':'1/16777216',
        'hardware_time_calibrated':False,'old_preference_map_or_prices_changed':False,
        'deployment_sampling_implemented':False,'path_allowance_is_upper_bound_not_mandatory_spending':True,
        'offline_all_subsets_and_signed_branches_paid_in_actual_work_ledger':True}
    if any(value.get(k)!=v for k,v in fixed.items()):raise ValueError('Frozen source normative fee convention')
    for key,field in (('extra','extra_root_exact'),('emit','emit_actual_fraction'),('refine','refine_actual_fraction')):
        x=policy[key]
        if type(x) is not Fraction or not 0<=x<=Fraction(1,16) or str(x)!=value[field]:raise ValueError('Original exact fee constant')
    rec=row['fee_record'];fees=row['fees'];visible=rec['visible_count']
    if type(visible) is not int or not 0<=visible<=31424 or rec['fees']!=fees or rec['fee_identity']!=row['fee_identity']:raise ValueError('Actual visible-copy count and full fee record')
    if fees['resource_policy_sha256']!=policy['identity'] or fees['old_fee_record_sha256']!=sha(value['old_fee_source_sha256']):raise ValueError('Original fixed fee source')
    p=Fraction(1,2000);common=Fraction(1,1024)+Fraction(visible,1<<24)+policy['extra']
    expected={'static_total':tuple(6*p+policy['emit']+common+p*mask.bit_count() for mask in range(16)),
        'terminal':(policy['emit']+p,)*4,'current':(policy['refine'],)*4,
        'dynamic_root':11*p+common,'critic':p,'resource_policy_sha256':policy['identity'],
        'old_fee_record_sha256':value['old_fee_source_sha256'],'hardware_time_calibrated':False}
    if fees!=expected:raise ValueError('Full static/terminal/current/root/critic tariff arithmetic')
def pin_reference(ref,files,kind):
    if ref['path'] not in files:raise ValueError('Undeclared original file')
    target=files[ref['path']]
    if any(ref[k]!=target[k] for k in ('path','bytes','sha256','kind')) or target['kind']!=kind:raise ValueError('Exact output file binding')
def verified(rec,index):
    item=receipt(rec)
    if index.get(item['sequence'])!=item['sha256']:raise ValueError('Missing complete independent typed-record join')
    return item['sequence']
def origin_admission(root,pin,capsule,capsule_raw):
    original=read_exact(root,pin,cap=META_CAP,materialize=True);a=json_document(original)
    fields={'schema','profile','source_binding','capsule_sha256','capture_receipt','verified_receipts','original_files','producer_normal_id','reader_normal_id','reader_source_manifest_sha256','generation_archive','root_approved_scope'}
    if set(a)!=fields or a['schema']!='ndu.digital-endpoint.root-origin-admission.v1' or a['profile']!=PROFILE:raise ValueError('Pinned root origin admission')
    if a['source_binding']!=capsule['source_binding'] or a['capsule_sha256']!=digest(capsule_raw) or a['capture_receipt']!=capsule['capture_receipt']:raise ValueError('Same exact producer/readback/capsule')
    if a['root_approved_scope']!='actual_complete_N2_generation_hard_returns_and_typed_receipt_joins':raise ValueError('Complete origin scope required')
    if not all(type(a[k]) is str and a[k] for k in ('producer_normal_id','reader_normal_id')):raise ValueError('Actual normal IDs; template null rejected')
    sha(a['reader_source_manifest_sha256'])
    roles={'producer_request','producer_start','producer_status','producer_logs','producer_receipt','reader_request','reader_start','reader_status','reader_logs','reader_result','owner_capture','native_capture','pre_target_freeze'}
    if set(a['original_files'])!=roles:raise ValueError('Complete original control/result locators')
    for role,p in a['original_files'].items():read_exact(root,p,cap=FILE_CAP)
    for role,k in (('producer_request','producer_request_sha256'),('pre_target_freeze','pre_target_freeze_sha256')):
        if a['original_files'][role]['sha256']!=a['source_binding'][k]:raise ValueError('Exact pre-existing original source evidence')
    archive=a['generation_archive']
    if set(archive)!={'path','bytes','sha256','members'} or type(archive['path']) is not str or not archive['path'] or type(archive['bytes']) is not int or archive['bytes']<1 or type(archive['members']) is not int or archive['members']<1:raise ValueError('Prior complete generation archive identity')
    sha(archive['sha256'])
    values=a['verified_receipts']
    if type(values) is not list or len(values)>16384:raise ValueError('Bounded actual typed index')
    index={}
    for x in values:
        if set(x)!={'sequence','sha256'} or type(x['sequence']) is not int or x['sequence']<1 or x['sequence'] in index:raise ValueError('Unique original sequence')
        index[x['sequence']]=sha(x['sha256'])
    return a,index
def read_capsule(*,root,capsule_pin,admission_root,admission_pin):
    raw=read_exact(root,capsule_pin,cap=META_CAP,materialize=True);capsule=json_document(raw)
    if set(capsule)!=set(ROOT_KEYS) or capsule['schema']!='ndu.digital-endpoint.capsule.v1' or capsule['profile']!=PROFILE or capsule['declaration']!=DECLARATION:raise ValueError('Fixed new endpoint definition')
    source=capsule['source_binding']
    if set(source)!=SOURCE_FIELDS or source['profile']!=PROFILE or source['exposure_stage']!='development_exposed':raise ValueError('Explicit new exposed-development source profile')
    for k in SOURCE_FIELDS-{'profile','exposure_stage'}:sha(source[k])
    origin,index=origin_admission(admission_root,admission_pin,capsule,raw)
    generation=capsule['generation'];release=capsule['release']
    if generation['identity']!=release['generation_identity'] or release['target_manifest_sha256']!=source['target_manifest_sha256'] or release['stage']!='training':raise ValueError('Same released generation')
    sha(generation['identity']);sha(release['binding_identity']);sha(release['target_law_identity'])
    gseq=verified(generation['receipt'],index);trequest=verified(release['request_receipt'],index)
    tseq=verified(release['receipt'],index);cseq=verified(capsule['capture_receipt'],index)
    if not gseq<trequest<tseq<cseq:raise ValueError('Seal before target request before return before capture')
    allfiles=capsule['files']
    if type(allfiles) is not list or len(allfiles)!=386 or sum(x['bytes'] for x in allfiles)>CAPSULE_CAP:raise ValueError('192 payload+192 output+2 state files')
    fmap={}
    for info in allfiles:
        if set(info)!={'path','bytes','sha256','kind'} or info['path'] in fmap:raise ValueError('Unique complete file inventory')
        read_exact(root,info);fmap[info['path']]=info
    actual=set()
    for p in Path(root).rglob('*'):
        if p.is_symlink():raise ValueError('No capsule symlink')
        if p.is_file():actual.add(p.relative_to(root).as_posix())
    if actual!=set(fmap)|{capsule_pin['path']}:raise ValueError('Exact capsule namespace')
    rows=restore(capsule['rows']);ledger=restore(capsule['resource_ledger']);price_policy=restore(capsule['fee_policy'])
    gv=restore(generation['value'])
    if digest(json.dumps(gv,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode())!=generation['identity'] or gv['cohort_identity']!=source['cohort_identity'] or (gv['bundles'],gv['payloads'],gv['target_reader_called'])!=(48,192,False):raise ValueError('Original full generation seal value')
    if type(gv['rows']) is not tuple or len(gv['rows'])!=2:raise ValueError('Both original sealed generation rows')
    if type(rows) is not list or len(rows)!=2 or rows[0]['observation_identity']==rows[1]['observation_identity']:raise ValueError('Fixed distinct N2')
    if ledger['failed'] is not False or len(ledger['rows'])>4096 or ledger['reserved']!=ledger['returned_work']:raise ValueError('Complete actual work ledger')
    if set(ledger)!= {'limits','reserved','returned_work','rows','failed','hardware_time_calibrated','target_release_authorized'} or ledger['hardware_time_calibrated'] is not False or ledger['target_release_authorized'] is not False:raise ValueError('Actual work counts are not authority or calibrated cash')
    for key in ('limits','reserved','returned_work'):
        if set(ledger[key])!=set(RESOURCE_KEYS) or any(type(v) is not int or not 0<=v<=10**12 for v in ledger[key].values()):raise ValueError('Finite exact work dimensions')
    if any(ledger['reserved'][k]>ledger['limits'][k] for k in RESOURCE_KEYS):raise ValueError('Actual resource limits')
    total={k:0 for k in RESOURCE_KEYS}
    for n,x in enumerate(ledger['rows'],1):
        if x['id']!=n or not all(x.get(k) is True for k in ('reservation_accepted','request_retained','operator_entered','returned','return_retained')):raise ValueError('Complete named-call sequence')
        if not verified(x['request_receipt'],index)<verified(x['return_receipt'],index)<cseq:raise ValueError('Original call chronology before capture')
        if set(x['work'])!=set(RESOURCE_KEYS) or any(type(v) is not int or v<0 for v in x['work'].values()):raise ValueError('Actual reserved work vector')
        for k in RESOURCE_KEYS:total[k]+=x['work'][k]
    if total!=ledger['reserved']:raise ValueError('Complete summed actual work ledger')
    hard=[x for x in ledger['rows'] if x['label']=='modal.actual_hard_reward']
    targets=[x for x in ledger['rows'] if x['label']=='modal.target_release']
    if len(hard)!=48 or len(targets)!=1 or targets[0]['request_receipt']!=release['request_receipt'] or targets[0]['return_receipt']!=release['receipt']:raise ValueError('Actual48 hard and one release joins')
    native_calls=[x for x in ledger['rows'] if x['label']=='modal.native_C0_record']
    policy_calls=[x for x in ledger['rows'] if x['label']=='modal.visible_policy']
    critic_calls=[x for x in ledger['rows'] if x['label']=='modal.visible_critic']
    if (len(native_calls),len(policy_calls),len(critic_calls))!=(8,2,2):raise ValueError('Fresh actual preference/policy calls')
    used_files=[]
    for i,row in enumerate(rows):
        if set(row)!={'row_identity','observation_identity','root_identity','base_identity','actuator_identity','kernel_identity','root_state_file','policy','fee_identity','fees','fee_record','native_records','native_calls','hard_entries'}:raise ValueError('Fixed row schema')
        for k in ('row_identity','observation_identity','root_identity','base_identity','actuator_identity','kernel_identity','fee_identity'):sha(row[k])
        if row['fee_identity']!=fee_id(row['fees']):raise ValueError('Original fee identity')
        fixed_fee_rule(price_policy,row)
        sealed=gv['rows'][i];metadata=sealed['metadata']
        if sealed['row_identity']!=row['row_identity'] or digest(json.dumps(metadata,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode())!=row['row_identity'] or not verified(sealed['seal_receipt'],index)<gseq:raise ValueError('Complete row metadata and original seal')
        for mk,rk in (('packet_identity','observation_identity'),('base_identity','base_identity'),('actuator_identity','actuator_identity'),('kernel_identity','kernel_identity')):
            if metadata[mk]!=row[rk]:raise ValueError('Row source identity matches sealed generation')
        policy=row['policy']
        if metadata['critic_owner_identity']!=policy['owner_identity'] or metadata['critic_return_identity']!=policy['critic_identity'] or metadata['policy_identity']!=policy['identity']:raise ValueError('Actual target-free policy identity')
        for key,calls in (('original_policy_call',policy_calls),('original_critic_call',critic_calls)):
            expected={k:calls[i][k] for k in ('id','request_receipt','return_receipt')}
            if policy[key]!=expected or not verified(expected['request_receipt'],index)<verified(expected['return_receipt'],index)<gseq:raise ValueError('Actual policy/critic before output seal')
        if policy['allowed']!=[True]*5 or len(policy['log_words'])!=5 or r(policy['inverse_temperature'])!=4:raise ValueError('All5 actions and eta4')
        if any(not -16<=r(w)<=0 for w in policy['log_words']):raise ValueError('Retained log-word domain')
        if len(policy['machine_probability_words'])!=5 or any(not 0<r(w)<=1 for w in policy['machine_probability_words']):raise ValueError('Actual machine-policy metadata')
        if any(len(policy[k])!=n for k,n in (('features',22),('raw',5),('sigmoid',5),('values',5),('owner_weight',110),('owner_bias',5))):raise ValueError('Full original critic words')
        for k in ('identity','critic_identity','owner_identity'):sha(policy[k])
        pin_reference(row['root_state_file'],fmap,'root400');used_files.append(row['root_state_file']['path'])
        state=read_exact(root,row['root_state_file'],cap=3200,materialize=True)
        if len(state)!=3200:raise ValueError('Full400 state bytes')
        entries=row['hard_entries']
        if len(entries)!=24 or tuple(tuple(e['key']) for e in entries)!=KEYS:raise ValueError('All24 endpoints in fixed order')
        expected_payloads=tuple({'key':tuple(e['key']),'mode':m,'bytes':f['bytes'],'sha256':f['sha256']} for e in entries for m,f in enumerate(e['payloads']))
        if metadata['payloads']!=expected_payloads or metadata['frame_identities']!=tuple((tuple(e['key']),e['frame_identity']) for e in entries) or metadata['complete_return_receipts']!=tuple(e['generation_return_receipt'] for e in entries):raise ValueError('All actual hard bytes and frame/receipt identities in original generation seal')
        for j,e in enumerate(entries):
            sha(e['frame_identity']);sha(e['output_identity'])
            if verified(e['generation_return_receipt'],index)>=trequest:raise ValueError('Output before target request')
            call=e['hard_call'];expected=hard[24*i+j]
            if call['id']!=expected['id'] or call['request_receipt']!=expected['request_receipt'] or call['return_receipt']!=expected['return_receipt']:raise ValueError('Actual hard-call receipt binding')
            if not tseq<verified(call['request_receipt'],index)<verified(call['return_receipt'],index)<cseq:raise ValueError('Hard score chronology')
            if set(e)!={'key','frame_identity','output_identity','generation_return_receipt','hard_call','hard_return','payloads','output_words'}:raise ValueError('Complete endpoint schema')
            h=e['hard_return'];q=h['per_modality']
            if set(h)!={'per_modality','joint','objective','quality_is_exact_rational','soft_gradient_claimed'} or type(h['joint']) is not Fraction:raise ValueError('Exact original hard-return schema')
            if type(q) is not tuple or len(q)!=4 or any(type(x) is not Fraction or not 0<=x<=1 for x in q):raise ValueError('Four actual exact qualities')
            if h['joint']!=(sum(q,Fraction())/4+min(q))/2 or h['objective']!='mean(quality)/2+min(quality)/2' or h['quality_is_exact_rational'] is not True or h['soft_gradient_claimed'] is not False:raise ValueError('Original exact hard-return definition')
            if len(e['payloads'])!=4 or len(e['output_words'])!=4:raise ValueError('Complete four outputs')
            for m in range(4):
                if e['payloads'][m]['bytes']>HARD_PAYLOAD_CAP:raise ValueError('Original codec32768 payload cap')
                pin_reference(e['payloads'][m],fmap,'hard_payload');pin_reference(e['output_words'][m],fmap,'output_f64')
                used_files.extend((e['payloads'][m]['path'],e['output_words'][m]['path']))
                if e['output_words'][m]['bytes']!=8*WORDS[m] or e['output_words'][m]['shape']!=list(SHAPES[m]):raise ValueError('Full modal words')
        if type(row['native_records']) is not tuple or len(row['native_records'])!=4:raise ValueError('Actual4 preference/law records')
        common=None
        if len(row['native_calls'])!=4:raise ValueError('All actual C0 receipts')
        for m,native in enumerate(row['native_records']):
            expected={k:native_calls[4*i+m][k] for k in ('id','request_receipt','return_receipt')}
            if row['native_calls'][m]!=expected or not tseq<verified(expected['request_receipt'],index)<verified(expected['return_receipt'],index)<cseq:raise ValueError('Exact actual C0 source call')
            if native['profile']!='hepta.hcsn.modal4-native-c0.research.v1' or native['layout']!='HCSNQ001/F64/boundary8-active8x40-age8x8-escape8':raise ValueError('Original root-only full400 native profile')
            if len(native['full_state_words'])!=1 or len(native['full_state_words'][0])!=400 or b''.join(bytes.fromhex(w.le) for w in native['full_state_words'][0])!=state:raise ValueError('Actual saved400 state to C0 join')
            if len(native['features'])!=1 or len(native['features'][0])!=8 or len(native['scalar_steps'])!=1:raise ValueError('Full preference input')
            scalar=native['scalar_steps'][0];coeff=scalar['coefficients']
            if scalar['profile']!='hepta.hcsn.modal4-native-c0.research.v1':raise ValueError('Original scalar profile')
            if len(coeff)!=3 or not 0<=r(coeff[0])<=Fraction(1,4) or not 0<=r(coeff[1])<=Fraction(1,8) or not 0<=r(coeff[2])<=Fraction(1,4):raise ValueError('Bounded original preference words')
            if any((r(w)*(1<<192)).denominator!=1 for w in coeff):raise ValueError('192bit-grid point coefficients')
            if common is None:common=(native['features'],coeff)
            elif common!=(native['features'],coeff):raise ValueError('Same actual root and preference map')
            if any(not Fraction(1,16)<=r(w)<=Fraction(15,16) for w in (scalar['complement'],scalar['probability_plus'])):raise ValueError('Actual interior two-atom support')
            if len(scalar['increments'])!=2:raise ValueError('Both original increments')
            xm,xp=map(r,scalar['increments'])
            if not -4<=xm<xp<=4 or xp-xm<1:raise ValueError('Fixed increment separation')
            if len(native['current_fees'])!=1 or r(native['current_fees'][0])!=row['fees']['current'][m]:raise ValueError('Original actual current-fee word')
            sha(scalar['conditioning_digest'])
    if len(used_files)!=386 or len(set(used_files))!=386 or set(used_files)!=set(fmap):raise ValueError('Every declared original file used exactly once')
    for k in ('base_identity','actuator_identity','kernel_identity'):
        if rows[0][k]!=rows[1][k]:raise ValueError('Same actual candidate on both rows')
    for k in ('resource_policy_sha256','old_fee_record_sha256'):
        if rows[0]['fees'][k]!=rows[1]['fees'][k]:raise ValueError('Same fee rule; per-row charges may differ')
    return {'capsule':capsule,'rows':rows,'origin_admission':origin,'capsule_sha256':digest(raw),
        'files_verified':386,'payloads_verified':192,'hard_calls_verified':48,'new_target_reads':0,
        'provenance_scope':'root-pinned original complete normal+typed-reader admission; capsule bytes and listed receipt joins independently checked'}
