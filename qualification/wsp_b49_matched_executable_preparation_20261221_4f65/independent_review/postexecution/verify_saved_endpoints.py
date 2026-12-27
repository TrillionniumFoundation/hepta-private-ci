"""Independent stored-data review; no NumPy/Torch/solver/head imports or calls."""
from datetime import datetime
from fractions import Fraction as F
import hashlib,json,os,resource,struct,time,traceback
from pathlib import Path
from zoneinfo import ZoneInfo

HERE=Path(__file__).resolve().parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def obj(p):return json.loads(Path(p).read_bytes())
def encode(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def checked(item):
    b=Path(item['path']).read_bytes();assert pin(b)=={k:item[k] for k in ('bytes','sha256')};return b
def save(path,v):
    with Path(path).open('xb') as f:f.write(encode(v));f.flush();os.fsync(f.fileno())
def ieee_integer(word,ebits,fbits):
    exp=(word>>fbits)&((1<<ebits)-1);frac=word&((1<<fbits)-1)
    assert exp!=(1<<ebits)-1,'nonfinite IEEE word'
    n=frac if exp==0 else ((1<<fbits)|frac)<<(exp-1)
    return -n if word>>(ebits+fbits) else n
def f32(word):return ieee_integer(word,8,23)
def f64(word):return ieee_integer(word,11,52)
def words(b,bits):return list(struct.unpack('<'+('I' if bits==32 else 'Q')*(len(b)//(bits//8)),b))
def ints64(b):return [f64(w) for w in words(b,64)]
def tensor_words(raw):
    n=struct.unpack_from('<Q',raw)[0];h=json.loads(raw[8:8+n]);base=8+n
    w,b=h['network.w2'],h['network.b2'];assert w['shape']==[4,48] and b['shape']==[4]
    assert w['dtype']==b['dtype']=='F32'
    offsets=[];data=[]
    for m in (w,b):
        lo,hi=m['data_offsets'];assert 0<=lo<hi and base+hi<=len(raw)
        offsets.extend(range(base+lo,base+hi,4));data.extend(words(raw[base+lo:base+hi],32))
    assert len(data)==196
    indices=list(range(144,192))+[195]
    return data,[data[k] for k in indices],[offsets[k] for k in indices]
def fraction_record(v):return F(int(v['numerator']),int(v['denominator']))
def next_word(w,direction):
    rank=0x80000000-(w&0x7fffffff) if w>>31 else 0x80000000+w
    rank+=direction
    return (0x80000000|(0x80000000-rank)) if rank<0x80000000 else rank-0x80000000

def review(p,out,counts):
    actual=Path(p['actual_execution']);protocol=json.loads(checked(p['scientific_protocol']))
    key=protocol['scientific_key'];sha=p['scientific_protocol']['sha256']
    assert sha=='0891d3c0c94882e7e0e81e2e6dca2b7057d20ae507f84ea759d4ea0627f732d2'
    for item in p['frozen_files']:checked(item)
    assert {str(x.relative_to(actual)) for x in actual.rglob('*') if x.is_file()}==set(p['actual_file_paths'])
    claim=obj(actual/'CLAIM.json');parent=obj(actual/'PARENT_RESULT.json')
    assert claim['key']==parent['key']==key and claim['protocol_sha256']==parent['protocol_sha256']==sha
    assert claim['source_pins']==protocol['source_pins'] and claim['input_pins']==protocol['raw_input_pins']
    assert parent['scientific_completed'] is True and parent['failure'] is None and parent['no_retry'] is True
    assert not parent['unreported_stage_work_may_be_unknown']
    assert [s['stage'] for s in parent['stages']]==['direct','bp','verify']
    results={};stage_cost={};artifact_pins=0
    for s in parent['stages']:
        stage=s['stage'];folder=actual/stage
        assert obj(folder/'PARENT_STAGE.json')==s
        assert obj(folder/'STAGE_CLAIM.json')=={'key':key,'protocol_sha256':sha,'stage':stage}
        assert s['key']==key and s['protocol_sha256']==sha and s['complete'] is True
        assert s['child_reaped'] is True and type(s['exit_code']) is int and s['exit_code']==0
        assert s['timed_out'] is False and s['failure'] is None and s['cleanup_errors']==[]
        assert s['result_parse_error'] is None and s['unmatched_started_completed']==[]
        assert s['work_accounting']=='complete_result_and_durable_intents'
        artifacts={i['name']:i for i in s['artifacts']};assert len(artifacts)==len(s['artifacts'])
        assert set(artifacts)=={x.name for x in folder.iterdir() if x.is_file()}-{'PARENT_STAGE.json'}
        for name,item in artifacts.items():
            assert pin((folder/name).read_bytes())=={k:item[k] for k in ('bytes','sha256')};artifact_pins+=1
        r=obj(folder/'RESULT.json');results[stage]=r
        assert r['scientific_key']==key and r['protocol_sha256']==sha and r['scientific_completed'] is True and r['exit_code']==0
        c=r['counts'];assert all(type(v) is int and v>=0 for v in c.values())
        assert all(c.get(k[:-8]+'_completed')==v for k,v in c.items() if k.endswith('_started'))
        events=[json.loads(x) for x in (folder/'WORK_EVENTS.jsonl').read_bytes().splitlines()]
        assert events[-1]['counts']==c and events[-1]['event']=='ARTIFACT_WRITE_COMPLETED' and events[-1]['name']=='RESULT.json'
        assert events[-1]['sha256']==pin((folder/'RESULT.json').read_bytes())['sha256']
        assert len((folder/'PARENT_EVENTS.jsonl').read_bytes().splitlines())==1
        for item in r['completed_artifacts']:assert artifacts[item['name']]==item
        stage_cost[stage]={'worker_CPU_seconds':r['CPU_seconds'],'worker_wall_seconds':r['wall_seconds'],
          'parent_observed_child_CPU_seconds':s['child_user_CPU_seconds']+s['child_system_CPU_seconds'],'parent_stage_wall_seconds':s['wall_seconds']}
    for arm in ('direct','bp'):
        r=results[arm];c=r['counts']
        expected={'conic_construction':1,'conic_solve':1} if arm=='direct' else {'bp_step':1000,'neural_backward':1000,'surrogate_forward':1001,'adam_update':1000,'projection':1000,'projection_norm':2000}
        for k,v in expected.items():assert c[k+'_started']==c[k+'_completed']==v
        assert c['storage_coordinate_started']==c['storage_coordinate_completed']==49
        assert c['complete_parameter_candidates']==c['candidate_checkpoints_written']==r['new_real_weight_candidates']==1
        assert r['quality_head_calls']==r['body_calls']==r['value_DP_calls']==0
        stage_cost[arm]['numerical_arm_CPU_seconds_including_persistence']=r['numerical_arm_CPU_seconds']
    assert results['direct']['solver_terminal']['status']=='Solved' and results['direct']['solver_terminal']['iterations']==33
    assert (actual/'direct/FINAL_PARAMETERS.f64le').read_bytes()==(actual/'direct/SOLVER_TERMINAL_x.f64le').read_bytes()[:392]
    trace=obj(actual/'bp/BP_TRACE.private.json');assert len(trace)==1001
    assert [v['step'] for v in trace[:-1]]==list(range(1,1001)) and trace[-1]['final_iterate']==1000
    data={n:checked(item) for n,item in protocol['raw_input_pins'].items()}
    common=json.loads(checked(protocol['common_metadata']));arrays={n:checked(v) for n,v in common['arrays'].items()}
    endpoint_bytes={'baseline':data['BP4'],'direct':(actual/'direct/QUARANTINED_CANDIDATE.safetensors').read_bytes(),'bp':(actual/'bp/QUARANTINED_CANDIDATE.safetensors').read_bytes()}
    pw,pb,offsets=tensor_words(data['BP4']);rw,_,_=tensor_words(data['R']);allowed={x+j for x in offsets for j in range(4)}
    lowerw=words(arrays['BOX_LOWER.f32le'],32);upperw=words(arrays['BOX_UPPER.f32le'],32)
    geometry={};bvalues={}
    for arm,raw in endpoint_bytes.items():
        aw,ab,ao=tensor_words(raw);assert ao==offsets
        assert len(raw)==len(data['BP4']) and all(x==y for i,(x,y) in enumerate(zip(raw,data['BP4'])) if i not in allowed)
        ai=[f32(x) for x in aw];bi=[f32(x) for x in ab];bvalues[arm]=bi
        r2=F(sum((a-f32(r))**2 for a,r in zip(ai,rw)),1<<298)
        delta=[a-f32(b) for a,b in zip(bi,pb)];linf=F(max(map(abs,delta)),1<<149)
        assert r2<=16 and linf<=F(1,2)
        geometry[arm]={'full196_to_R_squared':str(r2),'parent_B49_Linf':str(linf),'pass':True}
        if arm=='baseline':continue
        certificate=obj(actual/arm/'STORAGE_COORDINATES.private.json');theta=ints64((actual/arm/'FINAL_PARAMETERS.f64le').read_bytes())
        assert len(certificate)==len(theta)==49
        for j,(w,x,t,record) in enumerate(zip(ab,bi,theta,certificate)):
            counts['stored_coordinates_checked']+=1
            assert f32(lowerw[j])<=x<=f32(upperw[j])
            assert record['coordinate']==j and record['stored_word']==record['rn32_word']==w and record['clipped'] is False
            assert record['parent_word']==pb[j] and record['lower_word']==lowerw[j] and record['upper_word']==upperw[j]
            for field,val in [('parent',f32(pb[j])),('stored',x),('lower',f32(lowerw[j])),('upper',f32(upperw[j]))]:assert fraction_record(record[field])==F(val,1<<149)
            assert fraction_record(record['query'])==F(t,1<<1074)
            distance=abs(t-(x<<925));assert fraction_record(record['absolute_query_error'])==F(distance,1<<1074)
            if x==0:assert w==(0x80000000 if t<0 else 0)
            for direction in (-1,1):
                other=next_word(w,direction);other_distance=abs(t-(f32(other)<<925))
                assert distance<=other_distance and (distance!=other_distance or w%2==0)
                counts['stored_neighbor_optimality_checks']+=1
        assert results[arm]['geometry']['parent_B49_delta_squared']==str(F(sum(x*x for x in delta),1<<298))
        assert results[arm]['geometry']['full196_to_independent_R_squared']==str(r2)
    assert geometry==results['verify']['geometry']==obj(actual/'verify/INDEPENDENT_STORED_GEOMETRY.json')
    H=ints64(arrays['H.f64le']);lo=ints64(arrays['LOWER.f64le']);hi=ints64(arrays['UPPER.f64le'])
    assert len(H)==2271*49 and len(lo)==len(hi)==2271
    objectives={}
    for arm,bb in bvalues.items():
        total=0;violations=0
        for row in range(2271):
            dot=sum(a*b for a,b in zip(H[49*row:49*(row+1)],bb))
            low=max(0,(lo[row]<<149)-dot);high=max(0,dot-(hi[row]<<149))
            total+=low*low+high*high;violations+=int(bool(low or high))
            counts['exact_stored_objective_rows']+=1;counts['exact_stored_scalar_products']+=49
        value=F(total,(2*2271)<<2446)
        objectives[arm]={'interval_squared_loss_exact':str(value),'interval_squared_loss_float':float(value),'rows':2271,'violated_frozen_inner_intervals':violations}
    assert objectives==results['verify']['exact_stored_objectives']==obj(actual/'verify/EXACT_STORED_OBJECTIVE.json')
    return finish_review(p,actual,data,common,results,parent,stage_cost,geometry,objectives,artifact_pins,counts)

def finish_review(p,actual,data,common,results,parent,cost,geometry,objectives,artifact_pins,counts):
    selection=json.loads(data['SELECTION']);selected=set(selection['selected_positions'])
    assert selected==set(common['training_support_positions']) and len(selected)==2271
    masks=data['MASKS'];labels=data['LABELS'];quality={};base_q=None;base_actions=None
    for arm in ('baseline','direct','bp'):
        prefix=actual/'verify'/arm.upper()
        rawq=Path(str(prefix)+'_Q6.f64le').read_bytes();qv=ints64(rawq)
        actions=Path(str(prefix)+'_ACTIONS.u8').read_bytes();matches=Path(str(prefix)+'_MATCHES.u8').read_bytes()
        heads=Path(str(prefix)+'_HEAD4.f64le').read_bytes();prob=Path(str(prefix)+'_P.f64le').read_bytes()
        records=obj(Path(str(prefix)+'_PROTECTED_COMPARISONS.private.json'))
        assert len(qv)==2288*6 and len(actions)==len(matches)==2288
        assert len(heads)==2288*32 and len(prob)==2288*8 and len(records)==7515
        repairs=[];regressions=[];failures=[];q03diff=[];at=0
        for i,(winner,target,match) in enumerate(zip(actions,labels,matches)):
            legal=[a for a in range(6) if masks[6*i+a]];assert winner in legal and target in legal
            q=qv[6*i:6*i+6];qr=rawq[48*i:48*(i+1)]
            assert qr[:8]==bytes(8) and qr[8:32]==heads[32*i:32*i+24]
            # Verify only recorded scalar output relationships, not sigmoid or GEMV.
            probability=struct.unpack_from('<d',prob,8*i)[0];assert 0<=probability<=1
            assert qr[32:]==struct.pack('<2d',1-2*probability,2*probability-1)
            counts['saved_probability_relation_checks']+=1
            for other in legal:
                if other==winner:continue
                assert q[winner]>q[other] if other<winner else q[winner]>=q[other]
                counts['saved_winner_dominance_checks']+=1
            assert match==int(winner==target)
            for other in legal:
                if other==target or i not in selected:continue
                passed=q[target]>q[other] if other<target else q[target]>=q[other]
                expected={'state_position':i,'target':target,'competitor':other,'strict':other<target,
                    'target_f64le':qr[8*target:8*(target+1)].hex(),'competitor_f64le':qr[8*other:8*(other+1)].hex(),'passed':passed}
                assert records[at]==expected;at+=1;counts['saved_protected_comparison_checks']+=1
            if i in selected and not match:failures.append(i)
            if arm!='baseline':
                if qr[:32]!=base_q[48*i:48*i+32]:q03diff.append(i)
                if base_actions[i]!=target and winner==target:repairs.append(i)
                if base_actions[i]==target and winner!=target:regressions.append(i)
        assert at==7515
        if arm=='baseline':
            assert rawq==data['BASELINE_Q6'] and actions==data['BASELINE_ACTIONS']
            base_q=rawq;base_actions=actions
        else:assert not q03diff
        quality[arm]={'correct2288':sum(matches),'correct_protected2271':sum(matches[i] for i in selected),
          'correct_same50':sum(matches[i] for i in selection['same50_positions']),
          'correct_unconstrained_exposed17':sum(matches[i] for i in selection['unconstrained_positions']),
          'protected_failure_positions':failures,'all7515_protected_comparisons_pass':not failures,
          'Q03_difference_positions_from_current_baseline':q03diff,'old_baseline_Q_byte_difference_positions':[],
          'old_baseline_action_difference_positions':[],'repairs_relative_to_current_baseline':repairs,
          'regressions_relative_to_current_baseline':regressions}
        c=results['verify']['counts']
        for name,number in [('head_matvecs',2288),('scalar_sigmoids',2288),('argmax_calls',2288),
                            ('argmax_comparisons',7582),('target_comparisons',7582),('exact_objective_rows',2271)]:
            assert c[arm+'_'+name+'_started']==c[arm+'_'+name+'_completed']==number
        assert c[arm+'_protected_comparisons_completed']==7515
    assert results['verify']['counts']['F32_lift_words_checked']==588
    assert quality==results['verify']['actual_quality']==obj(actual/'verify/ACTUAL_QUALITY.private.json')
    assert results['verify']['deployment_eligible'] is False and results['verify']['NDU_or_OOS_qualification'] is False
    assert all(not quality[a]['all7515_protected_comparisons_pass'] for a in ('direct','bp'))
    summary={a:{'J_exact':objectives[a]['interval_squared_loss_exact'],'J':objectives[a]['interval_squared_loss_float'],
      'correct2288':q['correct2288'],'correct_protected2271':q['correct_protected2271'],'correct_same50':q['correct_same50'],
      'correct_unconstrained_exposed17':q['correct_unconstrained_exposed17'],
      'protected_failure_rows':len(q['protected_failure_positions']),'repairs':len(q['repairs_relative_to_current_baseline']),
      'regressions':len(q['regressions_relative_to_current_baseline'])} for a,q in quality.items()}
    assert counts['exact_stored_objective_rows']==6813 and counts['exact_stored_scalar_products']==333837
    assert counts['saved_protected_comparison_checks']==22545 and counts['saved_winner_dominance_checks']==22746
    return {'status':'PASS_INDEPENDENT_STORED_ENDPOINT_AND_RECORDED_OUTPUT_REVIEW',
      'scientific_key':parent['key'],'scientific_protocol_sha256':parent['protocol_sha256'],
      'actual_parent_result_sha256':p['expected_parent_sha256'],'actual_verify_result_sha256':p['expected_verify_sha256'],
      'review_scope':'Complete receipt/identity and recorded-output validation plus independent integer arithmetic on three already stored endpoints; no scientific experiment replay.',
      'artifact_pins_checked':artifact_pins,'only_one_claim_per_stage_and_no_retry_receipts':True,
      'fixed_source_and_input_identity':True,'completed_scientific_work':{'conic_solves':1,'direct_iterations':33,
        'neural_backwards':1000,'surrogate_forwards':1001,'candidates':2,'stored_coordinate_queries':98,
        'stored_clips':0,'head_matvecs':6864,'sigmoids':6864,'argmax_calls':6864,'protected_comparisons':22545,'exact_objective_rows':6813},
      'independent_geometry':geometry,'independent_stored_results':summary,
      'all_non_B_bytes_and_fixed_Q147_unchanged':True,'all_saved_Q03_words_unchanged':True,
      'baseline_matches_historical_saved_words_and_actions':True,'both_candidates_rejected':True,
      'actual_scientific_stage_cost':cost,'actual_parent_CPU_seconds':parent['parent_CPU_seconds'],
      'actual_parent_elapsed_to_receipt_wall_seconds':parent['elapsed_to_receipt_wall_seconds'],
      'actual_total_child_CPU_seconds':sum(x['parent_observed_child_CPU_seconds'] for x in cost.values()),
      'reviewer_work_counts':counts,'new_reviewer_model_head_calls':0,'new_reviewer_sigmoid_calls':0,
      'new_reviewer_argmax_function_calls':0,'new_reviewer_solver_calls':0,'new_reviewer_training_steps':0,
      'new_reviewer_candidates':0,'new_reviewer_blind_rows':0,
      'limitations':['All 2288 rows were already exposed; the 17 outside optimization support are not an OOS sample.',
        'No full actor, body, value DP or NDU performance was evaluated.',
        'Lower interval loss did not preserve actual correctness; neither endpoint is admitted.',
        'Saved-output dominance and relation checks do not independently rerun the native head.',
        'One fixed solver/Adam comparison does not establish general optimization superiority or statistical speedup.']}

def main():
    protocol=obj(HERE/'PROTOCOL_FROZEN.json');assert pin(Path(__file__).read_bytes())==protocol['review_source_pin']
    assert f32(0x3f800000)==1<<149 and f32(0x80000000)==0 and f64(0x3ff0000000000000)==1<<1074
    resource.setrlimit(resource.RLIMIT_CPU,(60,61));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(15)
    out=HERE/'execution_v1';out.mkdir()
    save(out/'CLAIM.json',{'key':protocol['key'],'protocol_sha256':pin((HERE/'PROTOCOL_FROZEN.json').read_bytes())['sha256'],'automatic_retry':False})
    cpu=time.process_time();wall=time.monotonic()
    counts={n:0 for n in ['stored_coordinates_checked','stored_neighbor_optimality_checks','exact_stored_objective_rows',
            'exact_stored_scalar_products','saved_probability_relation_checks','saved_winner_dominance_checks','saved_protected_comparison_checks']}
    status=1
    try:
        actual=Path(protocol['actual_execution'])
        assert pin((actual/'PARENT_RESULT.json').read_bytes())['sha256']==protocol['expected_parent_sha256']
        assert pin((actual/'verify/RESULT.json').read_bytes())['sha256']==protocol['expected_verify_sha256']
        result=review(protocol,out,counts)
        for item in protocol['frozen_files']:checked(item)
        status=0
    except BaseException as e:
        result={'status':'FAIL_RETAINED_NO_RETRY','error':repr(e),'traceback':traceback.format_exc(),'reviewer_work_counts':counts}
    result.update(review_key=protocol['key'],reviewer='/root/pocket4_checkpoint',
      reviewer_CPU_seconds=time.process_time()-cpu,reviewer_wall_seconds=time.monotonic()-wall,
      observed_time_America_New_York=datetime.now(ZoneInfo('America/New_York')).isoformat(),automatic_retry=False)
    save(out/'RESULT.json',result)
    print(json.dumps({'status':result['status'],'result_pin':pin((out/'RESULT.json').read_bytes()),
        'reviewer_CPU_seconds':result['reviewer_CPU_seconds'],'reviewer_wall_seconds':result['reviewer_wall_seconds']}))
    raise SystemExit(status)

if __name__=='__main__':main()
