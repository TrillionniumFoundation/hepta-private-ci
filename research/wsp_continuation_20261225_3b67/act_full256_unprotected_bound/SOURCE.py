"""Independent original-coordinate checks, plus fixed no-PRICE single-row bounds."""
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
import hashlib,io,json,math,os,resource,signal,sys,time,traceback,zipfile
PTH=Path(sys.argv[1]); PRAW=PTH.read_bytes(); P=json.loads(PRAW)
OUT=PTH.parent/'results_v1';OUT.mkdir(mode=0o700,exist_ok=False)
START,CPU=time.monotonic(),time.process_time();COUNTS=Counter()
R={'schema':'hepta.act-full256-independent-and-unprotected.v1','status':'running',
 'scope':{'new_unprotected_bounds':240,'new_QP':0,'new_LP':0,'new_model':0,'new_backward':0,
 'new_candidate':0,'new_native':0,'new_machine_parameter':0,'fresh_holdout':False,
 'bound_arithmetic':'exact rationals; ideal real affine ACT head',
 'no_PRICE_scope':'removes only the same-PRICE-ACT-response constraint; not a deployment permission',
 'classification':'single-row necessary bounds; no joint sufficiency or finite-F32 claim'},
 'checks':{},'summaries':[]}
resource.setrlimit(resource.RLIMIT_CPU,tuple(P['limits']['cpu_seconds']))
resource.setrlimit(resource.RLIMIT_AS,(P['limits']['memory_bytes'],)*2)
resource.setrlimit(resource.RLIMIT_FSIZE,(P['limits']['file_bytes'],)*2)
def timeout(s,f):raise TimeoutError('fixed budget signal '+str(s))
signal.signal(signal.SIGXCPU,timeout);signal.signal(signal.SIGALRM,timeout);signal.alarm(P['limits']['wall_seconds'])
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def sha(q):return pin(Path(q).read_bytes())
def FQ(v):
 if isinstance(v,dict):return F(int(v['numerator']),int(v['denominator']))
 return F(v)
def enc(v):
 if isinstance(v,F):return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
 if isinstance(v,dict):return {str(k):enc(x) for k,x in v.items()}
 if isinstance(v,(list,tuple)):return [enc(x) for x in v]
 return v
def save(n,v):
 b=(json.dumps(enc(v),sort_keys=True,indent=2,allow_nan=False)+'\n').encode();q=OUT/n
 with q.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def dot(a,b):
 assert len(a)==len(b)
 return sum(x*y for x,y in zip(a,b))
def integral(v):
 d=math.lcm(*(x.denominator for x in v));n=[int(x*d) for x in v]
 assert [F(x,d) for x in n]==v
 return n,d
def sqrt80(q):
 assert q>=0;k=math.isqrt((q.numerator<<160)//q.denominator)
 lo,hi=F(k,1<<80),F(k+1,1<<80);assert lo*lo<=q<hi*hi
 COUNTS['sqrt80_enclosures']+=1
 return {'lower':lo,'upper':hi,'approximate':math.sqrt(float(q))}
def closed_distance(g,lo,hi):
 p=g
 if lo is not None and p<lo:p=lo
 if hi is not None and p>hi:p=hi
 return p,abs(p-g)
def bounds_interval(task,target):
 if task=='raw_only':return (F(),None,False) if target==0 else (None,F(),True)
 if target==0:return LOW,10*T,False
 return -10*T,(HIGH if task=='ideal_v2_only' else F()),True
def original_error(task,o):
 rb=o['raw_action']!=o['target'];name=o['recommendation']
 assert name in ('RESEARCH_ONLY_ACT_CANDIDATE','ESCALATE_RESEARCH_ONLY')
 vb=(0 if name=='RESEARCH_ONLY_ACT_CANDIDATE' else 1)!=o['target']
 return rb if task=='raw_only' else vb if task=='ideal_v2_only' else rb or vb
def verify_all_inputs():
 assert pin(PTH.read_bytes())==pin(PRAW)
 assert sha(__file__)==P['source']
 for n,v in P['inputs'].items():assert sha(v['path'])==v['identity'],n
 return True
try:
 assert P['schema']=='hepta.act-full256-independent-and-unprotected.protocol.v1'
 verify_all_inputs();R['input_pins']={k:v['identity'] for k,v in P['inputs'].items()}
 docs={n:json.loads(Path(v['path']).read_bytes()) for n,v in P['inputs'].items() if v.get('format')=='json'}
 archive=Path(P['inputs']['lower_archive']['path']).read_bytes();z=zipfile.ZipFile(io.BytesIO(archive))
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==61
 cm=json.loads(z.read('COLLECTION_MANIFEST.json'))
 assert set(z.namelist())==set(cm['members'])|{'COLLECTION_MANIFEST.json'}
 for n,v in cm['members'].items():assert pin(z.read(n))==v
 def J(n):return json.loads(z.read('results_q1/'+n))
 def JL(n):return [json.loads(line) for line in z.read('results_q1/'+n).splitlines()]
 old=J('RESULT.json');assert old['status']=='completed_exact_necessary_bounds' and old['completed']
 assert pin(z.read('results_q1/RESULT.json'))==P['expected_lower_result']
 assert old['source']==pin(z.read('SOURCE.py')) and old['protocol']==pin(z.read('PROTOCOL.json'))
 pp=json.loads(z.read('PROTOCOL.json'))
 for n,v in pp['inputs'].items():assert v['identity']==P['inputs'][n]['identity']
 assert old['inputs_unchanged_verified'] and len(old['after_input_results'])==12
 assert all(r['verified'] for r in old['after_input_results'])
 R['checks']['lower_archive_60_payloads_and_12_input_identities']=True
 s,a,noop=docs['structure'],docs['anchors'],docs['noop_result']
 assert a['structure']==P['inputs']['structure']['identity']
 ra=docs['root_audit_result'];assert ra['passed'] and ra['inputs_unchanged']
 assert ra['rank_proof']['integer_Gram_rebuilt_from_F32'] and ra['rank_proof']['rank_K']==72
 assert ra['rank_proof']['rank_PRICE']==32 and ra['rank_proof']['determinant_mod_prime']==41083
 K=s['primitive_K'];sc=[FQ(x) for x in s['row_scales']]
 assert len(K)==72 and all(len(k)==256 and all(type(x)is int for x in k) for k in K)
 assert len(sc)==72 and all(x>0 for x in sc)
 G=[[dot(K[i],K[j]) for j in range(32)] for i in range(32)]
 sy=J('PRICE_SYSTEM.private.json');assert G==sy['primitive_Gram']
 assert G==[r[:32] for r in a['gram']['gram'][:32]]
 COUNTS['original_PRICE_Gram_entries']=1024
 sols=JL('PRICE_SOLVED_RHS.private.jsonl');assert len(sols)==42
 Z=[[int(x) for x in r['Z']] for r in sols]
 assert [r['rhs_index'] for r in sols]==list(range(42)) and all(len(r)==32 for r in Z)
 D=int(J('PRICE_SOLUTION_SUMMARY.json')['determinant']);assert D>0
 V=[FQ(x) for x in s['old_v']];refs=a['references'];assert len(refs)==2
 rhs=[[dot(K[i],K[32+j]) for i in range(32)] for j in range(40)]
 scales=[1]*40
 for ref in refs:
  c=[FQ(x) for x in ref['center_v']];ns,den=integral([dot(k,[v-w for v,w in zip(V,c)]) for k in K[:32]])
  rhs.append(ns);scales.append(den)
 assert rhs==sy['integer_RHS'] and scales==[int(x) for x in sy['RHS_scales']]
 for j in range(42):
  for i in range(32):assert dot(G[i],Z[j])==D*rhs[j][i];COUNTS['original_Gram_RHS_residuals']+=1
 projected=[]
 for j in range(40):
  r=[D*K[32+j][c]-sum(K[i][c]*Z[j][i] for i in range(32)) for c in range(256)]
  for k in K[:32]:assert dot(k,r)==0;COUNTS['original256_projected_PRICE_residuals']+=1
  projected.append(r)
 M=[]
 for i in range(40):
  mr=J('M_ROW_'+str(i).zfill(2)+'.private.json');assert mr['global_index']==32+i
  assert int(mr['common_denominator'])==D and FQ(mr['row_scale'])==sc[32+i]
  row=[]
  for j in range(40):
   value=sc[32+i]*sc[32+j]*F(dot(projected[i],projected[j]),D*D)
   assert value==FQ(mr['real_M_row'][j]);COUNTS['original256_Schur_inner_products']+=1;row.append(value)
  assert row[i]>0;M.append(row)
 R['checks']['independent_original256_Gram_RHS_projector_Schur']=True
 T,LOW,HIGH=(FQ(s[k]) for k in ['temperature','frozen_threshold_low','frozen_threshold_high'])
 assert T==F(2753449,1024) and 0<LOW<HIGH<10*T
 base=[FQ(v) for v in s['saved_rounded_base_gaps']];targets=s['targets']
 for i in range(72):assert base[i]+sc[i]*dot(K[i],V)==FQ(s['inherited_ideal_child_gaps'][i])
 ob=noop['v2_observations'];assert len(ob)==72 and [r['index'] for r in ob]==list(range(72))
 assert targets[32:]==[r['target'] for r in ob[32:]]
 inherited=JL('ROW_BOUNDS.private.jsonl');by={(r['reference'],r['task'],r['global_index']):r for r in inherited}
 assert len(by)==len(inherited)==240
 old_summaries={(r['reference'],r['task']):r for r in old['task_summaries']};assert len(old_summaries)==6
 unprotected=[];ratios=[]
 for j in range(40):
  norm=sc[32+j]**2*dot(K[32+j],K[32+j]);ratio=M[j][j]/norm
  assert 0<ratio<=1
  ratios.append({'index':32+j,'projected_squared_norm_over_original_squared_norm':ratio,
   'projected_norm_over_original_norm':sqrt80(ratio)})
 LIMIT=FQ(pp['old_ideal_limit']);assert LIMIT==F(5764607523034235,1152921504606846976)
 for ri,ref in enumerate(refs):
  name=ref['name'];c=[FQ(x) for x in ref['center_v']]
  E,N,R2=(FQ(ref[k]) for k in ['perpendicular_residue_squared','reference_squared','old_ideal_layer_radius_squared'])
  assert E>=0 and N>0 and R2==LIMIT*LIMIT*N
  displacement_nums=[sum(K[i][q]*Z[40+ri][i] for i in range(32)) for q in range(256)]
  displacement=[F(n,D*scales[40+ri]) for n in displacement_nums]
  center=[v+d for v,d in zip(c,displacement)]
  for i in range(32):
   assert dot(K[i],displacement_nums)==D*rhs[40+ri][i]
   COUNTS['original256_center_PRICE_residuals']+=1
  cost=E+dot(displacement,displacement)/2;stored=J('CENTER_'+str(ri)+'.private.json')
  assert [FQ(x) for x in stored['center_v']]==center
  assert [FQ(x) for x in stored['PRICE_displacement']]==displacement
  assert FQ(stored['PRICE_cost_C'])==cost and FQ(stored['reference_squared_N'])==N
  assert FQ(stored['old_radius_squared'])==R2
  cn,cd=integral(center);rn,rd=integral(c)
  gp=[base[i]+sc[i]*F(dot(K[i],cn),cd) for i in range(32,72)]
  gu=[base[i]+sc[i]*F(dot(K[i],rn),rd) for i in range(32,72)]
  assert gp==[FQ(x) for x in stored['gbar_ACT40']]
  for task in ['raw_only','ideal_v2_only','raw_and_ideal_v2']:
   current=[];protected_values=[]
   for j in range(40):
    i=32+j;lo,hi,upper_open=bounds_interval(task,targets[i]);p,dist=closed_distance(gp[j],lo,hi)
    bp=cost+dist*dist/(2*M[j][j]);strict=upper_open and p==hi
    excluded=bp>R2 or (bp==R2 and strict);err=original_error(task,ob[i])
    r=by[(name,task,i)]
    assert FQ(r['single_row_closed_minimum_squared'])==bp
    assert FQ(r['necessary_relative_squared'])==bp/N
    assert FQ(r['projected_reference_gap'])==gp[j] and FQ(r['projected_row_norm_squared'])==M[j][j]
    assert FQ(r['distance_to_closed_interval'])==dist and FQ(r['nearest_closed_gap'])==p
    assert r['original_target_has_strict_inequality_at_this_bound']==strict
    assert r['excluded_from_old_ideal_budget']==excluded and r['original_actual_target_error']==err
    assert r['original_requirement_implies_strict_outer_upper']==upper_open
    assert (None if r['outer_closed_interval']['lower'] is None else FQ(r['outer_closed_interval']['lower']))==lo
    assert (None if r['outer_closed_interval']['upper'] is None else FQ(r['outer_closed_interval']['upper']))==hi
    assert ob[i]['raw_action']==r['original_raw_action'] and ob[i]['recommendation']==r['original_research_recommendation']
    COUNTS['protected_rows_independently_verified']+=1
    protected_values.append((bp,strict,i))
    # A genuinely new bound: omit all PRICE equalities and use the full row norm.
    pu,du=closed_distance(gu[j],lo,hi);hnorm=sc[i]**2*dot(K[i],K[i])
    bu=E+du*du/(2*hnorm);su=upper_open and pu==hi
    eu=bu>R2 or (bu==R2 and su)
    assert bp>=bu,'adding PRICE constraints cannot decrease the closed minimum'
    row={'reference':name,'task':task,'index':i,'target':targets[i],
     'original_actual_target_error':err,'unprotected_reference_gap':gu[j],
     'interval_lower':lo,'interval_upper':hi,'original_requires_strict_upper':upper_open,
     'nearest_closed_gap':pu,'unprotected_row_norm_squared':hnorm,'unprotected_cost_E':E,
     'unprotected_closed_single_row_minimum_squared':bu,'unprotected_minimum_is_strict_for_original_target':su,
     'unprotected_necessary_relative_squared':bu/N,'unprotected_necessary_relative':sqrt80(bu/N),
     'unprotected_excluded_from_old_ideal_budget':eu,
     'protected_closed_single_row_minimum_squared':bp,'protected_is_no_smaller':True,
     'old_radius_squared':R2,'reference_squared':N}
    current.append(row);unprotected.append(row);COUNTS['new_unprotected_single_row_bounds']+=1
   oldsummary=old_summaries[(name,task)];mx=max(v[0] for v in protected_values)
   assert FQ(oldsummary['task_necessary_squared_lower_bound'])==max(cost,mx)
   assert oldsummary['maximizing_row_indices']==[i for b,st,i in protected_values if b==mx]
   assert oldsummary['original_error_indices']==[r['index'] for r in current if r['original_actual_target_error']]
   errors=[r for r in current if r['original_actual_target_error']];assert len(errors)==(40 if task=='raw_and_ideal_v2' else 20)
   hardest=max(r['unprotected_closed_single_row_minimum_squared'] for r in current)
   easiest_error=min(r['unprotected_closed_single_row_minimum_squared'] for r in errors)
   witnesses=[r for r in current if r['unprotected_closed_single_row_minimum_squared']==hardest]
   strict_hardest=any(r['unprotected_minimum_is_strict_for_original_target'] for r in witnesses)
   summary={'reference':name,'task':task,'original_errors':len(errors),
    'excluded_original_error_indices':[r['index'] for r in errors if r['unprotected_excluded_from_old_ideal_budget']],
    'not_excluded_original_error_indices':[r['index'] for r in errors if not r['unprotected_excluded_from_old_ideal_budget']],
    'all_original_errors_individually_excluded':all(r['unprotected_excluded_from_old_ideal_budget'] for r in errors),
    'minimum_necessary_L_among_original_errors':sqrt80(easiest_error/N),
    'maximum_necessary_L_among_original_errors':sqrt80(max(r['unprotected_closed_single_row_minimum_squared'] for r in errors)/N),
    'max_single_row_necessary_L_for_all_rows':sqrt80(hardest/N),
    'maximizing_rows':[r['index'] for r in witnesses],'max_bound_is_strict':strict_hardest,
    'all_rows_necessary_bound_excludes_old_budget':hardest>R2 or (hardest==R2 and strict_hardest),
    'old_ideal_L':LIMIT,'protected_max_single_row_necessary_L':sqrt80(mx/N),
    'no_joint_sufficiency_or_machine_bound_claim':True}
   R['summaries'].append(summary)
 assert COUNTS['new_unprotected_single_row_bounds']==COUNTS['protected_rows_independently_verified']==240
 assert COUNTS['original_Gram_RHS_residuals']==1344
 assert COUNTS['original256_projected_PRICE_residuals']==1280
 assert COUNTS['original256_Schur_inner_products']==1600
 assert COUNTS['original256_center_PRICE_residuals']==64
 R['rows_file']=save('UNPROTECTED_ROWS.private.json',unprotected)
 R['projection_ratios_file']=save('PROJECTION_RATIOS.private.json',ratios)
 R['checks']['all240_protected_bounds_and_6_maxima']=True
 R['checks']['all240_unprotected_bounds_ordered_below_protected']=True
 R['status']='completed_exact_independent_checks_and_unprotected_bounds'
except BaseException as e:
 R.update(status='failed_or_partial_preserved',error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
 raise
finally:
 signal.alarm(0)
 try:R['inputs_unchanged']=verify_all_inputs()
 except BaseException as e:R['inputs_unchanged']=False;R['input_failure']=str(e)
 if not R['inputs_unchanged']:R['status']='failed_or_partial_preserved'
 R['counts']=dict(COUNTS);R['wall_seconds']=time.monotonic()-START;R['cpu_seconds']=time.process_time()-CPU
 R['source']=P['source'];R['protocol']=pin(PRAW)
 R['resources']={'max_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
  'getrlimit_CPU':resource.getrlimit(resource.RLIMIT_CPU),'getrlimit_AS':resource.getrlimit(resource.RLIMIT_AS),
  'getrlimit_FSIZE':resource.getrlimit(resource.RLIMIT_FSIZE)}
 save('RESULT.json',R)
 print(json.dumps({'status':R['status'],'wall_seconds':R['wall_seconds'],'counts':R['counts']}),flush=True)
