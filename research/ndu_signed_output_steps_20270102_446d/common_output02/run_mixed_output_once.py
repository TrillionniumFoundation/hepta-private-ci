"""One new mixed-output execution on fixed saved development arrays."""
import argparse,ast,datetime,hashlib,json,os,platform,resource,signal,struct,sys,time
from fractions import Fraction as Q
from pathlib import Path
from exact_helpers import require,sha,fraction,encode,units,bits,exact,word,write_once
ROOT=Path(__file__).resolve().parent
BETA=Q(3602879701896397,1<<55)
AH=Q(2296835809958953,1<<51)
LIP=1+4*BETA
def execute(data,freeze,result):
 work={'new_exact_cross_ray_square_terms':0,'exact_mixture_source_words':0,
       'new_exact_mixed_Q_rows':0,'new_saved_A_linear_combinations':0,
       'actual_source_float_reads':0,'actual_output_words':0,'actual_quality_rows':0,
       'actual_target_word_checks':0,'new_target_ray_dot_products':0,
       'new_model_calls':0,'new_training':0,'new_tanh':0,'new_inverse_roots':0,
       'image_numeric_reads':0,'validation_test_numeric_reads':0,
       'prediction_arrays_written':0,'model_weights_written':0}
 result['work']=work
 saved=json.loads(data['EXACT_OOF_RAYS.private.json'])
 previous=json.loads(data['PREVIOUS_ROUNDING_RESULT.json'])
 previous_freeze=json.loads(data['PREVIOUS_ROUNDING_FREEZE.json'])
 recovered=json.loads(data['RECOVERED_AGGREGATES.json'])
 require(previous['passed'] and recovered['passed'] and recovered['recovery_only'],'prior records')
 require(previous['freeze_sha256']==sha(data['PREVIOUS_ROUNDING_FREEZE.json']),'previous freeze binding')
 require(recovered['freeze_sha256']==sha(data['RECOVERY_FREEZE.json']),'recovery freeze binding')
 require(previous['work']['source_words_checked']==1048576 and previous['work']['target_words_verified']==219723,'prior ranges')
 for name in ('EXACT_OOF_RAYS.private.json','INPUT_MANIFEST.json','speech.train.s16le',
              'speech.train.valid.u32le','OOF.0.npy','OOF.1.npy','OOF.2.npy','OOF.3.npy'):
  require(previous_freeze['inputs'][name]['bytes']==len(data[name]) and
          previous_freeze['inputs'][name]['sha256']==sha(data[name]),'original input '+name)
 cand=recovered['candidates'][1]
 require(cand['label']=='binary52_towards_zero','fixed candidate label')
 nums=recovered['binary52_integer_coefficients']
 require(len(nums)==4 and all(type(n) is int for n in nums),'integer coefficients')
 w=[Q(n,1<<52) for n in nums];wf=[float(x) for x in w]
 require(w==[fraction(x) for x in cand['weights']] and all(exact(f)==q for f,q in zip(wf,w)),'coefficient identity')
 l1=sum(map(abs,w),Q(0));require(0<l1<=1,'l1')
 lengths=list(struct.unpack('<64I',data['speech.train.valid.u32le']))
 require(lengths==saved['lengths'] and sum(lengths)==219723 and all(1<=n<=4096 for n in lengths),'lengths')
 records=json.loads(data['INPUT_MANIFEST.json'])['speech']['split_records']['train']['selected_records']
 groups={g:[i for i,r in enumerate(records) if r['speaker']==g] for g in recovered['group_order']}
 require(groups==recovered['group_indices'] and all(len(ii)==16 for ii in groups.values()),'groups')
 arrays=[]
 for j in range(4):
  raw=data[f'OOF.{j}.npy'];require(raw[:8]==b'\x93NUMPY\x01\x00','NPY version')
  off=10+struct.unpack_from('<H',raw,8)[0]
  require(off==128 and len(raw)==128+64*4096*8,'NPY size')
  require(ast.literal_eval(raw[10:off].decode('ascii').strip())=={'descr':'<f8','fortran_order':False,'shape':(64,4096)},'NPY header')
  arrays.append(raw)
 A=[];QQ=[];C=[fraction(x) for x in saved['rays'][0]['mse_C']]
 require(len(C)==64 and all(0<=x<=1 for x in C),'C range')
 for k,ray in enumerate(saved['rays']):
  require(ray['index']==k and [fraction(x) for x in ray['mse_C']]==C,'saved target')
  A.append([fraction(x) for x in ray['mse_A']]);QQ.append([fraction(x) for x in ray['mse_Q']])
  require(len(A[-1])==len(QQ[-1])==64,'saved rows')
 y0=[-Q(1,4)-c/2 for c in C];mixed_q=[];mixed_a=[]
 result['exact_mixed_Q_rows']=mixed_q
 for i,n in enumerate(lengths):
  square_sum=0
  for k in range(n):
   at=128+(i*4096+k)*8;mix=0
   for j in range(4):
    u=units(struct.unpack_from('<Q',arrays[j],at)[0])
    require(abs(u)<=1<<1074,'source range')
    mix+=nums[j]*u;work['exact_mixture_source_words']+=1
   square_sum+=mix*mix;work['new_exact_cross_ray_square_terms']+=1
  qi=Q(square_sum,n*(1<<2252))
  cauchy=l1*sum((abs(w[j])*QQ[j][i] for j in range(4)),Q(0))
  require(0<=qi<=cauchy<=1,'exact Q range and Cauchy')
  mixed_q.append(qi);mixed_a.append(sum((w[j]*A[j][i] for j in range(4)),Q(0)))
  work['new_exact_mixed_Q_rows']+=1;work['new_saved_A_linear_combinations']+=1
 source_means=[sum((y0[i] for i in ii),Q(0))/16 for ii in groups.values()]
 mu_box=((min(source_means)-4)/2,max(source_means)/2);group_bounds=[]
 for g,ii in groups.items():
  d=sum((mixed_a[i] for i in ii),Q(0))/32
  h=sum((y0[i]*mixed_a[i] for i in ii),Q(0))/32
  q=sum((mixed_q[i] for i in ii),Q(0))/32
  old=next(z for z in cand['groups'] if z['name']==g)
  require(d==fraction(old['d']) and h==fraction(old['h']) and q<=fraction(old['q_cauchy']),'recovered group binding')
  gamma=min((1+th*mu)*d-th*h for th in (4*BETA/9,BETA) for mu in mu_box)
  group_bounds.append({'name':g,'d':d,'h':h,'q_exact':q,'q_cauchy':fraction(old['q_cauchy']),'uniform_box_gamma':gamma})
 gamma=min(g['uniform_box_gamma'] for g in group_bounds)
 dmin=min(g['d'] for g in group_bounds);qmax=max(g['q_exact'] for g in group_bounds)
 result.update(weights=w,integer_coefficients=nums,group_bounds=group_bounds,uniform_mu_box=mu_box,
               uniform_gamma=gamma,exact_q_max=qmax)
 if not(gamma>0 and dmin>0 and qmax>0):
  result.update(candidate_constructed=False,uniform_actual_gain_positive=False,reason='no positive frozen direction bound')
  return
 curvature=(1+8*BETA)*qmax;cap=min(Q(1),gamma/curvature,dmin/qmax)
 require(cap>=Q(1,1<<1074),'no representable positive dyadic')
 alpha=Q(1);exponent=0
 while alpha>cap:alpha/=2;exponent+=1
 require(exponent<=1074,'step bound')
 af=float(alpha);require(exact(af)==alpha,'exact dyadic scalar')
 B=alpha*gamma-curvature*alpha*alpha/2;require(B>=alpha*gamma/2>0,'finite gain')
 result.update(candidate_constructed=True,alpha=alpha,alpha_exponent=-exponent,alpha_cap=cap,
               curvature=curvature,ideal_uniform_F_lower=B)
 pcm=struct.unpack('<262144h',data['speech.train.s16le'])
 base_errors=[fraction(x) for x in previous['baseline_quality_error_exact']]
 require(len(base_errors)==64 and len(previous['baseline_quality_words'])==64,'baseline row count')
 for i,old in enumerate(previous['baseline_quality_words']):
  v=float.fromhex(old['float_hex'])
  require(format(bits(v),'016x')==old['word_hex'],'baseline quality word')
  require(-4<=exact(v)<=0 and abs(exact(v)-y0[i])==base_errors[i],'baseline error')
 row_results=[];errors=[];mses=[];digest=hashlib.sha256()
 result['actual_rows']=row_results
 for i,n in enumerate(lengths):
  acc=0.0
  for k in range(n):
   at=128+(i*4096+k)*8;pred_sum=0.0
   for j in range(4):
    value=struct.unpack_from('<d',arrays[j],at)[0]
    product=wf[j]*value
    pred_sum=pred_sum+product;work['actual_source_float_reads']+=1
   predicted=af*pred_sum
   target=float(pcm[i*4096+k])/32768.0
   require(units(bits(target))==pcm[i*4096+k]<<1059,'target conversion')
   work['actual_target_word_checks']+=1
   digest.update(struct.pack('<Q',bits(predicted)))
   delta=predicted-target;squared=delta*delta;acc=acc+squared
   work['actual_output_words']+=1
  mse=acc/n;quality=-0.25-0.5*mse
  ideal_mse=C[i]-2*alpha*mixed_a[i]+alpha*alpha*mixed_q[i]
  ideal_quality=-Q(1,4)-ideal_mse/2
  require(-4<=ideal_quality<=0 and -4<=exact(quality)<=0,'candidate quality box')
  e=abs(exact(quality)-ideal_quality);errors.append(e);mses.append(mse)
  row_results.append({'row':i,'length':n,'mse':word(mse),'quality':word(quality),'ideal_quality':ideal_quality,'quality_error':e})
  work['actual_quality_rows']+=1
 Rmax=Q(0)
 for g,ii in groups.items():
  rec=next(x for x in group_bounds if x['name']==g)
  R=LIP*sum((base_errors[i]+errors[i] for i in ii),Q(0))/32
  local_B=alpha*rec['uniform_box_gamma']-(1+8*BETA)*rec['q_exact']*alpha*alpha/2
  ideal_drop=4*alpha*rec['d']-2*alpha*alpha*rec['q_exact']
  require(ideal_drop>=2*alpha*rec['d']>0,'per source MSE lower')
  rec.update(rounding_error=R,ideal_F_lower=local_B,actual_F_lower=local_B-R,
             ideal_MSE_decrease=ideal_drop,actual_F_lower_positive=local_B>R)
  Rmax=max(Rmax,R)
 net=B-Rmax;mse_sum=0.0
 for m in mses:mse_sum=mse_sum+m
 mean=mse_sum/64.0
 old_mean=previous['rows'][0]['baseline_native_mean_mse']
 bmf=float.fromhex(old_mean['float_hex']);require(format(bits(bmf),'016x')==old_mean['word_hex'],'baseline mean word')
 result.update(uniform_rounding_error=Rmax,uniform_actual_F_lower=net,
  uniform_actual_gain_positive=net>0,conditional_U_gain_lower=net/AH if net>0 else None,
  cost_budget_requires_quality_range_retained=True,
  remaining_quality_cost_strict_upper=net/LIP if net>0 else None,
  output_words_sha256=digest.hexdigest(),native_mean_mse=word(mean),
  previous_baseline_mean_mse=old_mean,native_mean_mse_word_drop=exact(bmf)-exact(mean),
  display={'alpha':format(float(alpha),'.17g'),'gamma':format(float(gamma),'.17g'),
   'q_max':format(float(qmax),'.17g'),'ideal_F_lower':format(float(B),'.17g'),
   'rounding_error':format(float(Rmax),'.17g'),'actual_F_lower':format(float(net),'.17g'),
   'native_mean_mse_word_drop':format(float(exact(bmf)-exact(mean)),'.17g')})
 require(work['exact_mixture_source_words']==878892 and work['new_exact_cross_ray_square_terms']==219723 and
  work['actual_source_float_reads']==878892 and work['actual_output_words']==219723 and
  work['actual_quality_rows']==64,'work reconciliation')
def main():
 p=argparse.ArgumentParser();p.add_argument('--freeze-sha256',required=True);args=p.parse_args()
 raw=(ROOT/'MIXED_FREEZE.json').read_bytes();require(sha(raw)==args.freeze_sha256,'freeze')
 fr=json.loads(raw)
 for n,pin in fr['sources'].items():
  b=(ROOT/n).read_bytes();require(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'source '+n)
 out=ROOT/'mixed_execution01';out.mkdir(exist_ok=False);start=time.perf_counter();cpu=time.process_time()
 write_once(out/'STARTED.json',{'freeze_sha256':args.freeze_sha256,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'automatic_retry':False})
 result={'schema':'hepta.m02.four-source-common-output-actual.v2','passed':False,
  'freeze_sha256':args.freeze_sha256,'automatic_retry':False,'uniform_actual_gain_positive':False}
 try:
  resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_CPU,(40,40))
  resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
  os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(10)
  signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('mixed wall limit')));signal.alarm(60)
  require(sys.version.split()[0]==fr['python_version'],'Python version')
  require(sha(Path(sys.executable).resolve().read_bytes())==fr['python_executable_sha256'],'Python executable')
  require((sys.float_info.radix,sys.float_info.mant_dig,sys.float_info.max_exp,sys.float_info.min_exp)==(2,53,1024,-1021),'binary64')
  require(not any(x in sys.modules for x in ('numpy','torch')),'stdlib only')
  data={}
  for n,pin in fr['inputs'].items():
   b=Path(pin['path']).read_bytes();require(len(b)==pin['bytes'] and sha(b)==pin['sha256'],'input '+n);data[n]=b
  execute(data,fr,result)
  require(all(Path(fr['inputs'][n]['path']).read_bytes()==b for n,b in data.items()),'input changed')
  require(all(sha((ROOT/n).read_bytes())==pin['sha256'] for n,pin in fr['sources'].items()),'source changed')
  require((ROOT/'MIXED_FREEZE.json').read_bytes()==raw,'freeze changed')
  result.update(passed=True,error=None,input_identity_before_after_equal=True,source_identity_before_after_equal=True,
   qualification={'fixed_development_sources_only':True,'arbitrary_mixture_of_four_fixed_sources':True,
    'image_law_unchanged_in_original_quality_box':True,'actual_F_scalar_or_H_inverse_executed':False,
    'new_model_or_training_calls':False,'tensor_weight_mapping_qualified':False,
    'actual_execution_cost_to_quality_measured':False,'fresh_cross_source_adoption':False,
    'production_adoption_authorized':False,'old_failed_validation_retained':True})
 except BaseException as e:
  result['error']=type(e).__name__+': '+str(e);raise
 finally:
  signal.alarm(0)
  result['runtime']={'elapsed_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
   'python':sys.version,'platform':platform.platform(),'max_rss_KiB_Linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
   'cpu_affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),
   'rlimit_as':resource.getrlimit(resource.RLIMIT_AS),'rlimit_cpu':resource.getrlimit(resource.RLIMIT_CPU)}
  write_once(out/'RESULT.json',result)
 print(json.dumps({'calculation_completed':True,'uniform_actual_gain_positive':result['uniform_actual_gain_positive'],
   'display':result.get('display'),'work':result['work'],'runtime':result['runtime']}))
if __name__=='__main__':main()
