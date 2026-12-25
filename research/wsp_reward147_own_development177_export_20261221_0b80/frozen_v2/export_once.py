"""Export exact own-parent advantages and sparse 147-row contracts from saved data."""
from pathlib import Path
from fractions import Fraction as F
import ast,gzip,hashlib,json,os,resource,signal,struct,sys,time
from export_common import Arithmetic,Writer,expand,f64,json_bytes,need,pin,read,unique

ROOT=Path(__file__).resolve().parent
MANIFEST_PIN=dict(bytes=486663,sha256='2ffb9104427da7ca2bf4da59dece7db96244609458863a836b361c9db5515e30')
E6_SHA='e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4'
RHO='7473634191514381335401/18889465931478580854784'
ACTIONS=('STOP','WAIT','READ','REPAIR','SUBMIT_0','SUBMIT_1')

def exact_pin(ref):return {k:ref[k] for k in ('bytes','sha256')}
def load_object(ref):return read(ROOT/'allowed_inputs'/'objects'/ref['sha256'],exact_pin(ref))
def object_json(ref):return unique(expand(load_object(ref)))

def install_scope(manifest,protocol,out):
 refs=[r for c in manifest['cases'] for r in c['roles'].values()]+list(manifest['common'].values())+list(manifest['source_refs'].values())
 allowed={str(ROOT/'allowed_inputs'/'objects'/r['sha256']) for r in refs}
 allowed.update(str(ROOT/n) for n in protocol['sources'])
 allowed.update({str(ROOT/'allowed_inputs'/'SELECTED_INPUT_IDENTITIES.json'),str(ROOT/'PROTOCOL_FROZEN.json'),str(ROOT/'OPAQUE_PREPARATION.json')})
 log=[]
 def audit(event,args):
  if event=='open':
   path,mode,flags=args
   need(isinstance(path,(str,bytes,os.PathLike)),'no arbitrary descriptor open')
   name=os.path.abspath(os.fsdecode(path));writing=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
   need(name.startswith(str(out.root)+os.sep) if writing else name in allowed,'closed read/write domain: '+name)
   need(len(log)<10000,'open log bound');log.append(dict(path=name,write=writing))
  elif event.startswith(('socket.','subprocess.')) or event in ('os.system','os.fork','os.posix_spawn','os.exec'):
   raise ValueError('no external execution/network')
 sys.addaudithook(audit);return log

def bind_parameters(m,ar,out):
 common=m['common'];parent=load_object(common['THETA0.f64le']);reference=load_object(common['direct_q147/THETA.f64le'])
 p=f64(parent,196);r=f64(reference,196);need(parent[147*8:]==reference[147*8:],'49 protected Belief theta words')
 bodies=[]
 for theta,label in [(parent,'PARENT_HEAD196.safetensors'),(reference,'direct_q147/HEAD196.safetensors')]:
  raw=load_object(common[label]);need(len(raw)>=8,'safetensors prefix');h=struct.unpack('<Q',raw[:8])[0]
  need(h<=4096 and 8+h+1568==len(raw),'exact safetensors extent');header=unique(raw[8:8+h]);body=raw[8+h:]
  need(set(header)=={'__metadata__','network.w2','network.b2'},'head tensor names')
  need(header['network.w2']==dict(dtype='F64',shape=[4,48],data_offsets=[0,1536]),'W2 layout')
  need(header['network.b2']==dict(dtype='F64',shape=[4],data_offsets=[1536,1568]),'bias layout')
  need(header['__metadata__']['parent_e6_sha256']==E6_SHA and header['__metadata__']['theta49_sha256']==pin(theta)['sha256'],'parameter lineage')
  expected=b''.join(theta[j*49*8:(j*49+48)*8] for j in range(4))+b''.join(theta[(j*49+48)*8:(j*49+49)*8] for j in range(4))
  need(body==expected,'every theta/body word identity');bodies.append(body)
 pv=[ar.word(x) for x in p[:147]];rv=[ar.word(x) for x in r[:147]]
 delta=[ar.add(x,-y) for x,y in zip(rv,pv)];rho=ar.parse(RHO)
 need(ar.div(ar.total(ar.mul(x,x) for x in pv),F(4))==rho,'original radius from actual parent words')
 norm=ar.total(ar.mul(x,x) for x in delta);need(norm<=rho,'actual reference delta inside original radius')
 seal=unique(load_object(common['SEALED_PARAMETERS.json']));need(seal['rho_squared_exact']==RHO,'original parameter seal radius')
 out.save('PARENT_BODY196.f64le',bodies[0]);out.save('REFERENCE_BODY196.f64le',bodies[1])
 result=dict(schema='hepta.reward147.actual-word-binding.v1',parent_theta=pin(parent),reference_theta=pin(reference),
  parent_body=pin(bodies[0]),reference_body=pin(bodies[1]),mutable_axis='three rows, each 48 W2 then its bias',
  body_mutable_indices=[i for j in range(3) for i in (*range(48*j,48*(j+1)),192+j)],
  protected_Belief_words=49,protected_bytes_identical=True,reference_delta_exact=list(map(str,delta)),
  reference_delta_norm_squared=str(norm),rho_squared_exact=str(rho),parent_origin_feasible=True,
  float_subtraction_delta_used=False,actual_head_forward_run=False)
 out.json('PARAMETER_BINDING.json',result);return result

def bind_decoder(m,out):
 raw=load_object(m['source_refs']['pinned/joint_task.py']);tree=ast.parse(raw)
 nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='legal'];need(len(nodes)==1,'one original legal function')
 action_node=[n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ACTIONS' for t in n.targets)]
 need(len(action_node)==1 and ast.literal_eval(action_node[0].value)==ACTIONS,'original six-action order')
 mod=ast.Module(body=nodes,type_ignores=[]);ns={'__builtins__':{}};exec(compile(mod,'pinned_joint_task_legal','exec'),ns)
 deploy=load_object(m['source_refs']['pinned/joint_deploy.py']);dt=ast.parse(deploy)
 cls=next(n for n in dt.body if isinstance(n,ast.ClassDef) and n.name=='NumpyPolicy')
 predict=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
 result=dict(schema='hepta.reward147.six-action-affine-contract.v1',actions=list(ACTIONS),
  original_legal_AST_sha256=hashlib.sha256(ast.dump(mod).encode()).hexdigest(),
  original_predict_AST_sha256=hashlib.sha256(ast.dump(predict).encode()).hexdigest(),
  sources={k:exact_pin(v) for k,v in m['source_refs'].items()},
  feature='phi=(cached_H48[0:48], exact_one)',blocks=[None,0,1,2,None,None],
  ideal_real_absolute_head_offsets=['0','0','0','0','cached_parent_Q4','cached_parent_Q5'],
  parent_centered_surrogate='cached_parent_Q[a] + block_phi[a] dot exact_delta147',
  actual_F64_program='original contiguous W2[4,48] @ hidden48, then separate b2[4]; sigmoid Belief; Q=[0,q1,q2,q3,1-2p,2p-1]',
  tie_rule='ascending legal action indices; replace only on strict greater',
  linear_surrogate_is_not_actual_F64_forward=True,actual_new_winner_verification_required=True,
  original_predict_or_Actor_executed=False)
 out.json('ACTION_AFFINE_SCHEMA.json',result);return ns['legal']

def case_export(c,ar,legal,out,counts):
 refs=c['roles'];n=c['states'];world=object_json(refs['world']);raw=object_json(refs['own_graph']);values_obj=object_json(refs['canonical_parent_values'])
 need(set(world)=={'public','states','masks','root'} and world['root']==0,'allowed public world only')
 need(world['public']['schema']=='joint-current-at-due-fixed-deadline-v1' and world['public']['deadline']==world['public']['target_tick']==6 and world['public']['initial_budget']==3,'original public task identity')
 states=world['states'];masks=world['masks'];need(len(states)==len(masks)==n,'complete state axes')
 need(set(values_obj)=={'values_exact'} and len(values_obj['values_exact'])==n,'canonical parent value axis')
 values=[ar.parse(x) for x in values_obj['values_exact']]
 need(set(raw)=={'posterior','terminal_rewards','edges','probability_sum_error_max'},'single own graph schema')
 need(all(len(raw[k])==n for k in ('posterior','terminal_rewards','edges')),'own graph axis');ar.word(raw['probability_sum_error_max'])
 forward_raw=expand(load_object(refs['forward50']));forward=f64(forward_raw,n*50)
 hidden_raw=expand(load_object(refs['hidden48']));hidden=f64(hidden_raw,n*48);need(all(-1<=x<=1 for x in hidden),'cached tanh48 range')
 base_raw=expand(load_object(refs['parent_out4']));f64(base_raw,n*4)
 actions=load_object(refs['parent_actions']);need(len(actions)==n,'parent action axis')
 qbytes=bytearray();q_exact=[];adv=[];edges=[];constraints=[];row_totals=[];posterior=[]
 for i in range(n):
  mask=masks[i];s=states[i]
  need(len(mask)==6 and all(type(x) is bool for x in mask) and any(mask),'six boolean legal masks')
  need(mask==legal(world['public'],s),'original pure legal mask identity')
  need(type(s['tick']) is int and 0<=s['tick']<=6,'tick domain')
  valid=[a for a in range(6) if mask[a]];q=forward[50*i:50*i+6];best=valid[0]
  for a in valid[1:]:
   if q[a]>q[best]:best=a
  need(actions[i]==best,'saved parent first-legal argmax')
  for k,col in enumerate((1,2,3,7)):
   need(base_raw[(4*i+k)*8:(4*i+k+1)*8]==forward_raw[(50*i+col)*8:(50*i+col+1)*8],'saved original out4/full Q alignment')
  p=forward[50*i+6];need(0<=p<=1,'cached Belief probability')
  expected=(0.,1-2*p,2*p-1)
  for a,x in zip((0,4,5),expected):need(struct.pack('<d',q[a])==struct.pack('<d',x),'original fixed action decoder words')
  qbytes.extend(forward_raw[50*i*8:(50*i+6)*8]);qf=[ar.word(x) for x in q]
  post=ar.word(raw['posterior'][i]);need(0<=post<=1,'own posterior');posterior.append(str(post))
  need(len(raw['terminal_rewards'][i])==6 and len(raw['edges'][i])==3,'own action axes')
  for x in raw['terminal_rewards'][i]:ar.word(x)
  canonical={0:F(0),4:ar.add(F(1),-ar.mul(F(2),post)),5:ar.add(ar.mul(F(2),post),F(-1))}
  qrow=[None]*6;edge_row=[None]*6;totals=[None]*6
  for a in valid:
   counts['legal_actions']+=1
   if a in canonical:qrow[a]=canonical[a];continue
   row=raw['edges'][i][a-1];need(0<len(row)<=64,'bounded legal continuation')
   decoded=[]
   for mass,j,fee in row:
    need(type(j) is int and i<j<n and states[j]['tick']==s['tick']+1,'strict forward DAG')
    mass,fee=ar.word(mass),ar.word(fee);need(mass>=0 and fee>=0,'nonnegative raw edge')
    decoded.append((mass,j,fee))
   total=ar.total(x[0] for x in decoded);need(total>0,'positive row mass');totals[a]=str(total)
   normalized=[(ar.div(mass,total),j,fee) for mass,j,fee in decoded]
   need(ar.total(x[0] for x in normalized)==1,'exact unit row')
   qrow[a]=ar.total(ar.mul(prob,ar.add(values[j],-fee)) for prob,j,fee in normalized)
   edge_row[a]=[[str(prob),j,str(fee)] for prob,j,fee in normalized]
   counts['normalized_edges']+=len(normalized);counts['normalized_rows']+=1
  for a in (1,2,3):
   if not mask[a]:need(not raw['edges'][i][a-1],'illegal continuation row empty')
  arow=[None if x is None else ar.add(x,-values[i]) for x in qrow]
  need(qrow[best]==values[i] and arow[best]==0,'exact canonical parent Bellman anchor')
  counts['parent_anchor_equalities']+=1
  for a in valid:
   if arow[a]>=0:continue
   gap=ar.add(qf[best],-qf[a]);need(gap>=0 and (a>best or gap>0),'parent score gap/tie legality')
   margin=ar.div(gap,F(2)) if a<best else F(0);bound=ar.add(margin,-gap);need(bound<=0,'zero delta feasible')
   blocks=[]
   if 1<=best<=3:blocks.append([best-1,1])
   if 1<=a<=3:blocks.append([a-1,-1])
   constraints.append(dict(state=i,anchor=best,unsafe_action=a,blocks=blocks,bound=str(bound),
    parent_gap=str(gap),protection_margin=str(margin),unsafe_advantage=str(arow[a])))
  q_exact.append([None if x is None else str(x) for x in qrow]);adv.append([None if x is None else str(x) for x in arow]);edges.append(edge_row);row_totals.append(totals)
  counts['states']+=1
 out.save(c['output_name']+'/H48.f64le.gz',load_object(refs['hidden48']))
 out.save(c['output_name']+'/PARENT_ACTIONS.u8',actions)
 out.save(c['output_name']+'/PARENT_Q6.f64le.gz',gzip.compress(bytes(qbytes),mtime=0))
 counts['constraint_rows']+=len(constraints)
 result={k:c[k] for k in ('ordinal','output_name','case_id','group','split','states')}
 result.update(schema='hepta.reward147.own-parent-sparse-export.v1',input_roles=refs,root=0,
  masks=masks,canonical_parent_values=list(map(str,values)),own_posterior_exact=posterior,
  normalized_own_edges=edges,raw_row_mass_sums=row_totals,canonical_parent_Q=q_exact,
  canonical_advantage=adv,safe_halfspaces=constraints,
  all_parent_anchors_exact=True,all_zero_deltas_feasible=True,
  feature_ref=c['output_name']+'/H48.f64le.gz',parent_score_ref=c['output_name']+'/PARENT_Q6.f64le.gz',
  actual_new_head_or_winner_checked=False,new_policy_evaluation_or_DP=False)
 return out.json(c['output_name']+'/OWN_SAFE_INPUTS.json.gz',result)

def main():
 wall=time.monotonic();out=None;current=None;os.umask(0o077)
 sys.set_int_max_str_digits(20000)
 resource.setrlimit(resource.RLIMIT_CPU,(60,61));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});need(os.getpriority(os.PRIO_PROCESS,0)>=15,'nice15');signal.alarm(80)
 try:
  protocol_raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();protocol=unique(protocol_raw)
  for name,ident in protocol['sources'].items():read(ROOT/name,ident)
  raw=read(ROOT/'allowed_inputs'/'SELECTED_INPUT_IDENTITIES.json',MANIFEST_PIN);m=unique(raw)
  prep=unique((ROOT/'OPAQUE_PREPARATION.json').read_bytes());need(prep['complete'] and prep['manifest']==MANIFEST_PIN and prep['objects']==1254 and prep['object_bytes']==32809778,'opaque preparation complete')
  need(len(m['cases'])==177 and sum(c['states'] for c in m['cases'])==76984,'fixed development177 axis')
  with (ROOT/'EXPORT_ONCE.lock').open('xb') as f:f.write(json_bytes(dict(event=protocol['event'])));f.flush();os.fsync(f.fileno())
  out=Writer(ROOT/'export_once');log=install_scope(m,protocol,out)
  out.json('START.json',dict(event=protocol['event'],source_protocol=pin(protocol_raw),python=sys.version,uname=list(os.uname()),
   float_info=repr(sys.float_info),PID=os.getpid(),single_CPU=sorted(os.sched_getaffinity(0)),input_manifest=MANIFEST_PIN))
  ar=Arithmetic(0,wall);parameters=bind_parameters(m,ar,out);legal=bind_decoder(m,out)
  counts=dict(worlds=0,states=0,legal_actions=0,normalized_edges=0,normalized_rows=0,parent_anchor_equalities=0,constraint_rows=0)
  case_records=[]
  for i,c in enumerate(m['cases']):
   current=i;ar.budget();need(c['ordinal']==i and c['group']=='development177' and c['output_name']==f'development_{i:03d}','ordered complete axis')
   case_records.append(case_export(c,ar,legal,out,counts));counts['worlds']+=1
  need(counts['states']==counts['parent_anchor_equalities']==76984,'all-state anchor completion')
  out.json('CASE_INDEX.json',case_records);ar.budget()
  open_log_pin=out.json('OPEN_LOG.json',dict(scope='all opens after scientific scope installation; excludes this log write and final metadata writes',opens=log.copy()))
  result=dict(event=protocol['event'],complete=True,counts=counts,parameters=parameters,
   input_manifest=MANIFEST_PIN,source_scalar_operations=ar.operations,max_scalar_bits=ar.max_bits,max_preoperation_bits=ar.max_pre_bits,
   Actor=0,hidden_reconstruction=0,head_forward=0,DP=0,LP=0,new_candidate=0,new_worlds=0,
   independent_payload_reads=0,all_worlds_previously_exposed=True,production_NDU=False,
   CPU_before_result=time.process_time(),wall_before_result=time.monotonic()-wall,
   output_bytes_before_result=out.size,open_log=open_log_pin,
   pre_hook_reads=['PROTOCOL_FROZEN.json','allowed_inputs/SELECTED_INPUT_IDENTITIES.json','OPAQUE_PREPARATION.json']+list(protocol['sources']),
   actual_future_F64_action_check_required=True)
  out.json('RESULT.json',result,terminal=True);out.json('OUTPUT_MANIFEST.json',out.manifest.copy(),terminal=True)
  need(time.process_time()<60 and time.monotonic()-wall<80,'final complete event budget')
  print(json.dumps(dict(complete=True,counts=counts,CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-wall,output_bytes=out.size)),flush=True)
  signal.alarm(0)
 except BaseException as error:
  frames=[];tb=error.__traceback__
  while tb is not None and len(frames)<64:
   frames.append(dict(file=tb.tb_frame.f_code.co_filename,line=tb.tb_lineno,function=tb.tb_frame.f_code.co_name));tb=tb.tb_next
  failure=dict(complete=False,current_ordinal=current,error_type=type(error).__name__,error=str(error)[:2000],
   CPU=time.process_time(),wall=time.monotonic()-wall,traceback_frames=frames,frames_truncated=tb is not None)
  if out is not None:
   try:out.json('STOPPED.json',failure,terminal=True)
   except BaseException:pass
  print(json.dumps(failure,sort_keys=True),file=sys.stderr,flush=True);return 1
 return 0
if __name__=='__main__':sys.exit(main())
