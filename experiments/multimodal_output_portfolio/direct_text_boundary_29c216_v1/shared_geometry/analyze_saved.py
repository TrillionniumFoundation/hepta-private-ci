"""One fixed saved-word geometry analysis; no candidate or numerical library."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,os,resource,struct,time
BASE=Path('/workspace/scratch/29c21622cfa1/root_direct_text_boundary_actual_v1/original/science')
ROOT=Path('/workspace/scratch/29c21622cfa1/root_direct_shared_text_geometry_v1/actual_v1')
PINS={
 'RAW_before_0.json':(26211,'b456eec12c0c1fcc970004227d83ffcdf3b73bd413863dc6f7d909bd9267a608'),
 'RAW_before_1.json':(26212,'0e4469b329ae4131e9ecb5cf2bcb225db22ca66cfa08d6751c81e0e5b4f347a0'),
 'RAW_after_0.json':(26210,'b51be0ac9e51a4d57f66f6c50412f304ea0aa108f2457eb215c27495a688ea2e'),
 'RAW_after_1.json':(26211,'1a0a1a22472bcef32d2c02b0c2e8ff5535863b0b7c55c632f0d46bb865d7e4d5')}
U=F(1,1<<53)
SUB=F(1,1<<1075)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def words(s,n):
 raw=bytes.fromhex(s)
 if len(raw)!=8*n:raise ValueError('Complete F64 array')
 vals=struct.unpack('<'+'d'*n,raw)
 if not all(math.isfinite(v) for v in vals):raise ValueError('Finite actual words')
 return tuple(F.from_float(v) for v in vals)
def encode(x):
 if type(x) is F:return {'numerator':str(x.numerator),'denominator':str(x.denominator),'display':float(x)}
 if type(x) in (tuple,list):return [encode(v) for v in x]
 if type(x) is dict:return {k:encode(v) for k,v in x.items()}
 return x
def save(name,value):
 raw=(json.dumps(encode(value),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 with (ROOT/name).open('xb') as h:h.write(raw);h.flush();os.fsync(h.fileno())
 d=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 if (ROOT/name).read_bytes()!=raw:raise IOError('Output full readback')
 return pin(raw)
def class_error(f,beta,head):
 bound=4*abs(f[0]);error=U*bound+SUB
 for value in f[1:]:
  next_bound=4*abs(value);next_error=U*next_bound+SUB
  bound+=next_bound
  error=error+next_error+U*(bound+error+next_error)+SUB
 bound+=4
 error=error+U*(bound+error)+SUB
 scaled_error=beta*error+U*beta*(bound+error)+SUB
 result=scaled_error+U*(abs(head)+beta*bound+scaled_error)+SUB
 if abs(head)+beta*(bound+error)+scaled_error>=F(1<<100):raise ValueError('Conservative finite operation domain')
 return result
def main():
 ROOT.mkdir(exist_ok=False)
 resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
 resource.setrlimit(resource.RLIMIT_CPU,(10,15))
 start=time.monotonic();source=pin(Path(__file__).read_bytes());inputs={};data={}
 save('REQUEST.json',{'source':source,'input_pins':PINS,'slots':[0,1,2,3],'new_model_codec_target_optimizer_calls':0,'rounding_unit':U,'subnormal_half_quantum':SUB})
 error=None;rows=[]
 try:
  for name,(length,digest) in PINS.items():
   raw=(BASE/name).read_bytes()
   if pin(raw)!={'bytes':length,'sha256':digest}:raise ValueError('Fixed original input '+name)
   data[name]=json.loads(raw);inputs[name]=pin(raw)
  before=[data['RAW_before_'+str(j)+'.json'] for j in range(2)]
  for j in range(2):
   after=data['RAW_after_'+str(j)+'.json']
   for key in ('packet_identity','selected_positions','labels','features_words','original_selected_words','beta_word'):
    if before[j][key]!=after[key]:raise ValueError('Common actual input differs: '+key)
  f=[words(d['features_words'],16) for d in before]
  beta=[words(d['beta_word'],1)[0] for d in before]
  if beta[0]!=beta[1] or not 0<beta[0]<=1:raise ValueError('Same positive beta')
  head=[words(d['original_selected_words'],376) for d in before]
  distance=sum((abs(a-b) for a,b in zip(*f)),F())
  for slot in range(4):
   a,b=(d['labels'][slot] for d in before)
   if not(33<=a<127 and 33<=b<127 and a!=b):raise ValueError('Four predeclared distinct label pairs')
   offset=slot*94;ia,ib=offset+a-33,offset+b-33
   d0=head[0][ia]-head[0][ib];d1=head[1][ib]-head[1][ia]
   upper=d0+d1+8*beta[0]*distance
   terms=[class_error(f[j],beta[j],head[j][k]) for j in range(2) for k in (ia,ib)]
   machine_upper=upper+sum(terms,F())
   both_current=all(before[j]['predicted_ascii'][slot]==before[j]['labels'][slot] for j in range(2))
   row={'slot':slot,'positions':[d['selected_positions'][slot] for d in before],'labels':[a,b],
        'original_pair_margins':[d0,d1],'feature_difference_L1':distance,'box':4,'beta':beta[0],
        'real_shared_margin_sum_upper':upper,'F64_error_terms':terms,'F64_error_sum':sum(terms,F()),
        'F64_shared_margin_sum_upper':machine_upper,'both_targets_impossible_in_shared_box':machine_upper<=0,
        'uniform_real_margin_upper':upper/2,'before_both_correct':both_current,
        'nonnegative_upper_is_not_feasibility':True}
   save('SLOT_'+str(slot)+'.RETURN.json',row)
   if machine_upper<=0 and both_current:raise AssertionError('Necessary condition contradicted by saved actual output')
   rows.append(row)
  after_inputs={name:pin((BASE/name).read_bytes()) for name in PINS}
  if after_inputs!=inputs or pin(Path(__file__).read_bytes())!=source:raise ValueError('Input/source changed')
 except BaseException as e:error={'type':type(e).__name__,'message':str(e)}
 result={'passed':error is None,'error':error,'source':source,'input_pins':inputs,'rows':rows,
         'complete_slot_returns':len(rows),'wall_seconds':time.monotonic()-start,
         'new_model_codec_target_optimizer_calls':0,'scope':'Necessary shared-head box condition on saved words; not training or arbitrary feature impossibility'}
 receipt=save('RESULT.json',result)
 print(json.dumps({'passed':result['passed'],'result':receipt,'complete_slots':len(rows),'excluded_slots':[v['slot'] for v in rows if v['both_targets_impossible_in_shared_box']]},sort_keys=True))
 return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
