"""Independent reception of saved strict-head output; no project/kernel import."""
import json, hashlib, io, zipfile, struct, math
from fractions import Fraction as F
from decimal import Decimal, localcontext
from pathlib import Path

BASE=Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/continuous_policy_shared90_endpoint_repair_strict_real_v1')
OUT=BASE/'actual_one'
CHECKS=0
def check(x,label):
 global CHECKS
 CHECKS+=1
 if not x: raise AssertionError(label)
def read(p): return json.loads(Path(p).read_bytes())
def rawpin(p):
 b=Path(p).read_bytes()
 return {'name':Path(p).name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def f(x):
 check(type(x)is list and len(x)==2 and all(type(v)is str for v in x),'rational shape')
 y=F(int(x[0]),int(x[1]));check([str(y.numerator),str(y.denominator)]==x,'canonical rational');return y
def iv(x):
 check(set(x)=={'lo','hi'},'interval fields')
 a,b=f(x['lo']),f(x['hi']);check(a<=b,'ordered interval');return a,b
def add(xs): return sum((x[0] for x in xs),F()),sum((x[1] for x in xs),F())
S=1<<128
def outward(x,lo=F(0),hi=F(1)):
 a,b=x
 return max(lo,F((a*S).__floor__(),S)),min(hi,F((b*S).__ceil__(),S))
def eqiv(saved,expected,label): check(iv(saved)==expected,label)
def exact32(word): return F.from_float(struct.unpack('<f',word)[0])
def packrat(x): return [str(x.numerator),str(x.denominator)]
def packiv(x): return {'lo':packrat(x[0]),'hi':packrat(x[1])}
def dec(x):
 with localcontext() as c:
  c.prec=42
  return str(Decimal(x.numerator)/Decimal(x.denominator))
def classify(x): return 'pass' if x[0]>=0 else 'fail' if x[1]<0 else 'unresolved'
def ordering(x): return 'strictly_positive' if x[0]>0 else 'strictly_negative' if x[1]<0 else 'exactly_zero' if x==(0,0) else 'overlap_or_zero_not_separated'
def aggregate(saved,values,weights,profile,normalized=False):
 total=add(weights);check(total[0]>0,'positive aggregate mass')
 eqiv(saved['total'],total,'aggregate total')
 first=add([(w[0]*v[0],w[1]*v[1]) for w,v in zip(weights,values)])
 second=add([(w[0]*v[0]**2,w[1]*v[1]**2) for w,v in zip(weights,values)])
 if not normalized:
  first=(first[0]/total[1],first[1]/total[0]);second=(second[0]/total[1],second[1]/total[0])
 else:check(total[0]<=1<=total[1],'root normalized identity')
 lower=min(v[0] for v in values);upper=max(v[1] for v in values)
 m=outward(first,lower,upper);s=outward(second,lower**2,upper**2)
 v=max(F(0),s[0]-m[1]**2),min((upper-lower)**2/4,s[1]-m[0]**2)
 alpha=F(0) if profile=='mean' else F(1,4)
 rhs=max(F(0),m[0]-alpha*v[1]),min(F(1),m[1]-alpha*v[0])
 for key,val in [('mean',m),('second_moment',s),('variance',v),('rhs',rhs)]:eqiv(saved[key],val,key)
 result=iv(saved['value'])
 check(saved['profile']==profile and 0<=result[0]<=result[1]<=1,'aggregate profile/domain')
 if profile=='implicit_cubic_q8over9':
  cubic=lambda y:F(9,8)*y+y**3/64
  check(cubic(result[0])<=rhs[0] and cubic(result[1])>=rhs[1],'direct cubic endpoint proof')
  check(all((y*(1<<80)).denominator==1 for y in result),'inverse Q80 grid')
 else:check(result==rhs,'nonimplicit value')
 return result,total

obs=read(BASE/'ROOT_EXECUTION_OBSERVATIONS.json')
check(obs['original_launch']['session_id']==52498 and obs['original_terminal']['exit_code']==0,'original actual exit')
terminal=json.loads(obs['original_terminal']['output'])
check(terminal['status']=='COMPLETE_ENDPOINT_REPAIR_THREE_ROLE_EXACT_REAL_INTERVAL_ASSESSMENT' and terminal['publication_complete'] and terminal['files']==8 and terminal['bytes']==2619212,'whole terminal')
names=['ADMISSION.json','ROLE_A.json','ROLE_B.json','ROLE_C.json','COMPARISONS.json','RESULT.json','RECEIPT.json','MANIFEST.json']
check({p.name for p in OUT.iterdir()}==set(names),'exact namespace')
pins=[rawpin(OUT/n) for n in names]
check(sum(p['bytes'] for p in pins)==2619212 and all(p['bytes']<=1048576 for p in pins),'all bytes bounded')
manifest=read(OUT/'MANIFEST.json')
check(manifest['manifest_excludes_itself'] and len(manifest['files'])==7,'manifest')
byname={p['name']:p for p in pins}
for p in manifest['files']:
 check(p=={k:byname[p['name']][k] for k in ('name','bytes','sha256')},'full artifact hash')
spec=read(BASE/'INPUT.json')
index=read(spec['input_index']['path']);spec['inputs']=index['inputs']
process=read(BASE/'PROCESS.json')
check(len(spec['inputs'])==49,'whole49 inputs')
for role,p in [('source',spec['source']),('own_input',process['input']),('input_index',spec['input_index'])]+list(spec['inputs'].items()):
 a=rawpin(p['path']);check(all(a[k]==p[k] for k in ('bytes','sha256','git_blob')),'input postimage '+role)
receipt=read(OUT/'RECEIPT.json');result=read(OUT/'RESULT.json');cmp=read(OUT/'COMPARISONS.json')['comparison'];admit=read(OUT/'ADMISSION.json')
check(result['exit_code']==receipt['exit_code']==0 and result['profile_bounds']==cmp['profiles'],'complete matching results')
counts=receipt['kernel']['counts']
check({k:counts[k] for k in spec['expected_counts']}==spec['expected_counts'],'whole fixed kernel work')
check(set(counts)==set(spec['expected_counts'])|{'negative_reciprocals'} and 0<=counts['negative_reciprocals']<=2160,'observed reciprocal work')
check(receipt['auxiliary_counts']==spec['auxiliary_expected_counts']==receipt['auxiliary_expected'],'all auxiliary work')
check(receipt['provenance_counts']==receipt['provenance_expected']==spec['provenance_expected_counts'],'all finite provenance work')
check(receipt['CPU_seconds']<=28 and receipt['wall_seconds']<=43 and receipt['maxrss_bytes_linux']<=536870912,'original CPU/wall/memory budgets')
check(receipt['runtime']['work_cpu_seconds']==25 and receipt['runtime']['work_wall_seconds']==40 and receipt['runtime']['single_file_bytes']==1048576 and receipt['runtime']['total_output_bytes']==4194304,'original runtime limits')
check(receipt['source_and_all_inputs_before_after_equal'] and receipt['new_solver_Torch_backbone_original_project_import_calls']==0,'source/no new model')
for key in ('actual_Torch_execution_law_certified','F32_deployment_closed','Hamilton16_or_fine64_class_covered','optimizer_convergence_or_global_optimality_proved','whole_parameter_ray_proved'):check(result[key] is False,'retained scope '+key)
with zipfile.ZipFile(io.BytesIO(Path(spec['inputs']['original_bundle']['path']).read_bytes())) as z:
 mapping=json.loads(z.read('mapping.json'));controller=json.loads(z.read('controller.json'));trees=[json.loads(z.read('tree_%02d.json'%c)) for c in range(8)]
floors={(r['context'],r['modality']):f(r['rhs']) for r in mapping['greater_equal_inequalities'] if r['kind']=='quality'}
HEADS=Path(spec['inputs']['repair_heads']['path']).read_bytes()
lifts=read(spec['inputs']['repair_lift']['path'])['records']
check(len(HEADS)==19320 and len(lifts)==42,'all repaired heads retained')
repair_normal=read(spec['inputs']['repair_root_normal']['path'])
check(repair_normal['complete'] and repair_normal['original_session']==46215 and repair_normal['normal_terminal_chunk']=='142ecd','independently accepted numeric producer')
check(len(admit['all69_saved_numeric_records'])==69,'all69 retained records')
for label,seq in admit['both_complete35_family_identities'].items():
 check(len(seq)==35 and len({(r['origin'],r['head_index']) for r in seq})==35,'whole35 candidate family')
for r in spec['roles']:
 accepted=repair_normal['numeric_roles'][r['role']]
 check(r['origin']==accepted['origin']=='repair_v1' and r['head_index']==accepted['head_index'] and r['sha256']==accepted['policy_sha256'],'new role tied to independent full family selection')
delta=f(admit['delta_binary64_exact']);gamma=f(admit['gamma'])
profiles=['mean','recursive_mean_variance','implicit_cubic_q8over9']
roles=[]
for rolepin in spec['roles']:
 role=rolepin['role'];rr=read(OUT/('ROLE_'+role+'.json'))['result'];p=rr['parameters'];e=rr['enclosures'];chunk=HEADS[rolepin['offset']:rolepin['offset']+460]
 check(p['final_f32le_hex']==chunk.hex() and p['sha256']==hashlib.sha256(chunk).hexdigest()==rolepin['sha256'],'actual selected parameter bytes')
 final=[exact32(chunk[4*j:4*j+4]) for j in range(115)]
 check(final==[f(x) for x in p['final115_exact']] and all(abs(x)<=4 for x in final),'all final115 exact/box4')
 projection=[]
 for a in range(5):
  row=final[22*a:22*a+22];t=sum(row[18:22])+final[110+a];projection+=row[:16]+[t+row[16],t+(row[16]+row[17])/2]
 check(projection==[f(x) for x in p['final90_projection']],'final115 to90')
 original=[f(x) for x in lifts[rolepin['head_index']]['exact115_before_RNE']]
 for j,(a,b) in enumerate(zip(original,final)):
  word=int.from_bytes(chunk[4*j:4*j+4],'little');mag=word&0x7fffffff
  center=abs(b);prev=F(0) if mag==0 else exact32((mag-1).to_bytes(4,'little'));nxt=exact32((mag+1).to_bytes(4,'little'))
  low=F(0) if mag==0 else (prev+center)/2;high=(center+nxt)/2
  check(low<=abs(a)<=high and (abs(a) not in (low,high) or mag%2==0),'independent nearest even')
  check(a==0 and word==0 or a!=0 and (word>>31)==int(a<0),'round sign')
 qualitymin=[];guardmin=[]
 for c,tree in enumerate(trees):
  rootbytes=bytes.fromhex(tree['policy_nodes'][0]['state_f32_hex'])
  key=(len(rootbytes).to_bytes(8,'big')+rootbytes+(16).to_bytes(8,'big')+bytes.fromhex('0000803f')*4).hex()
  public=controller['domains']['public_history'][key]['observations'];groups={}
  for n in range(1,9):groups.setdefault(public[n],[]).extend(range(1+9*(n-1),1+9*n))
  groups=list(groups.values());check(sorted(i for g in groups for i in g)==list(range(1,73)) and len(groups)==7,'original public groups')
  qualities=[[f(tree['payloads'][j]['quality']) for j in leaf['payload_ids']] for leaf in tree['leaves']]
  payoff=[F(leaf['reward_q32_raw'],1<<32) for leaf in tree['leaves']]
  acts=[]
  for n,node in enumerate(tree['policy_nodes']):
   b=bytes.fromhex(node['state_f32_hex']);h=[exact32(b[4*j:4*j+4]) for j in range(16)]
   features=h+([F(1),F(0)] if n==0 else [F(1,2),F(1,2)])+[F(1)]*4
   computed=[sum(w*x for w,x in zip(final[22*a:22*a+22],features))+final[110+a] for a in range(5)]
   check(computed==[f(x) for x in p['preactivation72'][c][n]] and all(abs(x)<=88 for x in computed),'shared affine exact')
   nd=e['nodes'][c][n];soft=nd['softmax'];exps=[iv(x) for x in soft['exponentials']];action=[]
   for a in range(5):
    th=iv(nd['tanh'][a]);check(-1<=th[0]<=th[1]<=1 and th[1]-th[0]<F(1,1<<96),'tanh interval')
    eqiv(nd['logits'][a],outward((F(3,2)*th[0],F(3,2)*th[1]),F(-3,2),F(3,2)),'logits')
    el,eu=exps[a];check(0<el<=eu<=(1+F(1,1<<90))*el,'exp relative width')
    latent=(el/(el+sum(exps[j][1] for j in range(5) if j!=a)),eu/(eu+sum(exps[j][0] for j in range(5) if j!=a)))
    eqiv(soft['latent'][a],latent,'normalized softmax ratio')
    q=outward(((1+11*latent[0])/16,(1+11*latent[1])/16));eqiv(soft['action'][a],q,'action floor')
    check(q[0]>0 and q[1]-q[0]<F(1,1<<88),'action width');action.append(q)
   check(sum(x[0] for x in action)<=1<=sum(x[1] for x in action),'node normalization');acts.append(action)
  leaves=[outward(acts[0][4])]
  for i in range(1,73):
   n,j=1+(i-1)//9,(i-1)%9;a=(n-1)//2;k=4 if j==0 else (j-1)//2;chance=F(1,2) if j==0 else F(1,4)
   leaves.append(outward((chance*acts[0][a][0]*acts[n][k][0],chance*acts[0][a][1]*acts[n][k][1])))
  check([iv(x) for x in e['leaves'][c]]==leaves,'all73 physical masses')
  check(sum(x[0] for x in leaves)<=1<=sum(x[1] for x in leaves),'physical normalization')
  qr=e['quality'][c]
  for m in range(4):
   cs=[q[m]-floors[c,m] for q in qualities]
   margin=sum(x*(p[0] if x>=0 else p[1]) for x,p in zip(cs,leaves)),sum(x*(p[1] if x>=0 else p[0]) for x,p in zip(cs,leaves))
   eqiv(qr['raw'][m],margin,'centered original kappa');check(qr['raw_status'][m]==classify(margin)=='pass','original kappa pass')
   if m:
    span=max(q[m] for q in qualities)-min(q[m] for q in qualities);g=((margin[0]-delta)/span-gamma,(margin[1]-delta)/span-gamma)
    eqiv(qr['guards'][m-1],g,'unchanged guard');check(qr['guard_status'][m-1]==classify(g)=='pass','guard pass');guardmin.append(g[0]);qualitymin.append(margin[0])
   else:check(margin==(0,0),'constant text exact')
  for profile in profiles:
   rec=e['recursive'][profile][c];check(len(rec['inner'])==7,'all7 inner groups')
   vals=[(payoff[0],payoff[0])];weights=[leaves[0]]
   for group,saved in zip(groups,rec['inner']):
    value,mass=aggregate(saved,[(payoff[i],payoff[i]) for i in group],[leaves[i] for i in group],profile)
    check(mass[0]>F(1,64) and value[1]-value[0]<F(1,1<<72),'conditional group lower/width');vals.append(value);weights.append(mass)
   val,mass=aggregate(rec['root'],vals,weights,profile,True)
   check(val[1]-val[0]<F(1,1<<68),'root width')
 for profile in profiles:
  vals=[iv(rec['root']['value']) for rec in e['recursive'][profile]]
  eqiv(e['global_values'][profile],(sum(x[0] for x in vals)/8,sum(x[1] for x in vals)/8),'context average')
 check(rr['eligible_exact_real_head'] and rr['all32_original_quality_strict_pass'] and rr['all24_original_guard_strict_pass'],'role eligibility')
 roles.append(rr)
check(roles[0]['enclosures']==roles[1]['enclosures'],'A/B full independent identical enclosures')
prior=read(spec['inputs']['prior_result']['path']);summaries=[]
latest=read(spec['inputs']['current_strict_result']['path'])
latest_normal=read(spec['inputs']['current_strict_normal']['path'])
check(latest_normal['complete'] and latest_normal['original_session']==32288 and latest_normal['normal_terminal_chunk']=='de8dc1','previous accepted strict source')
latest_profiles={r['profile']:r for r in latest['profile_bounds']}
for new,old in zip(result['profile_bounds'],prior['profile_gaps']):
 profile=new['profile'];check(profile==old['profile'],'profile identity')
 upper=f(old['selected_global_upper']);ancestral=f(old['largest_proven_lower']);accepted=latest_profiles[profile]
 oldlower=f(accepted['new_strongest_rigorous_lower']);check(oldlower>=ancestral and f(accepted['previous_global_upper_unchanged'])==upper,'latest lower and original upper')
 check(new['previous_accepted_profile_bounds_unchanged']==accepted and f(new['ancestral_global_lower_retained'])==ancestral and f(new['previous_global_lower'])==oldlower,'complete prior bound objects retained')
 lower=max([oldlower]+[iv(r['enclosures']['global_values'][profile])[0] for r in roles])
 check(f(new['previous_global_upper_unchanged'])==upper and f(new['new_strongest_rigorous_lower'])==lower,'strongest lower/upper')
 eqiv(new['certified_optimality_gap_interval'],(F(),upper-lower),'optimality gap enclosure')
 for r,nr in zip(roles,new['new_role_intervals']):
  v=iv(r['enclosures']['global_values'][profile]);eqiv(nr['value_interval'],v,'role value binding');eqiv(nr['upper_minus_candidate_value_interval'],(upper-v[1],upper-v[0]),'candidate difference')
 for comp in new['all9_role_vs_old_reference_comparisons']:
  r=next(x for x in roles if x['role']==comp['role']);ov=next(x for x in old['all_three_real_lower_choices'] if x['label']==comp['old_label']);a=iv(r['enclosures']['global_values'][profile]);b=tuple(f(x) for x in ov['value_interval']);diff=a[0]-b[1],a[1]-b[0]
  eqiv(comp['difference_interval'],diff,'old/new interval comparison');check(comp['ordering']==ordering(diff),'comparison sign')
 a=iv(roles[0]['enclosures']['global_values'][profile]);c=iv(roles[2]['enclosures']['global_values'][profile]);diff=c[0]-a[1],c[1]-a[0]
 eqiv(new['C_minus_A_control_interval'],diff,'C minus A rigorous');check(diff[0]>0 and new['C_minus_A_ordering']=='strictly_positive','strict C superiority')
 eqiv(new['C_minus_B_control_interval'],diff,'C minus B rigorous');check(new['C_minus_B_ordering']==ordering(diff),'C minus B sign')
 prev=iv(next(r for r in accepted['new_role_intervals'] if r['role']=='C')['value_interval']);prev_diff=(c[0]-prev[1],c[1]-prev[0])
 eqiv(new['C_minus_previous_strict_C_interval'],prev_diff,'C versus latest strict C');check(new['C_minus_previous_strict_C_ordering']==ordering(prev_diff) and prev_diff[0]>0,'strict improvement over previous accepted C')
 summaries.append({'profile':profile,'A_interval':packiv(a),'C_interval':packiv(c),'C_minus_A':packiv(diff),'C_minus_B':packiv(diff),'C_minus_previous_strict_C':packiv(prev_diff),'previous_lower':packrat(oldlower),'new_lower':packrat(lower),'upper':packrat(upper),'gap':packiv((F(),upper-lower)),'display_decimal_not_outward_endpoints':{'A':dec(a[0]),'C':dec(c[0]),'C_minus_A':dec(diff[0]),'lower_gain':dec(lower-oldlower),'gap_upper':dec(upper-lower)}})
normal={'schema':'hepta.shared90-endpoint-repair-strict-real.ROOT-normal.v1','complete':True,'original_launch_chunk':'db717f','original_session':52498,'normal_terminal_chunk':'98f6df','normal_exit_code':0,'file_count':8,'total_bytes':2619212,'files':pins,'checks':CHECKS,'independent_saved_affine_RNE_probabilities_quality_recursive_arithmetic_and_comparisons':True,'nonlinear_Taylor_enclosure_validity_basis':'ROOT reviewed fixed kernel source plus prior45 functional normal cases; no additional exp/tanh or model evaluation during reception','all_source_and_input_postimages_equal':True,'all_three_roles_pass_original32_kappa_and24_guard':True,'all_three_C_minus_A_strict_positive':True,'all3_profiles_preserved':True,'all27_old_candidate_comparisons_preserved':True,'counts':counts,'auxiliary_counts':receipt['auxiliary_counts'],'provenance_counts':receipt['provenance_counts'],'all69_numeric_candidates_and_both35_families_preserved':True,'all_three_C_improve_previous_strict_C':True,'CPU_seconds':receipt['CPU_seconds'],'wall_seconds':receipt['wall_seconds'],'CPU_and_wall_have_different_start_scopes':True,'kernel_checks':receipt['kernel']['verification_checks'],'runner_checks':receipt['runner_checks'],'profiles':summaries,'scope':'Fixed677d checkpoint and original72 saved feature nodes; real tanh/softmax law from final115 F32 coefficients; not actual Torch/fine64/Hamilton16/foundation encoder training','global_optimality_proved':False}
raw=(json.dumps(normal,ensure_ascii=False,indent=2)+'\n').encode()
(BASE/'ROOT_NORMAL.json').write_bytes(raw)
print(json.dumps({'checks':CHECKS,'normal_pin':rawpin(BASE/'ROOT_NORMAL.json'),'summary':[x['display_decimal_not_outward_endpoints']|{'profile':x['profile']} for x in summaries]},indent=2))

