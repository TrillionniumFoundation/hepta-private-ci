"""Analytic box-admissible amplitude and eight NEW affine reference calls."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,os,resource,signal,struct,time,traceback

PACKAGE=Path(__file__).resolve().parent
BASE=Path('/workspace/scratch/29c21622cfa1/root_direct_text_boundary_actual_v1/original/science')
ROOT=PACKAGE/'first_reference_v2'
PINS={
 'RAW_before_0.json':(26211,'b456eec12c0c1fcc970004227d83ffcdf3b73bd413863dc6f7d909bd9267a608'),
 'RAW_before_1.json':(26212,'0e4469b329ae4131e9ecb5cf2bcb225db22ca66cfa08d6751c81e0e5b4f347a0'),
 'RAW_after_0.json':(26210,'b51be0ac9e51a4d57f66f6c50412f304ea0aa108f2457eb215c27495a688ea2e'),
 'RAW_after_1.json':(26211,'1a0a1a22472bcef32d2c02b0c2e8ff5535863b0b7c55c632f0d46bb865d7e4d5')}
COUNTS={'construction_requests':0,'construction_returns':0,'construction_durable_returns':0,
        'reference_requests':0,'reference_returns':0,'reference_durable_returns':0,
        'F64_multiplications':0,'F64_additions':0,'firstmax_comparisons':0}
MEMBERS=[]
OUTPUT_BYTES=0

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def words(s,n):
 raw=bytes.fromhex(s)
 if len(raw)!=8*n:raise ValueError('Complete F64 array')
 vals=struct.unpack('<'+'d'*n,raw)
 if not all(math.isfinite(v) for v in vals):raise ValueError('Finite actual words')
 return tuple(F.from_float(v) for v in vals)
def encode(x):
 if type(x) is F:return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
 if type(x) is float and not math.isfinite(x):return {'nonfinite_f64le':struct.pack('<d',x).hex()}
 if type(x) in (tuple,list):return [encode(v) for v in x]
 if type(x) is dict:return {k:encode(v) for k,v in x.items()}
 return x
def save_bytes(name,raw):
 global OUTPUT_BYTES
 if '/' in name or '\\' in name or len(raw)>2<<20 or OUTPUT_BYTES+len(raw)>16<<20 or len(MEMBERS)>=64:
  raise ValueError('Bounded flat output')
 with (ROOT/name).open('xb') as h:h.write(raw);h.flush();os.fsync(h.fileno())
 d=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 if (ROOT/name).read_bytes()!=raw:raise IOError('Full durable return readback')
 record={'path':name,**pin(raw)};MEMBERS.append(record);OUTPUT_BYTES+=len(raw)
 return record
def save(name,value):return save_bytes(name,(json.dumps(encode(value),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())
def sgn(x):return (x>0)-(x<0)
def make_slot(slot,features,head,labels,beta):
 a,b=labels;ia,ib=a-33,b-33
 d0=head[0][ia]-head[0][ib];d1=head[1][ib]-head[1][ia]
 v=tuple(sgn(x-y) for x,y in zip(*features))
 background=tuple(sgn(x+y) for x,y in zip(*features))
 intercept=(d1-d0)/(2*beta)
 slope=sum((F(v[k])*(features[0][k]+features[1][k]) for k in range(16)),F())
 if slope==0:
  lower,upper=F(0),F(4)
  feasible=abs(intercept)<=8
 else:
  endpoints=sorted(((intercept-8)/slope,(intercept+8)/slope))
  lower,upper=max(F(0),endpoints[0]),min(F(4),endpoints[1])
  feasible=lower<=upper
 amplitude=upper if feasible else None
 delta=intercept-amplitude*slope if feasible else None
 distance=sum((abs(x-y) for x,y in zip(*features)),F())
 result={'slot':slot,'labels':labels,'difference_sign':v,'background_sign':background,
         'd0':d0,'d1':d1,'bias_intercept':intercept,'bias_slope':slope,
         'amplitude_interval':[lower,upper],'amplitude':amplitude,
         'bias_difference':delta,'bias_difference_in_domain':feasible,
         'feature_distance_L1':distance,
         'real_pair_margin':(d0+d1)/2+amplitude*beta*distance if feasible else None}
 if not feasible:
  result.update({'weights':None,'biases':None,'status':'NO_ADMISSIBLE_EQUALIZING_AMPLITUDE'})
  return result
 c=4-abs(delta)/2
 weights=[tuple(F(-4*z) for z in background) for _ in range(94)]
 biases=[F(-4) for _ in range(94)]
 weights[ia]=tuple(amplitude*z for z in v);weights[ib]=tuple(-amplitude*z for z in v)
 biases[ia]=c+delta/2;biases[ib]=c-delta/2
 result.update({'weights':weights,'biases':biases,'common_bias':c,'status':'CONSTRUCTED'})
 return result
def forward_reference(features,head,weights,bias,beta):
 products=[];partial=[];affine=[];scaled=[];output=[]
 progress={'class':0,'products_in_class':0,'classes_completed':0}
 try:
  for k in range(94):
   progress.update({'class':k,'products_in_class':0})
   pp=[];ps=[];products.append(pp);partial.append(ps)
   total=weights[k][0]*features[0];COUNTS['F64_multiplications']+=1
   pp.append(total);ps.append(total);progress['products_in_class']=1
   for j in range(1,16):
    product=weights[k][j]*features[j];COUNTS['F64_multiplications']+=1
    total=total+product;COUNTS['F64_additions']+=1
    pp.append(product);ps.append(total);progress['products_in_class']=j+1
   value=total+bias[k];COUNTS['F64_additions']+=1
   affine.append(value)
   change=beta*value;COUNTS['F64_multiplications']+=1
   scaled.append(change)
   out=head[k]+change;COUNTS['F64_additions']+=1
   output.append(out)
   progress['classes_completed']=k+1
  best=0
  for k in range(1,94):
   COUNTS['firstmax_comparisons']+=1
   if output[k]>output[best]:best=k
  return {'products':products,'partial_sums':partial,'affine':affine,'scaled':scaled,
          'output':output,'predicted_ascii':best+33,'progress':progress,'counts_at_return':dict(COUNTS)}
 except BaseException as exc:
  return {'error':{'type':type(exc).__name__,'message':str(exc)},'products':products,'partial_sums':partial,
          'affine':affine,'scaled':scaled,'output_prefix':output,'progress':progress,'counts_at_return':dict(COUNTS)}
def main():
 ROOT.mkdir(exist_ok=False)
 resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
 resource.setrlimit(resource.RLIMIT_CPU,(10,15))
 def timeout(*_):raise TimeoutError('20 second finite reference bound')
 signal.signal(signal.SIGALRM,timeout);signal.alarm(20)
 start=time.monotonic();source=pin(Path(__file__).read_bytes());protocol=pin((PACKAGE/'PROTOCOL_ZH.md').read_bytes())
 error=None;rows=[];constructs=[];inputs={};parameters=None
 save('REQUEST.json',{'schema':'ndu.shared-text-construct.reference-request.v2','source':source,'protocol':protocol,
      'input_pins':PINS,'four_fixed_slots':[0,1,2,3],'new_reference_forward_calls_planned':8,
      'new_original_model_codec_target_native_calls':0,'new_candidate_constructions_planned':4,'auto_retry':False})
 try:
  data={}
  for name,(length,digest) in PINS.items():
   raw=(BASE/name).read_bytes()
   if pin(raw)!={'bytes':length,'sha256':digest}:raise ValueError('Fixed original input '+name)
   data[name]=json.loads(raw);inputs[name]=pin(raw)
  before=[data['RAW_before_'+str(j)+'.json'] for j in range(2)]
  after=[data['RAW_after_'+str(j)+'.json'] for j in range(2)]
  for j in range(2):
   for key in ('packet_identity','selected_positions','labels','features_words','original_selected_words','beta_word'):
    if before[j][key]!=after[j][key]:raise ValueError('Same original inputs: '+key)
  features=[words(d['features_words'],16) for d in before]
  beta=[words(d['beta_word'],1)[0] for d in before]
  if beta[0]!=beta[1] or not 0<beta[0]<=1:raise ValueError('Common original beta')
  heads=[words(d['original_selected_words'],376) for d in before]
  for slot in range(4):
   labels=tuple(d['labels'][slot] for d in before)
   if not(33<=labels[0]<127 and 33<=labels[1]<127 and labels[0]!=labels[1]):raise ValueError('Fixed distinct labels')
   selected=[h[94*slot:94*(slot+1)] for h in heads]
   COUNTS['construction_requests']+=1
   save('CONSTRUCT_%d.REQUEST.json'%slot,{'slot':slot,'features':features,'head':selected,'labels':labels,'beta':beta[0]})
   value=make_slot(slot,features,selected,labels,beta[0]);COUNTS['construction_returns']+=1
   save('CONSTRUCT_%d.RETURN.json'%slot,value);COUNTS['construction_durable_returns']+=1
   constructs.append(value)
  if all(v['bias_difference_in_domain'] for v in constructs):
   ww=[[[float(x) for x in row] for row in c['weights']] for c in constructs]
   bb=[[float(x) for x in c['biases']] for c in constructs]
   flatw=[x for slot in ww for row in slot for x in row];flatb=[x for slot in bb for x in slot]
   if len(flatw)!=6016 or len(flatb)!=376 or any(not math.isfinite(x) or abs(x)>4 for x in flatw+flatb):
    raise ValueError('Complete rounded candidate parameter words and original box')
   parameters={'T_weight':save_bytes('T_weight.f64le',struct.pack('<6016d',*flatw)),
               'T_bias':save_bytes('T_bias.f64le',struct.pack('<376d',*flatb)),
               'shapes':{'T_weight':[4,94,16],'T_bias':[4,94]},'words':6392,'box':4}
   save('PARAMETERS.json',parameters)
   for slot in range(4):
    for j in range(2):
     f=[float(x) for x in features[j]];h=[float(x) for x in heads[j][94*slot:94*(slot+1)]]
     label=before[j]['labels'][slot];prefix='REF_%d_%d'%(slot,j)
     COUNTS['reference_requests']+=1
     save(prefix+'.REQUEST.json',{'row':j,'slot':slot,'features':f,'head':h,'weights':ww[slot],'bias':bb[slot],
          'beta':float(beta[0]),'label':label,'position':before[j]['selected_positions'][slot]})
     returned=forward_reference(f,h,ww[slot],bb[slot],float(beta[0]));COUNTS['reference_returns']+=1
     retained=save(prefix+'.RETURN.json',returned);COUNTS['reference_durable_returns']+=1
     if 'error' in returned:raise ValueError('Retained reference failure')
     vals=returned['output']
     if not all(math.isfinite(x) for seq in ('products','partial_sums') for row in returned[seq] for x in row):raise ValueError('Finite intermediate F64')
     if not all(math.isfinite(x) for seq in ('affine','scaled','output') for x in returned[seq]):raise ValueError('Finite output F64')
     target=label-33;ordered=sorted(range(94),key=lambda k:(-vals[k],k))
     if ordered[0]+33!=returned['predicted_ascii']:raise AssertionError('Independent firstmax ordering')
     exact=[heads[j][94*slot+k]+beta[0]*(sum((F.from_float(ww[slot][k][q])*features[j][q] for q in range(16)),F())+F.from_float(bb[slot][k])) for k in range(94)]
     other=max(vals[k] for k in range(94) if k!=target)
     row={'slot':slot,'row':j,'position':before[j]['selected_positions'][slot],'target':label,
          'before_prediction':before[j]['predicted_ascii'][slot],'after_Direct_prediction':after[j]['predicted_ascii'][slot],
          'reference_prediction':returned['predicted_ascii'],'correct':returned['predicted_ascii']==label,
          'target_rank_first_tie':ordered.index(target)+1,'target_margin':F.from_float(vals[target])-F.from_float(other),
          'real_output_of_rounded_candidate':exact,
          'F64_minus_real_output':tuple(F.from_float(x)-y for x,y in zip(vals,exact)),
          'retained_full_return':retained}
     save(prefix+'.CHECKS.json',row);rows.append(row)
   if COUNTS!={'construction_requests':4,'construction_returns':4,'construction_durable_returns':4,
               'reference_requests':8,'reference_returns':8,'reference_durable_returns':8,
               'F64_multiplications':12784,'F64_additions':12784,'firstmax_comparisons':744}:
    raise AssertionError('Fixed construction and eight-forward accounting')
  after_inputs={name:pin((BASE/name).read_bytes()) for name in PINS}
  if after_inputs!=inputs or pin(Path(__file__).read_bytes())!=source or pin((PACKAGE/'PROTOCOL_ZH.md').read_bytes())!=protocol:
   raise ValueError('Source/protocol/input changed')
  save('INPUTS_AFTER.json',after_inputs)
 except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
 finally:signal.alarm(0)
 compact=[{k:v for k,v in row.items() if k not in ('real_output_of_rounded_candidate','F64_minus_real_output')} for row in rows]
 result={'schema':'ndu.shared-text-construct.reference-result.v2','execution_passed':error is None,'error':error,
         'candidate_correct_all_eight':len(rows)==8 and all(row['correct'] for row in rows),
         'all_bias_differences_in_domain':len(constructs)==4 and all(c['bias_difference_in_domain'] for c in constructs),
         'rows':compact,'parameters':parameters,'counts':dict(COUNTS),'source':source,'protocol':protocol,'inputs':inputs,
         'wall_seconds':time.monotonic()-start,'original_model_codec_native_calls':0,'new_target_source_reads':0,
         'scope':'NEW fixed-head affine reference candidate on two exposed development examples; not original model/codec/NDU or holdout evaluation'}
 result_pin=save('RESULT.json',result)
 for item in MEMBERS:
  if pin((ROOT/item['path']).read_bytes())!={k:item[k] for k in ('bytes','sha256')}:raise IOError('Full output manifest readback')
 save('FILE_MANIFEST.json',{'members':list(MEMBERS),'result':result_pin,'all_full_readback':True})
 print(json.dumps({'execution_passed':result['execution_passed'],'candidate_correct_all_eight':result['candidate_correct_all_eight'],
                   'counts':COUNTS,'result':result_pin,'error':error},sort_keys=True))
 return 0 if error is None else 1
if __name__=='__main__':raise SystemExit(main())
