"""Read existing ACT output words; no model operator, fitting or selection."""
import time
ENTRY_WALL = time.monotonic()
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import resource
import signal
import struct
import sys
import traceback


COUNTS = {'stored_rows':0,'finite_F32_words_decoded':0,'margin_dyadic_subtractions':0,
          'fixed_v8_RAW_rule_rows':0,'fixed_v8_exact_predicates':0,
          'neural_forward_calls':0,'neural_backward_calls':0,'parameter_edits':0,
          'new_target_generation':0,'threshold_or_scale_searches':0,
          'Z_H_tensor_arithmetic':0,'fresh_rows':0,'new_softmax_or_exp_calls':0}


def need(condition,reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for k,v in pairs:
        need(k not in result,'duplicate JSON key')
        result[k] = v
    return result


def read(raw):
    return json.loads(raw,object_pairs_hook=unique)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = path.read_bytes()
    return {'bytes':len(raw),'sha256':sha(raw)}


def write(path,value):
    raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as handle:
        handle.write(raw)
    need(path.read_bytes()==raw,'complete output readback')


def guard():
    need(time.process_time()<=2.5 and time.monotonic()-ENTRY_WALL<=9.5,'fixed diagnostic guard')


def units(word):
    exponent=(word>>23)&255;fraction=word&((1<<23)-1)
    need(exponent!=255,'finite F32 stored logit')
    n=fraction if exponent==0 else ((1<<23)|fraction)<<(exponent-1)
    return -n if word>>31 else n


def pair(raw):
    need(len(raw)==8,'one two-logit row')
    COUNTS['finite_F32_words_decoded'] += 2
    return tuple(units(word) for word in struct.unpack('<2I',raw))


def rational(value):
    value=Fraction(value)
    return {'numerator_hex':hex(value.numerator),'denominator_hex':hex(value.denominator),
            'display':float(value)}


def dyadic(n):
    return rational(Fraction(n,1<<149))


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def v8_source_rule(raw,plan,parent,old_rows,all_rows):
    candidate=read(raw['CURRENT_CANDIDATE_PRIVATE.json'])
    identity=sha(canonical({k:v for k,v in candidate.items() if k!='candidate_id'}))
    need(identity==candidate['candidate_id']==plan['current_candidate_id'],'original complete candidate identity')
    need(candidate['adapter_sha256']==plan['current_adapter_sha256'],'original current adapter identity')
    need(sha(raw['CURRENT_ADAPTER.safetensors'])==candidate['adapter_sha256'],'complete existing adapter bytes')
    need(candidate['objective']['schema']=='heptatrader.laya-resident-objective.v8','actual objective v8')
    need(candidate['action_output_profile']=='FROZEN_TRAIN_ONLY_ACTION_TEMPERATURE_V2','actual research output rule')
    need(candidate['action_input_profile']==candidate['price_input_profile']=='LEGACY_RAW_CAUSAL_QUOTES_V1','RAW-only interpretation')
    calibration=candidate['action_training_profile']
    need(sha(canonical({k:v for k,v in calibration.items() if k!='profile_id'}))==calibration['profile_id']==plan['action_training_profile_id'],'complete frozen training profile')
    need(calibration['action_optimizer_admitted'] is True and calibration['action_head_trade_permission'] is False and calibration['model_promotion'] is False,'admitted research-only scope')
    need(calibration['labels']=={'ACT_correct':20,'ESCALATE_wrong':20} and calibration['training_rows']==40,'actual independent closed TRAIN population')
    T=Fraction(calibration['action_temperature_training_only'])
    need(T==Fraction(int(plan['frozen_temperature']['numerator_hex'],16),int(plan['frozen_temperature']['denominator_hex'],16)) and 1<=T<=1000000,'exact pre-existing temperature')
    need(parent['input_pins']['current_adapter.safetensors']['sha256']==candidate['adapter_sha256'],'explicit output same adapter')
    capture=read(raw['QUALIFIED_CAPTURE_RESULT_PRIVATE.json'])
    capture_identity=read(raw['ROOT_CAPTURE_INPUT_OUTPUT_IDENTITY.json'])
    need(capture_identity['status']=='PASS_COMPLETE_CLOUD_CAPTURE_MEMBER_AND_INPUT_IDENTITY' and capture_identity['original_provider_kernel_id']==149151638 and capture_identity['original_provider_version']==1,'existing original capture identity receipt')
    need(capture['status']=='CAPTURED' and capture['rows']==42 and capture['input_identities']['current_adapter.safetensors']==parent['input_pins']['current_adapter.safetensors'],'qualified historical capture same adapter')
    need(capture['ordered_original_row_ids']==[r['row_id'] for r in old_rows[:42]],'qualified same original ordered rows')
    need(capture['outputs']['CURRENT_ACT2.f32le']=={'bytes':len(raw['QUALIFIED_CURRENT_ACT2.f32le']),'sha256':sha(raw['QUALIFIED_CURRENT_ACT2.f32le'])},'qualified raw words')
    need(capture['torch_version']=='2.11.0+cpu' and capture['torch_git_version']=='70d99e998b4955e0049d13a98d77ae1b14db1f45','historical named profile')
    # For n>=4, (n!)^-1 <= (4!)^-1 5^(-(n-4)), strictly for n>=6.
    # Thus e < 8/3 + 5/96 = 87/32 < 11/4; (11/4)^3 < 25.
    need(Fraction(8,3)+Fraction(5,96)==Fraction(87,32)<Fraction(11,4),'rational upper bound on e')
    need(Fraction(11,4)**3<25,'rational log(5)>3/2 certificate')
    rows=[];groups={}
    profiles=[('EXPLICIT_NUMPY_RAW',[r['current_margin'] for r in all_rows[:42]])]
    qualified=[]
    for i in range(42):
        u=pair(raw['QUALIFIED_CURRENT_ACT2.f32le'][i*8:(i+1)*8]);qualified.append(u[0]-u[1])
        COUNTS['margin_dyadic_subtractions']+=1
    profiles.append(('QUALIFIED_TORCH_RAW',qualified))
    for name,margins in profiles:
        group=[]
        for i,m in enumerate(margins):
            mf=Fraction(m,1<<149)
            sufficient_below=2*mf<3*T;inside_ood=abs(mf)<10*T
            COUNTS['fixed_v8_RAW_rule_rows']+=1;COUNTS['fixed_v8_exact_predicates']+=2
            item={'profile':name,'index':i,'row_id':old_rows[i]['row_id'],
                'margin':dyadic(m),'twice_margin_less_than_three_T':sufficient_below,
                'absolute_margin_strictly_below_ten_T':inside_ood,
                'gap_to_sufficient_ceiling':rational(Fraction(3,2)*T-mf),
                'gap_to_OOD_boundary':rational(10*T-abs(mf)),
                'ideal_source_rule_ESCALATE_proved':sufficient_below and inside_ood,
                'backend_softmax_replayed':False}
            rows.append(item);group.append(item)
        groups[name]={'rows':42,'fixed_T':rational(T),
            'all_below_sufficient_ceiling':all(r['twice_margin_less_than_three_T'] for r in group),
            'all_inside_OOD_boundary':all(r['absolute_margin_strictly_below_ten_T'] for r in group),
            'ideal_source_rule_ESCALATE_proved_count':sum(r['ideal_source_rule_ESCALATE_proved'] for r in group),
            'minimum_gap_to_sufficient_ceiling':rational(min(Fraction(3,2)*T-Fraction(m,1<<149) for m in margins)),
            'minimum_gap_to_OOD_boundary':rational(min(10*T-abs(Fraction(m,1<<149)) for m in margins))}
    return {'schema':'hepta.act.v8-fixed-ideal-rule-bridge.v1','candidate_id':identity,
        'adapter_sha256':candidate['adapter_sha256'],'action_training_profile_id':calibration['profile_id'],
        'fixed_temperature':rational(T),'profiles':groups,
        'finite_words_only':True,'threshold_fitted':False,
        'exact_rule':'Ideal sigmoid(m/T)<5/6 is proved by 2m<3T and log(5)>3/2; |m|<10T excludes source OOD branch.',
        'limitations':'Exact predicate on previously stored logits, not Torch softmax execution or its backend-error proof; research recommendation, not trading behavior; current-RAW correctness diagnostic target is not frozen-parent training target.'},rows


def aggregate(rows):
    output={'rows':len(rows)}
    for name in ('base_margin','adapter_outer_margin','current_margin','final_add_residual','current_minus_base'):
        values=[r[name] for r in rows]
        output[name]={'minimum':dyadic(min(values)),'maximum':dyadic(max(values)),
            'mean':rational(Fraction(sum(values),len(values)*(1<<149))),
            'positive':sum(v>0 for v in values),'negative':sum(v<0 for v in values),
            'zero':sum(v==0 for v in values)}
    ratios=[Fraction(abs(r['adapter_outer_margin']),abs(r['base_margin'])) for r in rows if r['base_margin']]
    output['absolute_adapter_over_base_margin']={'base_zero_rows':sum(r['base_margin']==0 for r in rows),
        'minimum':rational(min(ratios)) if ratios else None,
        'maximum':rational(max(ratios)) if ratios else None,
        'mean':rational(sum(ratios,Fraction())/len(ratios)) if ratios else None}
    output['base_to_current_action_table']={str(a)+'->'+str(b):sum(r['base_action']==a and r['current_action']==b for r in rows)
        for a in (0,1) for b in (0,1)}
    output['correctness_cross_table']={
        'base':{str(correct)+'/'+str(action):sum(r['RAW_answer_correct'] is correct and r['base_action']==action for r in rows)
                for correct in (False,True) for action in (0,1)},
        'current':{str(correct)+'/'+str(action):sum(r['RAW_answer_correct'] is correct and r['current_action']==action for r in rows)
                for correct in (False,True) for action in (0,1)}}
    output['all_exact_margin_identities'] = all(r['current_margin']==r['base_margin']+r['adapter_outer_margin']+r['final_add_residual'] for r in rows)
    output['current_proxy_total_cost']=rational(Fraction(sum(1 if r['current_action'] else (0 if r['RAW_answer_correct'] else 6) for r in rows),2))
    return output


def run(root,out,plan,protocol_raw):
    need(plan['status']=='FROZEN_AFTER_PARENT_REVIEW' and plan['scientific_executions_started']==0,'fixed approved summary')
    for name,identity in plan['source_pins'].items():
        need(pin(root/name)==identity,'source pin:'+name)
    raw={}
    for name,identity in plan['inputs'].items():
        path=Path(identity['path']);expected={k:identity[k] for k in ('bytes','sha256')}
        need(pin(path)==expected,'existing input pin:'+name)
        raw[name]=path.read_bytes()
    parent=read(raw['RESULT.json']);owner=read(raw['EXTERNAL_COST.json'])
    parent_plan=read(raw['PROTOCOL_PARENT_FROZEN.json'])
    need(parent['status']=='COMPLETE_210_EXPLICIT_PROFILE_DIAGNOSTIC' and parent['control_gate_passed'] is True,'completed qualified parent diagnostic')
    need(owner['status']=='COMPLETE_WITHIN_BUDGET' and all(owner['checks'].values()),'whole completed parent owner')
    need(owner['result']=={'bytes':len(raw['RESULT.json']),'sha256':sha(raw['RESULT.json'])},'parent result owner binding')
    need(parent['protocol_sha256']==sha(raw['PROTOCOL_PARENT_FROZEN.json'])==owner['protocol_sha256'],'parent protocol identity')
    need(parent_plan['variants']==plan['variants'] and parent['counts']['ACT_rows_completed']==210,'complete five fixed variants')
    targets=read(raw['TARGET_AUTHORITY_PRIVATE.json'])
    need(len(targets['correctness'])==42 and all(type(v) is bool for v in targets['correctness']),'original42 Boolean correctness')
    need(sha(bytes(targets['correctness']))==targets['correctness_bits_sha256'],'existing target bytes')
    need({k:v for k,v in targets.items() if k!='correctness'}==parent['target_authority'],'existing target meaning')
    old_rows=[read(line) for line in raw['ROWS_PRIVATE.jsonl'].splitlines() if line]
    need([(r['variant'],r['index']) for r in old_rows]==[(n,i) for n in plan['variants'] for i in range(42)],'all210 pre-existing row order')
    for variant in plan['variants']:
        for suffix,identity in parent['outputs'][variant].items():
            data=raw[variant+'.'+suffix]
            need({'bytes':len(data),'sha256':sha(data)}==identity,'complete stored intermediate hash')
    for key,authority in [('TARGET_AUTHORITY_PRIVATE.json','target_authority_file'),('PROGRAM_COMMIT.json','program_commit'),('ROWS_PRIVATE.jsonl','all_row_records')]:
        need({'bytes':len(raw[key]),'sha256':sha(raw[key])}==parent[authority],'complete parent named evidence:'+key)
    program=read(raw['PROGRAM_COMMIT.json']);need(program['protocol_sha256']==parent['protocol_sha256'] and program['new_head_outputs_read_before_commit']==0,'original pre-output commitment')
    manifest=read(raw['SCIENTIFIC_OUTPUT_MANIFEST.json'])
    for key in ['RESULT.json','TARGET_AUTHORITY_PRIVATE.json','PROGRAM_COMMIT.json','ROWS_PRIVATE.jsonl']+[n+'.'+s for n in plan['variants'] for s in parent['outputs'][n]]:
        need(manifest[key]=={'bytes':len(raw[key]),'sha256':sha(raw[key])},'complete parent scientific manifest:'+key)
    # Z/H and INNER are hashed for provenance only. No layer dot product or
    # activation is recomputed. Exact arithmetic below uses only stored readouts.
    all_rows=[];public={}
    for offset,variant in enumerate(plan['variants']):
        rows=[]
        for index in range(42):
            guard();prior=old_rows[offset*42+index]
            buffers=[raw[variant+'.'+name][index*8:(index+1)*8]
                     for name in ('BASE_ACT2.f32le','OUTER2.f32le','CURRENT_ACT2.f32le')]
            base,outer,current=[pair(b) for b in buffers]
            b=base[0]-base[1];a=outer[0]-outer[1];m=current[0]-current[1]
            e=m-b-a;change=m-b
            COUNTS['margin_dyadic_subtractions'] += 6
            base_action=0 if b>=0 else 1;current_action=0 if m>=0 else 1
            need(current_action==prior['action'] and list(struct.unpack('<2f',buffers[2]))==prior['current_logits'],'stored action and original row logits')
            need(prior['current_RAW_answer_correct'] is targets['correctness'][index],'fixed current-RAW correctness authority')
            for suffix,data in zip(('BASE_ACT2.f32le','OUTER2.f32le','CURRENT_ACT2.f32le'),buffers):
                need(prior['output_sha256'][suffix]==sha(data),'original complete per-row word commitment')
            item={'variant':variant,'index':index,'row_id':prior['row_id'],
                'RAW_answer_correct':targets['correctness'][index],
                'base_margin':b,'adapter_outer_margin':a,'current_margin':m,
                'final_add_residual':e,'current_minus_base':change,
                'base_action':base_action,'current_action':current_action}
            rows.append(item);all_rows.append(item);COUNTS['stored_rows']+=1
        public[variant]={group:aggregate(rows[start:stop]) for group,start,stop in
                        [('TRAIN',0,32),('OLD_HISTORICAL',32,42),('ALL_SEEN',0,42)]}
    rule,rule_rows=v8_source_rule(raw,plan,parent,old_rows,all_rows)
    need(COUNTS==plan['expected_counts'],'all fixed stored-word arithmetic counted')
    private=[]
    for row in all_rows:
        private.append({k:(dyadic(v) if k in {'base_margin','adapter_outer_margin','current_margin','final_add_residual','current_minus_base'} else v) for k,v in row.items()})
    write(out/'ALL210_MARGIN_ROWS_PRIVATE.json',private)
    write(out/'V8_RAW_RULE_ROWS_PRIVATE.json',rule_rows)
    for name,identity in plan['inputs'].items():
        need(pin(Path(identity['path']))=={k:identity[k] for k in ('bytes','sha256')},'original input remains unchanged')
    for name,identity in plan['source_pins'].items():
        need(pin(root/name)==identity,'source remains unchanged')
    guard()
    result={'schema':'hepta.act.stored-margin-mechanism.v1','status':'COMPLETE_STORED_WORD_DESCRIPTION',
        'protocol_sha256':sha(protocol_raw),'source':pin(Path(__file__)),
        'parent_result':{'bytes':len(raw['RESULT.json']),'sha256':sha(raw['RESULT.json'])},
        'parent_owner':{'bytes':len(raw['EXTERNAL_COST.json']),'sha256':sha(raw['EXTERNAL_COST.json'])},
        'counts':dict(COUNTS),'aggregate':public,'all210_private_rows':pin(out/'ALL210_MARGIN_ROWS_PRIVATE.json'),
        'v8_ideal_source_rule':rule,'v8_raw_private_rows':pin(out/'V8_RAW_RULE_ROWS_PRIVATE.json'),
        'scope':'Exact branch-margin decomposition of existing outputs. Not coefficient intervention, new forward, training-label validation, threshold fit, NDU or deployment.',
        'source_training_audit_is_separate':True,'all_rows_previously_consumed':True,
        'whole_child_CPU_before_result':time.process_time(),'wall_since_entry_before_result':time.monotonic()-ENTRY_WALL,
        'production_eligible':False}
    write(out/'RESULT.json',result)
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--protocol-sha256',required=True)
    args=parser.parse_args();p=Path(args.protocol);raw=p.read_bytes();need(sha(raw)==args.protocol_sha256,'protocol SHA')
    plan=read(raw);need(sys.flags.optimize==0,'ordinary Python, explicit guards')
    out=Path(plan['output']);out.mkdir(parents=True,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(3,4))
    def timeout(signum,frame):raise TimeoutError('11wall emergency guard')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(11)
    result=None;code=1
    try:
        result=run(p.parent,out,plan,raw);code=0
    except BaseException as error:
        write(out/'FAILURE.json',{'type':type(error).__name__,'message':str(error),
            'counts':dict(COUNTS),'traceback':traceback.format_exc(),'retry':False})
        traceback.print_exc()
    finally:
        signal.alarm(0)
        write(out/'CHILD_COMPLETE_COST.json',{'status':result['status'] if result else 'FAILED_RETAINED',
            'counts':dict(COUNTS),'source':pin(Path(__file__)),'protocol_sha256':sha(raw),
            'result':pin(out/'RESULT.json') if (out/'RESULT.json').is_file() else None,
            'whole_child_CPU_before_receipt':time.process_time(),'wall_since_entry_before_receipt':time.monotonic()-ENTRY_WALL,
            'complete_cost_authority':'External waited child includes final receipt/print/exit.'})
    print(json.dumps({'status':result['status'] if result else 'FAILED_RETAINED','counts':COUNTS},sort_keys=True))
    return code


if __name__=='__main__':
    sys.exit(main())
