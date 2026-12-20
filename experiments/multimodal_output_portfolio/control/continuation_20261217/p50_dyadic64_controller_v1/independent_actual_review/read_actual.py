"""Independent saved JSON/Fraction review; never imports or calls the controller."""
import hashlib,json,pathlib,resource,signal,time
from fractions import Fraction as F
ROOT=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp/p50_dyadic64_controller_v1/actual_local_one')
OUT=pathlib.Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/dyadic64_actual_independent_v1')
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));signal.alarm(40)
START=time.monotonic();CHECKS=[];RAW={};PINS={}
def ck(name,passed):
 CHECKS.append({'name':name,'passed':bool(passed)})
 if not passed:raise ValueError(name)
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def read(path,expected=None):
 path=pathlib.Path(path);b=path.read_bytes();i=ident(b)
 if expected:ck('bytes identity '+path.name,i=={k:expected[k] for k in i})
 RAW[str(path)]=b;PINS[str(path)]=i
 return json.loads(b)
def f(x):
 if isinstance(x,dict):x=[x['numerator'],x['denominator']]
 assert isinstance(x,list) and len(x)==2 and int(x[1])>0
 return F(int(x[0]),int(x[1]))
def pp(x):return [str(x.numerator),str(x.denominator)]
def canon(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
M=read(ROOT/'ARTIFACT_MANIFEST.json')
ck('exact7 namespace',{x.name for x in ROOT.iterdir()}=={r['name'] for r in M['files']}|{'ARTIFACT_MANIFEST.json'})
ck('complete manifest',M['complete'] and len(M['files'])==6 and M['manifest_excludes_itself'] and M['status']=='VERIFIED_DYADIC64_SAVED_LAWS')
O={}
for row in M['files']:
 b=(ROOT/row['name']).read_bytes();ck('manifest '+row['name'],ident(b)=={k:row[k] for k in ['bytes','sha256','git_blob']});RAW[str(ROOT/row['name'])]=b;PINS[str(ROOT/row['name'])]=ident(b)
 if row['name'].endswith('.json'):O[row['name']]=json.loads(b)
C,A,S,R,I=[O[x] for x in ['CONTROLLER.json','AUDIT.json','SYNTHETIC.json','RECEIPT.json','input.original.json']]
ck('source final pin',PINS[str(ROOT/'source.original.py')]['git_blob']=='88071665c31c0f1c77e2c75dcc09503e9dd40dff' and R['source']==PINS[str(ROOT/'source.original.py')])
ck('input final pin',PINS[str(ROOT/'input.original.json')]['git_blob']=='39a61a89bf5835be5bcf373d5c95eda8e33b10eb' and R['input']==PINS[str(ROOT/'input.original.json')])
ck('receipt own completion',R['status']==A['status']==M['status'] and R['complete_verification_before_receipt'] and R['reason'] is None and not R['cgroup_limit_claimed'])
ck('counter phases',A['checks']==743178 and R['checks']==743179)
D={}
for role,pin in I['files'].items():
 if role=='archive':
  b=pathlib.Path(pin['path']).read_bytes();ck('archive whole identity',ident(b)=={k:pin[k] for k in ['bytes','sha256','git_blob']});RAW[pin['path']]=b;PINS[pin['path']]=ident(b)
 else:D[role]=read(pin['path'],pin)
ck('12 input bindings',len(I['files'])==12 and C['input_binding']=={k:{j:v[j] for j in ['bytes','sha256','git_blob']} for k,v in I['files'].items()})
x=dict(C);cid=x.pop('controller_id');ck('plan content id',hashlib.sha256(canon(x)).hexdigest()==cid)
ck('677d domain only',C['generator_checkpoint_sha256']==I['current_checkpoint']=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8' and C['original_floor_checkpoint_sha256']==I['floor_checkpoint']=='95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2')
ck('randomness premise retained',C['entropy_contract']==A['random_source_contract']==D['dyadic_plan']['random_source'] and not C['live_model_validation_performed'] and not C['runtime_source_cost_and_live_completion_verified'] and not S['uniformity_or_live_cost_validated'] and C['new_real_entropy_or_model_calls']==R['RNG_or_entropy_source_calls']==S['random_trials']==0)
ck('no general g NN or new55 claims',not A['general_recursive_NDU_or_shared_NN_realization_claimed'] and not A['new_checkpoint_bound_transfer_claimed'] and not A['seed_conditional_floors_claimed'])
maps={d:D[k] for d,k in [('public_history','public_mapping'),('actor_feature','feature_mapping')]};GRID=1<<192
ck('cache grid center',D['exp_cache']['grid_bits']==192 and all(m['center_q32_raw']==D['exp_cache']['center_q32_raw'] for m in maps.values()))
cache={x['reward_q32_raw']:[F(int(x['lower_grid_integer']),GRID),F(int(x['upper_grid_integer']),GRID)] for x in D['exp_cache']['rows']}
catalog={(x['domain'],x['context']):{a['id']:a for a in x['columns'] if a['kind']=='policy'} for x in D['catalog']['roots']}
features={(x['context'],x['node']):x for x in D['feature_report']['nodes']}
audit={(x['domain'],x['context_for_audit_only']):x for x in A['roots']}
exact={(x['domain'],x['context_for_audit_only']):x for x in A['original_exact_mixture_evidence']['roots']}
declared={(x['domain'],x['context_for_audit_only']):x for x in D['dyadic_plan']['root_rows']}
DOMAINS=['public_history','actor_feature'];SCENARIOS=['successful_uniform_word','arbitrary_preaction_reported_errors']
ck('16 actual roots',len(audit)==len(exact)==len(declared)==16 and set(audit)=={(d,c) for d in DOMAINS for c in range(8)})
def occupancy(counts,label):
 ck('nine rows '+label,len(counts)==9);u=[]
 for n,cs in enumerate(counts):
  ck('P50 '+label+':'+str(n),len(cs)==5 and all(type(k)is int and 1<=k<=10 for k in cs) and sum(cs)==16 and all(2*cs[i]+cs[j]<=22 for i in range(5) for j in range(5) if i!=j))
  reach=F(1) if n==0 else F(counts[0][(n-1)//2],32);u.extend(reach*F(k,16) for k in cs)
 return u
def rv(row,u,c):
 assert all(c*45<=i<(c+1)*45 for i,_,_ in row['terms'])
 return sum((F(int(n),int(d))*u[i-c*45] for i,n,d in row['terms']),F())
def metrics(mapping,u,c):
 leaves=mapping['leaves'][c*73:(c+1)*73];ps=[f(x['chance'])*u[x['variable']-45*c] for x in leaves]
 qs=[sum((p*f(x['quality'][j]) for p,x in zip(ps,leaves)),F()) for j in range(4)]
 cs=[sum((p*cache[x['reward_q32_raw']][j] for p,x in zip(ps,leaves)),F()) for j in range(2)]
 return ps,qs,cs
roots=[];totals={d:{s:[F(),F()] for s in SCENARIOS} for d in DOMAINS};orig={d:[F(),F()] for d in DOMAINS};deltas={d:{s:F() for s in SCENARIOS} for d in DOMAINS};byindex={}
for d in DOMAINS:
 for c in range(8):
  a=audit[d,c];e=exact[d,c];r=C['domains'][d][a['root_public_key']];byindex[d,c]=r;mapping=maps[d];label=d+':'+str(c);cols=r['columns'];parts=[]
  ck('root identity '+label,e['root_public_key']==a['root_public_key']==declared[d,c]['root_public_key'] and len(cols) in [1,2])
  for j,col in enumerate(cols):
   ck('column identity '+label+':'+str(j),col['counts']==catalog[d,c][col['id']]['counts'] and col['id']==e['members'][j]['column_id']);parts.append(occupancy(col['counts'],label+':'+str(j)))
  for n,obs in enumerate(r['observations']):
   expected=features[c,n]['feature_hex'] if d=='actor_feature' else features[c,n]['public_sha256']
   ck('observation '+label+':'+str(n),(obs if d=='actor_feature' else hashlib.sha256(bytes.fromhex(obs)).hexdigest())==expected)
  pstar=f(a['original_exact_probability_A']);p=f(r['success_probability_A']);ks=list(map(f,a['original_kappa']))
  ck('old exact weights '+label,pstar==F(int(r['original_exact_integer_weights'][0]),int(r['original_exact_denominator']))==f(e['members'][0]['weight']))
  if len(cols)==2:
   th=(pstar.numerator*(1<<64)+pstar.denominator-1)//pstar.denominator
   ck('ceil threshold '+label,0<th<1<<64 and p==F(th,1<<64) and pstar<=p<pstar+F(1,1<<64) and r['threshold_u32']==[th>>32,th&((1<<32)-1)]==a['threshold_u32'])
  else:ck('one column no word '+label,pstar==p==1 and r['threshold_u32'] is None)
  ck('source call cap '+label,r['source_call_cap']==int(len(cols)==2) and f(r['error_probability_A'])==1)
  cm=[metrics(mapping,u,c) for u in parts]
  if len(cols)==2:
   low,high=F(),F(1)
   for m in range(4):
    slope=cm[0][1][m]-cm[1][1][m];rhs=ks[m]-cm[1][1][m]
    if slope>0:low=max(low,rhs/slope)
    elif slope<0:high=min(high,rhs/slope)
    else:ck('constant floor '+label+':'+str(m),rhs<=0)
   ck('feasible full segment '+label,low==pstar and high==1);ck('cost order '+label,cm[0][2][0]>cm[1][2][1])
  ow=[pstar,1-pstar] if len(cols)==2 else [F(1)];ou=[sum((w*u[j] for w,u in zip(ow,parts)),F()) for j in range(45)];_,oq,oc=metrics(mapping,ou,c)
  ck('old cost and quality '+label,[pp(x) for x in oc]==e['cost_interval'] and [pp(x) for x in oq]==e['quality'])
  for j in range(2):orig[d][j]+=oc[j]/8
  reported={}
  for scenario,pa in [(SCENARIOS[0],p),(SCENARIOS[1],F(1))]:
   law=a['laws'][scenario];ws=[pa,1-pa] if len(cols)==2 else [F(1)];u=[sum((w*v[j] for w,v in zip(ws,parts)),F()) for j in range(45)];ps,qs,costs=metrics(mapping,u,c);tag=label+':'+scenario
   ck('all45 occupancy '+tag,[pp(x) for x in u]==law['occupancy'] and all(x>0 for x in u))
   for k,row in enumerate(mapping['equalities']):
    if row['terms'] and row['terms'][0][0]//45==c:ck('E '+tag+':'+str(k),rv(row,u,c)==f(row['rhs']))
   for k,row in enumerate(mapping['greater_equal_inequalities']):
    if row['terms'] and row['terms'][0][0]//45==c:ck('F '+tag+':'+str(k),rv(row,u,c)>=f(row['rhs']))
   ck('full73 positive law '+tag,len(ps)==73 and sum(ps,F())==1 and all(x>0 for x in ps) and [pp(x) for x in ps]==law['leaf_probabilities_in_original_order'])
   ck('all4 means floors '+tag,[pp(x) for x in qs]==law['quality'] and [pp(x-k) for x,k in zip(qs,ks)]==law['quality_slack'] and all(x>=k for x,k in zip(qs,ks)))
   ck('cached cost '+tag,[pp(x) for x in costs]==law['cost_interval'])
   ck('unconditional prior '+tag,law['mass']==['1','1'] and law['original_context_prior']==['1','8'])
   post=[]
   for n in range(9):
    reach=sum(u[5*n:5*n+5],F());pw=[w*sum(v[5*n:5*n+5],F())/reach for w,v in zip(ws,parts)];bh=[v/reach for v in u[5*n:5*n+5]]
    ck('posterior '+tag+':'+str(n),[pp(x) for x in pw]==law['posterior_behaviorization'][n]['posterior_column_weights'] and [pp(x) for x in bh]==law['posterior_behaviorization'][n]['behavioral_action_probabilities'] and all(sum((w*F(col['counts'][n][j],16) for w,col in zip(pw,cols)),F())==bh[j] for j in range(5)))
    ck('P50 homogeneous '+tag+':'+str(n),all(F(1,16)<=x<=F(10,16) for x in bh) and all(2*bh[i]+bh[j]<=F(22,16) for i in range(5) for j in range(5) if i!=j));post.append((pw,bh))
   for n in range(9):
    for j in range(n):
     if r['observations'][n]==r['observations'][j]:ck('alias '+tag+':'+str(j)+':'+str(n),post[n]==post[j])
   for j in range(2):totals[d][scenario][j]+=costs[j]/8
   deltas[d][scenario]+=(pa-pstar)*(cm[0][2][1]-cm[1][2][0])/8 if len(cols)==2 else F()
   reported[scenario]={'quality_slack':[pp(x-k) for x,k in zip(qs,ks)],'cost_interval':[pp(x) for x in costs]}
  roots.append({'domain':d,'context':c,'columns':len(cols),'pstar':pp(pstar),'p64':pp(p),'source_call_cap':r['source_call_cap'],'laws':reported})
net={};old_upper=f(D['baseline_interval']['ce_interval']['upper'])
for d in DOMAINS:
 ck('old global costs '+d,[pp(x) for x in orig[d]]==A['original_exact_mixture_evidence']['global_cost_intervals'][d])
 net[d]={};L=orig[d][0];ce=f(D['ce_translation']['domains'][d]['CE_interval'][0]);ck('positive reference cost '+d,L>0)
 for s in SCENARIOS:
  row=A['net_CE_bounds_no_new_log'][d][s];delta=deltas[d][s];loss=delta/L;new=ce-loss;gain=new-old_upper
  expected={'true_cost_increase_bound':delta,'CE_loss_bound_delta_over_L':loss,'new_CE_lower':new,'gain_lower_vs_saved_old_upper':gain,'strict_additional_fee_ceiling_after_Q32':gain-F(1,1<<32),'strict_additional_fee_ceiling_with_requantization':gain-F(1,1<<31)}
  for k,v in expected.items():ck('net exact '+d+':'+s+':'+k,pp(v)==row[k])
  ck('cost average '+d+':'+s,[pp(x) for x in totals[d][s]]==row['global_cost_interval'])
  ck('fee one32 sufficient '+d+':'+s,gain-F(1,32)-F(1,1<<31)>0 and row['actual_fee'] is None and not row['actual_new_sampler_or_model_verified'])
  net[d][s]={**{k:pp(v) for k,v in expected.items()},'gain_approx':float(gain),'margin_after_fee_and_two_Q32':pp(gain-F(1,32)-F(1,1<<31))}
events=[];words=[];fallback=[];signed=[];negative=[]
for di,d in enumerate(DOMAINS):
 for c in range(8):
  r=byindex[d,c];two=len(r['columns'])==2;th=None if not two else (r['threshold_u32'][0]<<32)+r['threshold_u32'][1]
  if two:
   for v in sorted({0,th-1,th,min(th+1,(1<<64)-1),(1<<63)-1,1<<63,(1<<64)-1}):words.append([di,c,str(v),str(v if v<1<<63 else v-(1<<64)),0 if v<th else 1])
  cases=[(1,0,0),(2,0,0),(3,0,0),(0,-1,0),(0,0,-1),(0,1<<32,0),(0,0,1<<32),(0,True,0),(False,0,0),(-1,0,0),(4,0,0),(None,0,0),(0,'0',0)]
  for ix,(status,hi,lo) in enumerate(cases):fallback.append([di,c,str(status),str(hi),str(lo),'NOT_REQUIRED' if not two else ['REPORTED_ERROR','TIMEOUT','INCOMPLETE'][ix] if ix<3 else 'MALFORMED_SOURCE_RESULT'])
  for value in [-(1<<63)-1,1<<63,True,'0']:signed.append([di,c,str(value),'MALFORMED_SOURCE_RESULT' if two else 'NOT_REQUIRED'])
  for j,col in enumerate(r['columns']):
   for n,cs in enumerate(col['counts']):
    left=0
    for action,k in enumerate(cs):
     for ticket in sorted({left,left+k-1}):events.append([di,c,j,n,action,ticket])
     left+=k
  negative+=['wrong_observation','invalid_action_ticket','invalid_action_ticket','invalid_action_ticket','wrong_plan_state','terminal_reuse']
 negative+=['unknown_root_is_not_fallback']
negative+=['plan_identity_tamper']
for name,expected in [('boundary_events',events),('word_boundary_cases',words),('reported_error_or_malformed_fallback_cases',fallback),('malformed_signed_word_fallback_cases',signed),('negative_cases',negative)]:ck('functional saved evidence '+name,S[name]==expected)
ck('functional event counts',len(events)==1533 and len(words)==42 and len(fallback)==208 and len(signed)==64 and len(negative)==99)
for path,b in RAW.items():ck('input unchanged '+path,pathlib.Path(path).read_bytes()==b)
report={'schema':'hepta.p50.dyadic64.actual-independent-saved-review.v1','passed':True,'inputs':PINS,'checks':CHECKS,'total_checks':len(CHECKS),'roots':roots,'net_bounds':net,'complete_laws':32,'original_floor_checks':128,'used_columns':sum(x['columns'] for x in roots),'nontrivial_mixture_roots':sum(x['columns']==2 for x in roots),'functional_records':{'action_boundaries':len(events),'word_boundaries':len(words),'source_error_or_malformed':len(fallback),'signed_malformed':len(signed),'negative_labels':len(negative)},'count_phases':{'audit':A['checks'],'receipt':R['checks'],'expected_after_final_namespace_check':R['checks']+1,'external_stdout_independently_read':False},'scope':{'original_controller_imports_or_calls':0,'new_model_solver_DP_LP_exp_log_random_remote_calls':0,'new_candidates':0,'raw_original_XZ_decoded_again':False,'archive_whole_SHA_verified':True,'qualities_and_costs_use_pinned_saved_mapping_cache':True,'no_general_recursive_NDU_claim':True,'no_shared115_weight_realization_claim':True,'no_new55_bound_transfer':True,'uniform_entropy_law_is_assumption':True,'physical_and_action_kernel_conditioning_is_assumption':True,'runtime_fee_assumption_not_measured':True,'negative_function_cases_are_saved_labels_not_reexecutions':True,'fallback_text_types_require_frozen_source_case_order':True},'wall_before_publication':time.monotonic()-START}
OUT.mkdir(parents=True,exist_ok=True);raw=canon(report);assert len(raw)<4<<20
with (OUT/'REPORT.json').open('xb') as z:z.write(raw)
print(json.dumps({'passed':True,'checks':len(CHECKS),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'roots':len(roots),'laws':32,'net':net},separators=(',',':')))
