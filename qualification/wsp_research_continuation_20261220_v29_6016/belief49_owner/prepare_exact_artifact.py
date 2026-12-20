"""Stored B49 checkpoint -> exact owner edits. No model, solver, or native call."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,sys,time,traceback
ROOT=Path(__file__).resolve().parent
OLD=Path('/tmp/wsp601614-belief49-preparation-20261220-v2/inputs16')
ACTUAL=ROOT.parent/'belief49_colab_execution_v1/outputs/scientific'
KEY='wsp601614-belief49-owner-exact-binding-20261220-v1'
PINS={
 'BP4':(OLD/'BP4.safetensors',17592,'1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134'),
 'R':(OLD/'R.safetensors',17592,'4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429'),
 'CANDIDATE':(ACTUAL/'CANDIDATE_B49.safetensors',17592,'b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb'),
 'H50':(OLD/'CURRENT_H_SELECTED50.f64le',19200,'6bf7523b9154bd2e5805aad54f4e240b473891a1fb459a0a46760c55ba7c2ba5'),
 'HEAD_ROWS':(OLD/'HEAD_ROWS.jsonl',50962,'ffec84ee8c2f86df0200e11f4b4fe84d390a2353190b6dd7eed002cde3266827'),
 'POSTERIOR':(ACTUAL/'CANDIDATE_EXACT_POSTERIOR.json',160142,'9c7b734d03ddfa14d050e240d14a5f0fbaf27c0b59c2a49c1657b1216a8d2e1c'),
}
SPEC={
 'network.w1':{'dtype':'F32','shape':[48,85],'data_offsets':[0,16320]},
 'network.b1':{'dtype':'F32','shape':[48],'data_offsets':[16320,16512]},
 'network.w2':{'dtype':'F32','shape':[4,48],'data_offsets':[16512,17280]},
 'network.b2':{'dtype':'F32','shape':[4],'data_offsets':[17280,17296]},
}
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def encode(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(p,b):
 if not isinstance(b,bytes):b=encode(b)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def exact_word(raw,frac_bits,exp_bits,bias):
 word=int.from_bytes(raw,'little');e=(word>>frac_bits)&((1<<exp_bits)-1);f=word&((1<<frac_bits)-1)
 need(e!=(1<<exp_bits)-1,'finite IEEE word')
 sign=-1 if word>>(frac_bits+exp_bits) else 1;m=f if e==0 else f+(1<<frac_bits)
 power=(1-bias if e==0 else e-bias)-frac_bits
 return F(sign*m*(1<<max(0,power)),1<<max(0,-power))
def f32(b):need(len(b)==4,'F32 width');return exact_word(b,23,8,127)
def f64(b):need(len(b)==8,'F64 width');return exact_word(b,52,11,1023)
def pair(v):return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
def frac(v):
 need(set(v)=={'numerator','denominator'},'retained rational schema')
 return F(int(v['numerator']),int(v['denominator']))
def pinned(role):
 p,n,h=PINS[role];need(p.is_file() and not p.is_symlink(),'regular original '+role)
 b=p.read_bytes();need((len(b),sha(b))==(n,h),'original complete bytes '+role);return b
def header(raw):
 need(len(raw)==17592 and int.from_bytes(raw[:8],'little')==288,'original safetensors extent')
 need(json.loads(raw[8:296])==SPEC,'original four tensor descriptors');return raw[:296]
def words(raw,name):
 start,end=SPEC[name]['data_offsets'];return [raw[i:i+4] for i in range(296+start,296+end,4)]
def main():
 os.umask(0o077)
 resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
 resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 cpu0=time.process_time();wall0=time.monotonic();out=ROOT/'exact_binding_v1';out.mkdir(mode=0o700,exist_ok=False)
 counts={'exact_full196_R_squared_distances':0,'exact_B49_step_squared_distances':0,'exact_saved_H_B49_dots':0,
 'actual_head_calls':0,'model_imports':0,'LP_calls':0,'new_candidates':0,'MCP_calls':0,'native_calls':0}
 result={'schema':'hepta.belief49-owner-exact-binding.v1','key':KEY,'passed':False,'automatic_retry':False}
 write(out/'CLAIM.json',{'key':KEY,'source_sha256':sha(Path(__file__).read_bytes()),'pid':os.getpid(),'counts_before':counts})
 try:
  data={k:pinned(k) for k in PINS};parent=data['BP4'];candidate=data['CANDIDATE'];reference=data['R']
  need(header(parent)==header(candidate)==header(reference),'original complete header bytes')
  post=json.loads(data['POSTERIOR']);rows=[json.loads(x) for x in data['HEAD_ROWS'].splitlines()]
  need(len(rows)==len({x['state_position'] for x in rows})==50,'fifty original rows')
  need(post['candidate']['sha256']==sha(candidate) and post['candidate']['bytes']==len(candidate),'original candidate')
  need(post['ideal_same50_original_R4_feasibility_verified'] is True and post['all50_post_round_exact_inner_intervals_passed'] is True,'original ideal gate')
  need(candidate[:17384]==parent[:17384] and candidate[17576:17588]==parent[17576:17588],'all non-B original bytes')
  vals={role:{n:[f32(w) for w in words(raw,n)] for n in ('network.w2','network.b2')} for role,raw in (('BP4',parent),('R',reference),('CANDIDATE',candidate))}
  full=sum(((a-b)**2 for n in ('network.w2','network.b2') for a,b in zip(vals['CANDIDATE'][n],vals['R'][n])),F(0));counts['exact_full196_R_squared_distances']+=1
  need(full==frac(post['full196_L2_to_original_R_squared']) and full<=16,'independent original full196 R4')
  fixed=bytearray(parent);members=[];step=F(0);max_abs=F(0);changed=0;member_squared={}
  for name,indices in (('network.w2',range(144,192)),('network.b2',range(3,4))):
   old=words(parent,name);new=words(candidate,name);edits=[];norm=F(0)
   for i in indices:
    d=f32(new[i])-f32(old[i]);norm+=d*d;max_abs=max(max_abs,abs(d));changed+=int(old[i]!=new[i])
    start=296+SPEC[name]['data_offsets'][0]+4*i;fixed[start:start+4]=new[i]
    edits.append({'index':i,'expected_hex':old[i].hex(),'replacement_hex':new[i].hex()})
   need(norm<=F(9,4),'member transport bound');step+=norm;member_squared[name]=pair(norm)
   members.append({'tensor_name':name,'edits':edits,'maximum_update_l2_norm':1.5})
  counts['exact_B49_step_squared_distances']+=1
  need(bytes(fixed)==candidate and step==frac(post['B49_delta_L2_squared']) and max_abs==frac(post['B49_delta_Linf']),'complete candidate and original exact step')
  need(step<=F(9,4),'single global owner transport bound')
  w=vals['CANDIDATE']['network.w2'][144:192];bias=vals['CANDIDATE']['network.b2'][3]
  oldrows=post['all50_exact_posterior_rows'];need(len(oldrows)==50,'fifty original posterior rows');checks=[]
  for k,(row,old) in enumerate(zip(rows,oldrows)):
   need(row['state_position']==old['state_position'],'exact target order')
   raw=data['H50'][384*k:384*(k+1)];need(sha(raw)==row['saved_H_row_sha256'],'original H row bytes')
   h=[f64(raw[i:i+8]) for i in range(0,384,8)];logit=sum((a*b for a,b in zip(h,w)),bias);counts['exact_saved_H_B49_dots']+=1
   need(logit==frac(old['exact_stored_logit']),'independent exact stored logit')
   need(frac(old['lower'])<=logit<=frac(old['upper']) and -700<=logit<=700,'retained ideal interval')
   checks.append({'state_position':row['state_position'],'H_row_sha256':sha(raw),'exact_logit':pair(logit),'retained_interval_passed':True})
  need(time.monotonic()-wall0<10,'finite wall budget');need(all(pinned(k)==v for k,v in data.items()),'input pins unchanged')
  for n,r in (('BP4.safetensors','BP4'),('R.safetensors','R'),('CANDIDATE_B49.safetensors','CANDIDATE')):write(out/n,data[r])
  write(out/'ELEMENT_EDITS.private.json',{'members':members,'maximum_update_l2_norm':1.5,'training':{'policy':'inference_only'}})
  write(out/'EXACT_ROWS.private.json',checks)
  result.update(passed=True,original_sources=[{'role':k,'path':str(v[0]),'bytes':v[1],'sha256':v[2]} for k,v in PINS.items()],
   original_full196_R_squared_distance=pair(full),original_radius_squared=pair(F(16)),owner_step_squared_distance=pair(step),
   owner_member_squared_distances=member_squared,owner_step_Linf=pair(max_abs),owner_transport_radius='3/2',owner_transport_radius_squared=pair(F(9,4)),
   owner_budget_scope='BP4 to preselected candidate transport only; not the scientific R4 center or a new search radius',
   all196_original_R4_verified=True,non_B_checkpoint_bytes_unchanged=True,Q147_checkpoint_bytes_unchanged=True,
   edited_word_records=49,actually_changed_words=changed,checkpoint_bytes=17592,all50_retained_ideal_intervals_independently_matched=True,
   interval_derivation_recomputed=False,actual_FP_head_quality_claimed=False,full2288_or_NDU_or_OOS_qualified=False,production_admission=False,incumbent_pointer_modified=False)
 except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
 result.update(counts=counts,cpu_seconds=time.process_time()-cpu0,wall_seconds=time.monotonic()-wall0,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 result['outputs']=[{'path':p.name,'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(out.iterdir()) if p.is_file()]
 write(out/'RESULT.json',result)
 print(json.dumps({'passed':result['passed'],'counts':counts,'cpu_seconds':result['cpu_seconds'],'wall_seconds':result['wall_seconds'],'error':result.get('error')},sort_keys=True))
 return 0 if result['passed'] else 2
if __name__=='__main__':sys.exit(main())
