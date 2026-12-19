"""Saved bytes and exact rational fields only; no candidate import/execution."""
import json,hashlib,struct,math
from pathlib import Path
from fractions import Fraction as F
R=Path('/tmp/hepta_ndu_20261217')
D=R/'q3_seed_oldroute_dev_originals_58'
OLD=R/'q3_encoder_memory_originals_124'
C=[];report={}
def ident(b):
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def ck(n,a,b=True):
 C.append({'name':n,'pass':a==b,'actual':a,'expected':b})
 if a!=b: raise ValueError(n)
def unique(p):
 d={}
 for k,v in p:
  if k in d:raise ValueError('duplicate JSON key')
  d[k]=v
 return d
def parse(b):return json.loads(b,object_pairs_hook=unique)
def pin(n,b,p):
 x=ident(b)
 for k in ('bytes','sha256','git_blob'):
  if k in p:ck(n+':'+k,x[k],p[k])
 return x
def pair(x):return [str(x.numerator),str(x.denominator)]
def q(x):return F(int(x[0]),int(x[1])) if isinstance(x,list) else F(int(x['numerator']),int(x['denominator']))
def can(x,lf=False):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+('\n' if lf else '')).encode()
files={str(p.relative_to(D)):p.read_bytes() for p in D.rglob('*') if p.is_file()}
def doc(n):return parse(files[n])
def main():
 ck('files58',len(files),58);ck('original_bytes',sum(map(len,files.values())),16217610)
 for n,b in files.items():ck('onefile:'+n,len(b)<=4194304)
 outer=doc('ARTIFACT_MANIFEST.json');child=doc('calculation/ARTIFACT_MANIFEST.json')
 ck('outer_schema',outer['schema'],'hepta.neural-media.q3-oldroute-dev.observation-artifacts.v1')
 ck('outer_namespace',sorted(outer['files']),sorted(set(files)-{'ARTIFACT_MANIFEST.json'}))
 for n,p in outer['files'].items():pin('outer:'+n,files[n],p)
 listed={p['name']:p for p in child['files']}
 ck('child_unique52',len(listed)==len(child['files'])==52)
 ck('child_namespace',sorted(listed),sorted(n[12:] for n in files if n.startswith('calculation/') and n!='calculation/ARTIFACT_MANIFEST.json'))
 for n,p in listed.items():pin('child:'+n,files['calculation/'+n],p)
 ck('child_schema',child['schema'],'neural-media-artifact-manifest-q3-oldroute-dev-observation-v1')
 ck('child_sum',sum(p['bytes'] for p in listed.values()),child['total_before_manifest']);ck('child_cap',child['output_cap'],100663296)
 ck('parent_namespace',sorted(n for n in files if not n.startswith('calculation/')),['ARTIFACT_MANIFEST.json','child.stderr','child.stdout','child_phase.json','parent_receipt.json'])
 parent=doc('parent_receipt.json');phase=doc('child_phase.json');v=doc('calculation/verification.json')
 for k,x in dict(complete=True,exit_code=0,timeout=False,group_absent=True,automatic_retries=0,unexpected_group_after_leader=False,cleanup_deadline_exceeded=False).items():ck('phase:'+k,phase[k],x)
 for n in ('stdout','stderr'):pin('log:'+n,files['child.'+n],phase['logs'][n])
 for k,x in dict(passed=True,child_started=True,group_absent=True,automatic_retries=0,scientific_acceptance_performed=False,deployment_accepted=False,observational_only=True,current_accepted_model_change_requested=False,all_admitted_originals_after_verified=True).items():ck('parent:'+k,parent[k],x)
 planb=(R/'ABLATION58_RUN_ORIGINAL.json').read_bytes();plan=parse(planb)
 sm=parse((R/'ABLATION58_SOURCE_MANIFEST_ORIGINAL.json').read_bytes());bank=parse((R/'ABLATION58_BANK_ORIGINAL.json').read_bytes())
 pin('RUN',planb,{'bytes':18356,'sha256':'474815a935154be37476727ed5b44757ef34bf0619e120da4989984ba5e43fe7'})
 pin('plan_identity',planb,parent['plan_identity']);ck('limits',parent['limits'],plan['limits'])
 ck('source_parent',parent['source_identity'],{'bytes':49880,'sha256':'0161d88b7979d1f3fa35ab1a6e05733f69617e62c5f7e348744daf196736122f'})
 ck('source_science',v['source_sha256'],{n:p['sha256'] for n,p in sm['files'].items()})
 ck('manifest_source',v['source_manifest_sha256'],'c9a067171df1af3737b8bf498b7056a4dd7f597d600047ced5b10004399aabc1')
 ck('verification_pin',child['verification_sha256'],ident(files['calculation/verification.json'])['sha256'])
 prefix={p['name']:p for p in v['artifact_prefix']};ck('prefix_unique51',len(prefix)==len(v['artifact_prefix'])==51)
 ck('prefix',prefix,{n:p for n,p in listed.items() if n!='verification.json'})
 ck('prefix_bytes',v['artifact_bytes_before_final'],sum(p['bytes'] for p in prefix.values()))
 expected=dict(completed=True,actual_tree_count=8,canonical_tree_head_emissions=608,canonical_tree_byte_decodes=608,canonical_tree_payloads_saved=608,canonical_tree_payload_bundle_files=8,canonical_tree_payload_bytes=7272652,actual_policy_calls=72,actual_advance_calls=64,actual_initial_calls=8,exact_leaf_scores=584,strict_batch_count=1,strict_positive_atoms=584,fixed_mu_contexts=8,fixed_mu_paths_per_context=73,full_checkpoint_count=2,full_checkpoint_bytes=6616984,cached_tree_records_reused=16,cached_interval_reports_reused=2,baseline_reexecuted=False,input_validation_byte_decodes=128,scientific_acceptance_performed=False,observational_only=True,all_new_canonical_payloads_saved=True,input_and_source_postcheck_passed=True,policy_parameters_unchanged=True,all_parameter_words_unchanged=True,torch_cpu_rng_state_unchanged=True,evaluator_observation_not_training_or_checkpoint_selection=True,deployment_accepted=False,natural_population_improvement_established=False,full_neural_global_optimality_established=False)
 for k,x in expected.items():ck('verification:'+k,v[k],x)
 for k in ('backprop_calls','optimizer_calls','new_policy_search_calls','large_encoder_new_forward_calls_in_worker','parameter_words_edited','training_tree_count','cached_interval_enclose_calls','diagnostic_head_emissions','diagnostic_byte_decodes','observed_extra_candidate_attempts'):ck('zero:'+k,v[k],0)
 original=parse((R/'ABLATION58_INPUT43_ORIGINAL.json').read_bytes())['originals']
 ck('original_count',len(original),43);ck('original_bytes',sum(x['identity']['bytes'] for x in original.values()),15561722)
 ck('plan_originals',plan['observation_continuation']['originals'],original)
 init=doc('calculation/initialization.json');post=doc('calculation/input_originals.json')
 for n,j in [('init',init),('post',post),('parent',parent['observation_continuation_admission'])]:ck(n+':originals',j['originals'],original)
 ck('init_bytes',init['complete_input_bytes_including_plan'],15580078);ck('init_report',init,v['continuation']);ck('post_complete',post['all_revalidated'])
 old_fresh=[]
 for role,x in original.items():
  p=OLD/x.get('name','')
  if x.get('name') and p.is_file():pin('fresh_Q3:'+role,p.read_bytes(),x['identity']);old_fresh.append(role)
 copied=[]
 for target,source in [('baseline_dev','reference/baseline_eval'),('memory_dev','retained_eval')]:
  for tail in ['content.json','interval_input.json','interval.json']+[f'tree_{i:02d}.json' for i in range(8)]:
   n='calculation/reference/'+target+'/'+tail
   ck('cached_exact:'+n,files[n]==(OLD/'calculation'/source/tail).read_bytes());copied.append(n)
 ck('cached_original22',len(copied),22)
 CP={}
 for role,sha in [('accepted','ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2'),('seed','95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2')]:
  b=files['calculation/checkpoints/'+role+'.f32le'];layout=doc('calculation/checkpoints/'+role+'.layout.json')
  CP[role]=pin('checkpoint:'+role,b,{'bytes':3308492,'sha256':sha})
  ck('checkpoint_old:'+role,b==(OLD/'calculation/checkpoints'/(role+'.f32le')).read_bytes())
  ck('checkpoint_finite_box:'+role,all(math.isfinite(x) and abs(x)<=4 for x, in struct.iter_unpack('<f',b)))
  ck('layout_sha:'+role,layout['sha256'],sha);ck('layout_count:'+role,layout['parameters'],827123)
  pin('phi:'+role,b[57088:57548],{'bytes':460,'sha256':'dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d'})
 fm=doc('calculation/functional_models.json');ids=fm['models']
 for label,cp,route in [('accepted_oldroute','accepted','current-h-v1'),('seed_oldroute','seed','current-h-v1'),('seed_memory','seed','text-initial-memory-v1')]:
  x=ids[label];ck('function_cp:'+label,x['checkpoint_sha256'],CP[cp]['sha256']);ck('function_route:'+label,x['route'],route)
  ck('function_sha:'+label,ident(can({k:a for k,a in x.items() if k!='identity_sha256'},True))['sha256'],x['identity_sha256'])
 ck('retained_before',v['current_accepted_functional_model_before'],ids['seed_memory'])
 ck('retained_after',v['current_accepted_functional_model_after'],ids['seed_memory'])
 ck('functional_record',fm['current_accepted_before_and_after'],ids['seed_memory'])
 paths={'accepted_oldroute':'reference/baseline_dev','seed_oldroute':'seed_oldroute_dev','seed_memory':'reference/memory_dev'}
 mode_order=[0,1,2,3]
 for a in range(4):
  for sign in (-1,1):mode_order.append(a);mode_order.extend([0,0,1,1,2,2,3,3])
 modes=['text','image','audio','video'];cohorts={};intervals={};metrics={};bodies={};new_bundles=[];external=[]
 dev=bank['packets'][:8];ck('dev_only',[p['split'] for p in dev],['eval']*8)
 for label,pre in paths.items():
  records=[];atoms=[];allpaths=[];uniform=[F(0)]*4;incomplete=0;rows=[]
  for i,packet in enumerate(dev):
   n='calculation/'+pre+f'/tree_{i:02d}.json';t=doc(n);records.append(t)
   ck(n+':schema',t['schema'],'neural-media-complete-tree-payload-v1')
   ck(n+':shape',[len(t['policy_nodes']),len(t['leaves']),len(t['payloads']),len(t['first_branches'])],[9,73,76,8])
   ck(n+':context',t['video_id'],packet['video_id']);ck(n+':targets',t['targets_sha256'],[p['sha256'] for p in packet['targets']])
   ck(n+':requested',t['requested_modalities'],[True]*4);ck(n+':modes',[p['mode'] for p in t['payloads']],[modes[m] for m in mode_order])
   ck(n+':failure_count',t['failure_probability_count'],0);ck(n+':failure_reward',t['failure_net_reward'],['-1','1'])
   s=t['payload_storage'];bn='calculation/'+s['bundle']['name']
   ck(n+':storage',[s['schema'],s['count'],s['deduplicated'],t['payloads_fully_saved']],['concatenated-codec-bytes.v1',76,False,True])
   ck(n+':offsets76',len(s['offsets']),76);body=None
   if label=='seed_oldroute':
    ck(n+':bundle_name',bn,'calculation/'+pre+f'/tree_{i:02d}.payloads.bin')
    body=files[bn];pin(n+':bundle',body,s['bundle']);new_bundles.append({'name':bn,**ident(body)})
   else:
    ck(n+':bundle_external',bn in files,False);external.append({'tree':n,'bundle':s['bundle'],'inside_this_archive':False})
    if label=='seed_memory':body=(OLD/bn).read_bytes();pin(n+':external_Q3_bundle',body,s['bundle'])
   at=0;pieces=[];qs=[]
   for j,p in enumerate(t['payloads']):
    ck(n+f':offset{j}',s['offsets'][j],at);ck(n+f':bound{j}',type(p['bytes']) is int and 0<=p['bytes']<=32768)
    value=q(p['quality']);ck(n+f':qdomain{j}',0<=value<=1);qs.append(value)
    if body is not None:
     piece=body[at:at+p['bytes']];pin(n+f':raw{j}',piece,p);pieces.append(piece)
    at+=p['bytes']
   ck(n+':payload_size',at,s['bundle']['bytes'])
   if body is not None:ck(n+':bundle_end',at,len(body));bodies[(label,i)]=pieces
   if label=='seed_memory':
    c=t['encoder_memory']['f32_hex'];pin(n+':memory',bytes.fromhex(c),{'bytes':64,'sha256':t['encoder_memory']['sha256']})
    ck(n+':memory_root',c,t['policy_nodes'][0]['state_f32_hex']);ck(n+':route',t['decoder_route'],'text-initial-memory-v1')
    for j,p in enumerate(t['payloads']):
     node=0 if j<4 or (j-4)%9==0 else (j-4)//9+1;h=t['policy_nodes'][node]['state_f32_hex']
     ck(n+f':head_arg{j}',p['model_head_argument_state_f32_hex'],c if p['mode']=='text' else h)
     ck(n+f':public_arg{j}',p['emission_public_state_f32_hex'],h);ck(n+f':textmarker{j}',p['text_uses_encoder_memory'],p['mode']=='text')
   else:ck(n+':legacy_route','encoder_memory' not in t and 'decoder_route' not in t)
   for j,node in enumerate(t['policy_nodes']):
    ck(n+f':legal{j}',node['legal_actions'],[0,1,2,3,4]);ck(n+f':remaining{j}',node['remaining_refines'],2 if j==0 else 1)
    words=struct.unpack('<5f',bytes.fromhex(node['policy_f32_hex']));ck(n+f':f32positive{j}',all(math.isfinite(x) and x>0 for x in words))
    vals=[F.from_float(x) for x in words];normalized=[x/sum(vals) for x in vals]
    ck(n+f':normalized{j}',node['normalized_represented_probabilities'],[pair(x) for x in normalized])
    quota=[11*x for x in normalized];counts=[int(x//1) for x in quota];rank=sorted(range(5),key=lambda k:(-(quota[k]-counts[k]),k))
    for k in rank[:11-sum(counts)]:counts[k]+=1
    ck(n+f':integerized{j}',node['integer_counts'],[x+1 for x in counts])
   k=t['policy_nodes'][0]['integer_counts'];expected=[([0,1,2,3],['STOP'],0,64*k[4])]
   for branch in range(8):
    a=branch//2;sign=(-1,1)[branch%2];first=4+9*branch;node=t['policy_nodes'][branch+1]
    current=[0,1,2,3];current[a]=first;ell=node['integer_counts']
    ck(n+f':branch{branch}',t['first_branches'][branch],{'first_action':a,'legal_actions':node['legal_actions'],'public_key':node['public_history_sha256'],'stop_leaf':1+9*branch,'refine_leaves':[[2+9*branch+2*b,3+9*branch+2*b] for b in range(4)]})
    expected.append((current,[a,sign,'STOP'],1,2*k[a]*ell[4]))
    for m in range(4):
     for x,sig in enumerate((-1,1)):
      terminal=list(current);terminal[m]=first+1+2*m+x;expected.append((terminal,[a,sign,m,sig],2,k[a]*ell[m]))
   weighted=[F(0)]*4;local_uniform=[F(0)]*4;fee_sum=F(0);reward_sum=F(0);depthmass=[0,0,0];incomplete_mass=0
   for j,(leaf,(indices,path,depth,count)) in enumerate(zip(t['leaves'],expected)):
    ck(n+f':leaf{j}',[leaf['payload_ids'],leaf['path'],leaf['depth'],leaf['count']],[indices,path,depth,count])
    quality=sum(qs[x] for x in indices)/8+min(qs[x] for x in indices)/2;fee=F(8+5*depth+1+int(depth<2),64)
    complete=all(t['payloads'][x]['structural_complete'] for x in indices);reward=quality-fee if complete else F(-1)
    ck(n+f':values{j}',[leaf['quality'],leaf['fee'],leaf['reward'],leaf['reward_q32_raw'],leaf['structural_complete']],[pair(quality),pair(fee),pair(reward),round(reward*(1<<32)),complete])
    ck(n+f':terminal{j}',leaf['terminal_status'],'complete' if complete else 'horizon_failure' if depth==2 else 'illegal_stop')
    if count:atoms.append({'count':count,'reward_q32_raw':leaf['reward_q32_raw'],'continuation_f64_bits':'0000000000000000'})
    for m,x in enumerate(indices):uniform[m]+=qs[x];local_uniform[m]+=qs[x];weighted[m]+=count*qs[x]
    incomplete+=int(not complete);incomplete_mass+=count*int(not complete);fee_sum+=count*fee;reward_sum+=count*reward;depthmass[depth]+=count
   ck(n+':mass',sum(depthmass),1024);allpaths.append([x['path'] for x in t['leaves']])
   rows.append({'video_id':t['video_id'],'targets_sha256':t['targets_sha256'],'fixed_mu_quality':[pair(x/73) for x in local_uniform],'policy_weighted_quality':[pair(x/1024) for x in weighted],'expected_fee':pair(fee_sum/1024),'expected_reward':pair(reward_sum/1024),'depth_mass':depthmass,'incomplete_mass':incomplete_mass,'law_denominator':1024,'root_counts':k,'all_node_counts':[x['integer_counts'] for x in t['policy_nodes']]})
  ib=can({'eta_f64_bits':'3ff0000000000000','atoms':atoms});ck(label+':inputraw',files['calculation/'+pre+'/interval_input.json']==ib)
  interval=doc('calculation/'+pre+'/interval.json');intervals[label]=interval
  ck(label+':interval_pin',interval['input_sha256'],ident(ib)['sha256']);ck(label+':atomcounts',[interval['atom_count'],interval['total_count']],[len(atoms),8192])
  ck(label+':interval_scope',[interval['interval_for_declared_exact_inputs'],interval['input_provenance_verified'],interval['population_error_bound'],interval['production_adopted'],interval['candidate_accepted']],[True,False,None,False,False])
  ck(label+':endpoints',q(interval['ce_interval']['lower'])<=q(interval['ce_interval']['upper']))
  content={'schema':'fixed-uniform-canonical-path-content-v1','contexts':8,'paths_per_context':73,'denominator':584,'canonical_paths_sha256':ident(json.dumps(allpaths,separators=(',',':')).encode())['sha256'],'quality_means':[pair(x/584) for x in uniform],'incomplete_path_count':incomplete,'policy_counts_used_as_mu':False,'context_ids':[t['video_id'] for t in records]}
  ck(label+':content',doc('calculation/'+pre+'/content.json'),content)
  metrics[label]={'schema':'q3-observational-cohort-metrics.v1','contexts':rows,'fixed_mu_quality':[pair(sum(q(r['fixed_mu_quality'][m]) for r in rows)/8) for m in range(4)],'policy_weighted_quality':[pair(sum(q(r['policy_weighted_quality'][m]) for r in rows)/8) for m in range(4)],'expected_fee':pair(sum(q(r['expected_fee']) for r in rows)/8),'expected_reward':pair(sum(q(r['expected_reward']) for r in rows)/8),'incomplete_mass':sum(r['incomplete_mass'] for r in rows),'law_denominator':8192,'fixed_mu_denominator':584,'qualities_recomputed_from_saved_rational_fields_only':True,'natural_population_guarantee':False}
  cohorts[label]=records
 ck('cohort_metrics',doc('calculation/cohort_metrics.json'),metrics)
 ck('new_bundle_namespace',sorted(n for n in files if n.endswith('.payloads.bin')),sorted(x['name'] for x in new_bundles))
 ck('new_payload_bytes',sum(x['bytes'] for x in new_bundles),7272652)
 route=doc('calculation/route_checks.json');route_rows=[];terminal=[]
 for i,(a,b) in enumerate(zip(cohorts['seed_oldroute'],cohorts['seed_memory'])):
  ab,bb=bodies[('seed_oldroute',i)],bodies[('seed_memory',i)]
  row={'video_id':a['video_id'],'packet_index':i,'initial_h0_f32_hex':a['policy_nodes'][0]['state_f32_hex'],'memory_c_equals_fresh_old_h0':b['encoder_memory']['f32_hex']==a['policy_nodes'][0]['state_f32_hex'],'policy_nodes_equal_ignoring_added_memory_field':[{k:x for k,x in y.items() if k!='encoder_memory_f32_sha256'}==z for z,y in zip(a['policy_nodes'],b['policy_nodes'])],'canonical_paths_and_counts_equal':[x['path']==y['path'] and x['count']==y['count'] for x,y in zip(a['leaves'],b['leaves'])],'nontext_payload_bytes_equal':[ab[j]==bb[j] for j,p in enumerate(a['payloads']) if p['mode']!='text'],'root_text_payload_bytes_equal':[ab[j]==bb[j] for j in (0,4,13)]}
  route_rows.append(row)
  for branch in range(8):
   for x,sigma in enumerate((-1,1)):
    j=5+9*branch+x;ap,bp=a['payloads'][j],b['payloads'][j]
    terminal.append({'video_id':a['video_id'],'payload_index':j,'first_action':branch//2,'first_sigma':(-1,1)[branch%2],'last_sigma':sigma,'old_raw_hex':ab[j].hex(),'memory_raw_hex':bb[j].hex(),'old_sha256':ap['sha256'],'memory_sha256':bp['sha256'],'old_quality':ap['quality'],'memory_quality':bp['quality'],'raw_equal':ab[j]==bb[j]})
 ck('route_contexts',route['contexts'],route_rows);ck('route_terminal128',route['terminal_text'],terminal)
 isolation=all(x['memory_c_equals_fresh_old_h0'] and all(x['policy_nodes_equal_ignoring_added_memory_field']) and all(x['canonical_paths_and_counts_equal']) and all(x['nontext_payload_bytes_equal']) and all(x['root_text_payload_bytes_equal']) for x in route_rows)
 ck('route_isolation',route['all_route_isolation_checks_passed'],isolation);ck('reported_route',v['same_seed_route_isolation_checks_passed'],isolation)
 comparison=doc('calculation/comparison.json');summary={}
 for name,before,after in [('seed_oldroute_minus_accepted_oldroute','accepted_oldroute','seed_oldroute'),('seed_memory_minus_seed_oldroute','seed_oldroute','seed_memory'),('seed_memory_minus_accepted_oldroute','accepted_oldroute','seed_memory')]:
  row=comparison['comparisons'][name];lo=q(intervals[after]['ce_interval']['lower'])-q(intervals[before]['ce_interval']['upper']);hi=q(intervals[after]['ce_interval']['upper'])-q(intervals[before]['ce_interval']['lower']);margin=F(1,1<<32)
  ck(name+':direction',[row['before'],row['after']],[before,after])
  ck(name+':quantized',row['quantized_ce_difference'],{'lower':pair(lo),'upper':pair(hi)})
  ck(name+':unquantized',row['unquantized_ce_difference'],{'lower':pair(lo-margin),'upper':pair(hi+margin)})
  ck(name+':positive',row['strictly_positive_from_interval'],lo>margin);ck(name+':negative',row['strictly_negative_from_interval'],hi< -margin)
  for key in ['fixed_mu_quality','policy_weighted_quality']:ck(name+':'+key,row[key+'_difference'],[pair(q(y)-q(x)) for x,y in zip(metrics[before][key],metrics[after][key])])
  for key in ['expected_fee','expected_reward']:ck(name+':'+key,row[key+'_difference'],pair(q(metrics[after][key])-q(metrics[before][key])))
  summary[name]={'positive':lo>margin,'negative':hi< -margin,'fixed_mu_text_difference':row['fixed_mu_quality_difference'][0],'policy_text_difference':row['policy_weighted_quality_difference'][0],'expected_reward_difference':row['expected_reward_difference'],'expected_fee_difference':row['expected_fee_difference'],'quantized_interval':row['quantized_ce_difference'],'unquantized_interval':row['unquantized_ce_difference']}
 ck('comparison_in_verification',comparison,v['comparison']);ck('comparison_in_parent',comparison,parent['child_result']['comparison'])
 ck('not_selection',[comparison['candidate_selection_performed'],comparison['training_or_scientific_acceptance_performed'],comparison['search_or_solver_called'],comparison['confirmatory_unseen_test_claimed']],[False]*4)
 ck('parent_childbytes',parent['child_result']['child_bytes'],sum(len(b) for n,b in files.items() if n.startswith('calculation/')))
 ck('parent_childfiles',parent['child_result']['child_files'],53)
 report.update({'schema':'hepta.audit.ablation58-saved-data-reception.v1','complete':True,'directory':str(D),'files':58,'bytes':16217610,'outer_manifest':ident(files['ARTIFACT_MANIFEST.json']),'child_files':53,'child_manifest_entries':52,'new_observed_trees':8,'cached_tree_records':16,'new_bundles':new_bundles,'new_payload_segments':608,'new_payload_bytes':7272652,'cached_external_bundles':external,'Q3_external_memory_bundles_checked':8,'Q3_external_memory_segments_checked':608,'cached_numeric_files_exact':len(copied),'context_ids':[p['video_id'] for p in dev],'checkpoints':CP,'functional_models':ids,'saved_actor_nodes_checked':216,'saved_leaves_checked':1752,'same_seed_route_isolation_recomputed':isolation,'terminal_text_observations':128,'terminal_text_raw_changed':sum(not x['raw_equal'] for x in terminal),'comparisons':summary,'source_original_roles':43,'fresh_Q3_role_checks':old_fresh,'reported_parent_passed':parent['passed'],'reported_child_exit':phase['exit_code'],'reported_child_complete':phase['complete'],'reported_parent_elapsed_before_publication':parent['elapsed_before_publication'],'reported_aggregate_cpu':parent['aggregate_cpu_seconds'],'reported_resources':parent['observed_resources'],'reported_usage':parent['usage_before_publication'],'reported_child_stderr_bytes':len(files['child.stderr']),'current_accepted_model_unchanged':ids['seed_memory']['identity_sha256'],'scientific_acceptance_performed':False,'model_or_codec_executed':False,'codec_quality_rescored':False,'exp_log_or_interval_algorithm_reexecuted':False,'actor_reexecuted':False,'scope':'Complete saved bytes, exact rational field aggregation, represented F32 probability integerization and saved interval endpoint subtraction; no new model calculation.'})
try:
 main()
except Exception as e:
 report.update({'complete':False,'reader_error_type':type(e).__name__,'reader_error':str(e)})
 raise
finally:
 result={'count':len(C),'passed':bool(report.get('complete')) and all(x['pass'] for x in C),'checks':C}
 (R/'ABLATION58_SAVED_DATA_CHECKS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 report.update({'data_checks':len(C),'all_checks_passed':result['passed']})
 (R/'ABLATION58_SAVED_DATA_REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:x for k,x in report.items() if k not in ['new_bundles','cached_external_bundles','comparisons','functional_models','reported_usage','reported_resources']},ensure_ascii=False))
