"""Independent saved consumer. No producer/model/Torch import or execution."""
import io,math,struct,zipfile
from fractions import Fraction as Q
import pc_contract as C
import pc_io as I
import pc_saved_arithmetic as A
import pc_saved_model as M
import pc_saved_stages as S

def original_archive(output,review):
 raw,rp=I.read(output/'RECEIPT.json',2<<20,review['producer_receipt']);receipt=I.parse(raw)
 I.require(receipt['schema']==C.SCHEMA+'.receipt' and receipt['passed'] is True and receipt['failure'] is None,'Successful original producer')
 rr,_=I.read(output/'ARCHIVE_REPORT.json',2<<20,receipt['report']);report=I.parse(rr)
 I.require(I.exact(report['archive'],receipt['archive']) and report['archive']['path']==str(output/'ORIGINALS.zip'),'Whole archive identity')
 archive,ap=I.read(output/'ORIGINALS.zip',72<<20,{k:receipt['archive'][k] for k in ('bytes','sha256')});members=report['members']
 I.require(type(members) is dict and len(members)<=192,'Finite original member registry')
 bodies={};total=0
 with zipfile.ZipFile(io.BytesIO(archive)) as z:
  I.require(z.namelist()==sorted(members),'Exact ordered whole member closure')
  for n in z.namelist():
   info=z.getinfo(n);total+=info.file_size
   I.require(info.compress_type==zipfile.ZIP_STORED and not info.is_dir() and info.file_size<=8<<20 and total<=64<<20,'Whole uncompressed original bounds')
   b=z.read(n);I.require(I.exact(I.pin(b),members[n]),'Full member SHA/CRC/EOF')
   current,_=I.read(output/n,8<<20,members[n]);I.require(current==b,'Every original retained file matches whole archive');bodies[n]=b
 index=I.parse(bodies['FILE_INDEX.json'])
 I.require(index['schema']==C.SCHEMA+'.file-index' and I.exact(index['members'],{n:p for n,p in members.items() if n!='FILE_INDEX.json'}),'Complete original FILE_INDEX')
 I.require(I.exact(receipt['result'],members['RESULT.json']),'Receipt/result')
 return bodies,dict(receipt=rp,archive=ap,members=len(members))

def sources_and_lifecycle(source,mf,bodies,review,writer):
 get=lambda n:I.parse(bodies[n])
 before=get('SOURCE_BEFORE.json');after=get('SOURCE_AFTER.json');current=I.source_snapshot(source,mf)
 I.require(I.exact(before,after) and I.exact(before,current),'Complete source before/after/current identity')
 with zipfile.ZipFile(io.BytesIO(bodies['SOURCE_ORIGINALS.zip'])) as z:
  expected={r['relative']:r for r in before['members']}
  I.require(len(z.namelist())==len(expected) and set(z.namelist())==set(expected),'Whole frozen source archive')
  for n,r in expected.items():I.require(I.exact(I.pin(z.read(n)),{k:r[k] for k in ('bytes','sha256')}),'Every frozen source original')
 request=get('REQUEST.json');I.review(bodies['ROOT_REVIEW.original.json'],'producer',mf)
 I.require(request['schema']==C.SCHEMA+'.producer-request' and request['source_manifest_sha256']==mf and I.exact(request['review'],I.pin(bodies['ROOT_REVIEW.original.json'])),'Original request/review pin')
 external=review['external_H_originals'];I.require(type(external) is dict and set(external)=={'normal','start','status','logs'},'Four complete H originals')
 h={}
 for label,d in external.items():
  I.require(type(d) is dict and set(d)=={'path','bytes','sha256'} and type(d['bytes']) is int and 0<=d['bytes']<=1<<20,'Strict H descriptor')
  raw,meta=I.read(d['path'],1<<20,{k:d[k] for k in ('bytes','sha256')});I.parse(raw);writer.put('H_'+label+'.original.json',raw);h[label]=meta
 normal=I.parse((writer.root/'H_normal.original.json').read_bytes())
 I.require(normal['host']=='rog' and normal['executable']==C.INTERPRETER and normal['idempotency_key']==C.KEY+'-producer-once','Actual explicit ROG identity')
 I.require(I.exact(normal['args'],['-E','-s','-B','-u']+request['argv']),'Actual H command and exact request argv')
 for k,v in dict(timeout_seconds=240,cpu_quota_percent=100,memory_max_bytes=5<<30,nice=15).items():I.require(type(normal[k]) is int and normal[k]==v,'Actual original H resource')
 process=get('PROCESS.json');I.require(process['passed'] is True and type(process['exit_code']) is int and process['exit_code']==0,'Original successful process')
 I.require(I.exact(process['clock']['limits'],C.LIMITS['producer']) and I.exact(request['limits'],C.LIMITS['producer']),'Original work/close/CPU/AS contract')
 observed=get('ENVIRONMENT_OBSERVED.json');environment=get('ENVIRONMENT.json');metadata=get('ENVIRONMENT_METADATA.json')
 for k,v in C.ENVIRONMENT.items():I.require(I.exact(observed[k],v) and I.exact(environment[k],v),'Actual runtime contract')
 I.require(type(observed['model_calls']) is int and observed['model_calls']==0 and metadata['model_calls']==0 and type(metadata['model_calls']) is int,'Runtime observation before model calls')
 for k in ('torch','numpy'):I.require(I.exact(metadata['packages'][k],environment[k]),'Package metadata/actual import version join')
 I.require(environment['torch_threads']==1 and type(environment['torch_threads']) is int and environment['interop_threads']==1 and type(environment['interop_threads']) is int and environment['deterministic'] is True and environment['device']=='cpu' and environment['dtype']=='float32' and environment['scan_mode']=='sequential','CPU F32 deterministic configuration')
 runtime=get('RUNTIME_BEFORE.json');I.require(set(runtime)=={'python','torch_init','numpy_init','linear','torch_C'} and I.exact(runtime,get('RUNTIME_AFTER.json')),'Whole observed runtime generations')
 for r in runtime.values():
  I.require(set(r)=={'path','bytes','sha256','token'} and type(r['bytes']) is int and 0<r['bytes']<=16<<20 and type(r['token']) is list and len(r['token'])==8 and all(type(v) is int for v in r['token']),'Full runtime pin and POSIX identity')
 return h

def required_files():
 names={'ROOT_REVIEW.original.json','REQUEST.json','SOURCE_BEFORE.json','SOURCE_AFTER.json','SOURCE_ORIGINALS.zip',
  'PROCESS.json','FILE_INDEX.json','RESULT.json','assets/private.zip','assets/public.zip','ASSET_BEFORE.json','ASSET_AFTER.json',
  'ENVIRONMENT_METADATA.json','ENVIRONMENT_OBSERVED.json','ENVIRONMENT.json','RUNTIME_BEFORE.json','RUNTIME_AFTER.json','MODELS.json',
  'WARMUP_COMPLETE.json','PARAMETER_SEAL.json','DEPLOYMENT_DECISION.json','TEST_OWN_CHOICES_SEALED.json','CALL_LEDGER.json'}
 for region in C.REGIONS:
  for suffix in ('images.u8','labels.u8','indices.u32le'):names.add('inputs/'+region+'.'+suffix)
 bundles=['FROZEN_WEIGHTS_BEFORE','FROZEN_WEIGHTS_AFTER','PARAMETERS_INITIAL','PARAMETERS_SEALED','PARAMETERS_AFTER_TEST',
  'selector_teacher','own_selection_gate','own_diagnostic_test','test_counterfactuals','test_baselines']
 bundles+=['cache_'+r for r in C.REGIONS]
 bundles +=[stage+'/'+str(i).zfill(2) for stage in ('warmup','selector_fit') for i in range(16)]
 for b in bundles:names|={b+'.raw',b+'.json'}
 for i in range(10):
  for suffix in ('before','after'):names.add('events/'+str(i).zfill(2)+'_'+suffix+'.json')
 return names

def verify(source,mf,output,review,writer):
 bodies,retention=original_archive(output,review);I.require(set(bodies)==required_files(),'Complete registered success outputs, no extra/omitted files')
 h=sources_and_lifecycle(source,mf,bodies,review,writer);caches,_=M.assets_and_cache(source,bodies)
 initial=M.learnable_parameters(bodies,'PARAMETERS_INITIAL');sealed=M.learnable_parameters(bodies,'PARAMETERS_SEALED')
 I.require(I.exact(sealed,M.learnable_parameters(bodies,'PARAMETERS_AFTER_TEST')),'All 6502 learned parameters frozen through gate/test')
 ledger=I.parse(bodies['CALL_LEDGER.json']);calls=S.Calls(ledger['calls'])
 S.cache_calls('refiner_train',64,caches['refiner_train'][2],calls)
 learned_refiner=S.warmup(bodies,caches['refiner_train'],initial,calls)
 S.cache_calls('selector_fit',16,caches['selector_fit'][2],calls)
 learned_head=S.selector_fit(bodies,caches['selector_fit'],initial,calls)
 expected={**{'refiner/'+k:v for k,v in learned_refiner.items()},**{'selector/'+k:v for k,v in learned_head.items()}}
 I.require(I.exact(sealed,expected),'Sealed head/refiner are the actual final complete SGD updates')
 sealed_meta=I.parse(bodies['PARAMETERS_SEALED.json'])
 seal=dict(raw=sealed_meta['raw'],index=I.pin(bodies['PARAMETERS_SEALED.json']),all_parameters_frozen=True,pre_test=True)
 I.require(I.exact(I.parse(bodies['PARAMETER_SEAL.json']),seal),'Whole actual parameter seal')
 S.cache_calls('selection_gate',16,caches['selection_gate'][2],calls)
 gate=S.own(bodies,'selection_gate',caches['selection_gate'],seal,sealed,calls)
 candidate=A.mean(gate['values']);baseline=A.mean(gate['baseline'])-Q(C.COST['base'],C.COST_DENOMINATOR);accept=candidate>baseline
 decision=dict(schema=C.SCHEMA+'.deployment-decision',candidate_own_mean=A.wire(candidate),stop_mean=A.wire(baseline),candidate_minus_stop=A.wire(candidate-baseline),
  accepted=accept,label='ACCEPT_FIXED_CALIBRATION' if accept else 'HOLD_STOP',chosen_policy='latent_selector' if accept else 'fixed_STOP',strict_gate=True,
  parameter_seal=seal,gate_role='selection_gate',test_not_encoded_yet=True,test_first_blind_claimed=False,generalization_claimed=False,
  all_unfavorable_results_preserved=True,per_state_risk_penalty=0)
 I.require(I.exact(I.parse(bodies['DEPLOYMENT_DECISION.json']),decision),'Exact finite empirical own-policy gate')
 S.cache_calls('diagnostic_test',8,caches['diagnostic_test'][2],calls)
 test=S.own(bodies,'diagnostic_test',caches['diagnostic_test'],seal,sealed,calls)
 I.require(I.exact(I.parse(bodies['TEST_OWN_CHOICES_SEALED.json']),dict(rows=test['rows'],deployment_decision=I.pin(bodies['DEPLOYMENT_DECISION.json']),future_counterfactuals_not_computed_yet=True,selected_parameters=seal)),'Test action history sealed before posthoc counterfactual calls')
 return finish_verification(bodies,retention,h,caches,ledger,calls,decision,seal,test,writer)

def finish_verification(bodies,retention,h,caches,ledger,calls,decision,seal,test,writer):
 fields,shapes,ctx=A.tensor_bundle(bodies,'test_counterfactuals')
 I.require(type(ctx) is dict and set(ctx)=={'stage','rows','all_actions_already_sealed'} and ctx['stage']=='posthoc_audit' and ctx['all_actions_already_sealed'] is True and type(ctx['rows']) is list and len(ctx['rows'])==8,'Complete paid counterfactual scope')
 own_fields,_,_=A.tensor_bundle(bodies,'own_diagnostic_test');names=set();audit=[]
 for i in range(8):
  qs=[test['baseline'][i]]
  for t in (1,2):
   prefix='r'+str(i).zfill(2);hn=prefix+'/h'+str(t);yn=prefix+'/y'+str(t);names|={hn,yn}
   S.shape(fields,shapes,hn,[1,64]);S.shape(fields,shapes,yn,[1,28,28])
   I.require(all(abs(v)*8<=(8+t)*A.UNIT for v in A.integers(fields[hn])),'Counterfactual hidden range')
   q=A.quality(fields[yn],caches['diagnostic_test'][0]['images'][i*3136:(i+1)*3136])[0];qs.append(q)
   if t<=test['rows'][i]['continuations']:
    I.require(fields[hn]==own_fields[prefix+'/t'+str(t)+'/h'] and fields[yn]==own_fields[prefix+'/t'+str(t)+'/y'],'Full reached branch agrees with later paid audit')
  start,count=calls.phase('audit/diagnostic_test/'+str(i).zfill(2),(S.refine(1)+S.decode(1))*2)
  forced=[qs[t]-Q(C.COST['base']+t*C.COST['continue'],C.COST_DENOMINATOR) for t in range(3)]
  row=dict(index=i,exact_quality=[A.wire(q) for q in qs],forced_net_values=[A.wire(q) for q in forced],
   free_information_selected_path_relaxation=A.wire(max(forced)),relaxation_omits_selector_fee_and_charges_only_selected_path=True,
   extra_actual_audit_macs=2*C.COST['continue'],first_linear_call=start,linear_calls=count)
  I.require(I.exact(ctx['rows'][i],row),'All forced paths, explicit information relaxation and audit cost')
  I.require(max(forced)>=test['values'][i],'Limited selected-path information relaxation bound')
  audit.append(row)
 I.require(set(fields)==names,'All full-branch saved operands')
 baseline,shapes,context=A.tensor_bundle(bodies,'test_baselines')
 I.require(set(baseline)=={'MLP','ZERO','HALF'} and all(I.exact(shapes[n],[8,28,28]) for n in baseline),'Complete original and adverse baselines')
 I.require(baseline['ZERO']==bytes(8*784*4) and baseline['HALF']==struct.pack('<f',0.5)*(8*784),'Exact zero/constant baselines')
 start,count=calls.phase('mlp/diagnostic_test',[('mlp.encoder',[8,784],[41,784]),('mlp.body',[8,41],[41,41]),('mlp.decoder',[8,41],[784,41])])
 I.require(I.exact(context,dict(stage='baselines',first_linear_call=start,linear_calls=count,labels=['MLP','ZERO','HALF'],all_costs_reported=True)),'Baseline call/cost context')
 baseline_values={n:[A.wire(q) for q in A.quality(raw,caches['diagnostic_test'][0]['images'])] for n,raw in baseline.items()}
 I.require(calls.cursor==len(calls.rows),'No extra model calls')
 total=sum(r['macs'] for r in calls.rows)
 I.require(type(ledger['total_dense_forward_macs']) is int and ledger['total_dense_forward_macs']==total and total<=150746696,'Complete measured forward MAC bound')
 for k,v in {'total_linear_calls':len(calls.rows),'full_encoder_calls':4,'original_checkpoint_loads':2,'backward_calls':32,'warmup_backward_dense_mac_upper':127926272,'selector_backward_dense_mac_upper':133120}.items():
  I.require(type(ledger[k]) is int and ledger[k]==v,'All typed execution count fields')
 I.require(ledger['backward_bound_is_not_measured_hook_count'] is True and ledger['nonlinear_and_serialization_cost_excluded'] is True,'Backward/overhead scope')
 stage_names=['encode_refiner_train','forced_continuation_warmup','encode_selector_fit','selector_teacher_and_fit',
  'encode_selection_gate','gate_own_policy','encode_diagnostic_test','test_own_candidate','paid_test_counterfactuals','fixed_test_baselines']
 I.require(type(ledger['stages']) is list and len(ledger['stages'])==10,'Complete ordered stages')
 cursor=0;previous_end=None
 for i,name in enumerate(stage_names):
  before=I.parse(bodies['events/'+str(i).zfill(2)+'_before.json']);after=I.parse(bodies['events/'+str(i).zfill(2)+'_after.json'])
  I.require(set(before)=={'name','ordinal','first_linear_call','start_wall_ns','start_cpu_ns'} and set(after)==set(before)|{'end_wall_ns','end_cpu_ns','linear_calls'},'Complete stage event fields')
  I.require(before['name']==name and type(before['ordinal']) is int and before['ordinal']==i and type(before['first_linear_call']) is int and before['first_linear_call']==cursor,'Fixed stage order and causal call interval')
  I.require(all(type(before[k]) is int and before[k]>=0 for k in ('start_wall_ns','start_cpu_ns')) and all(type(after[k]) is int and after[k]>=0 for k in ('end_wall_ns','end_cpu_ns','linear_calls')),'Exact nonnegative timing/count types')
  for k in before:I.require(I.exact(before[k],after[k]),'Same actual before/after event')
  I.require(after['end_wall_ns']>=before['start_wall_ns'] and after['end_cpu_ns']>=before['start_cpu_ns'],'Nonnegative stage duration')
  if previous_end is not None:I.require(before['start_wall_ns']>=previous_end,'No test computation before gate stage')
  previous_end=after['end_wall_ns'];cursor+=after['linear_calls']
  I.require(I.exact(after,ledger['stages'][i]),'Whole stage ledger join')
 I.require(cursor==len(calls.rows),'All stage call intervals cover the full trace')
 result=I.parse(bodies['RESULT.json']);deployed=test['values'] if decision['accepted'] else [q-Q(C.COST['base'],C.COST_DENOMINATOR) for q in test['baseline']]
 expected=dict(schema=C.SCHEMA+'.producer-result',observations_complete=True,actual_scope='finite deterministic postencoder learning pilot',
  warmup_updates=16,selector_updates=16,backward_calls=32,full_encoder_calls=4,request_counts=dict(zip(C.REGIONS,C.COUNTS)),learned_parameter_count=6502,
  original_parameters_changed=False,all_unaccepted_outputs_preserved=True,selection=decision,
  diagnostic_test=dict(candidate_own_net=[A.wire(q) for q in test['values']],deployed_net=[A.wire(q) for q in deployed],
   fixed_baseline_quality=baseline_values,forced_paths=audit,exposed_reused_test=True,first_blind_test=False),
  dense_forward_macs=total,linear_calls=len(calls.rows),ledger=I.pin(bodies['CALL_LEDGER.json']),parameter_seal=seal,
  claims={'new_refiner_and_head_training':True,'joint_encoder_training':False,'stochastic_conditional_NDU':False,'full_multimodal_generation':False,'generalization_proven':False,'global_neural_optimum':False},model_reexecution_by_future_saved_reader=False)
 I.require(I.exact(result,expected),'Entire producer result reconstructed from complete saved operands')
 saved=dict(schema=C.SCHEMA+'.saved-result',passed=True,retained=retention,exact_calibration_gate=decision,
  exact_test=result['diagnostic_test'],dense_forward_macs=total,linear_calls=len(calls.rows),
  whole_original_source_input_and_loaded_checkpoint_words_joined=True,all_32_complete_SGD_word_updates_checked=True,
  independent_model_or_autograd_execution=False,actual_autograd_correctness_independently_proven=False,
  shared_head_affine_saved_operand_bounds_checked=True,all_negative_and_unaccepted_results_preserved=True,
  external_H_originals=h,external_H_semantics_verified_here=False,external_H_semantics_basis='root review of complete originals',
  scope=['Exact saved-word quality, fees, selected histories, teacher finite recursion, and accepted/fallback result.',
   'Integer RNE validation of separate clipped-gradient scaling and F32 parameter subtraction; no autograd recomputation.',
   'Actual model and gradient execution rely on reviewed source, observed process and complete trace, not a second model proof.',
   'Deterministic state law: no conditional variance risk term and no batch-variance substitution.'])
 writer.json('SAVED_ARITHMETIC.json',saved);return saved
