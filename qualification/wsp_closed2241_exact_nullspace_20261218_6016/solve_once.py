"""One deterministic rational elimination; exact verification, no model or optimizer."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,json,math,os,platform,resource,sys,time,traceback

START=time.monotonic();CPU=time.process_time();OUTPUT_BYTES=0
COUNTS={'exact_linear_systems_entered':0,'forward_eliminations_entered':0,'forward_eliminations_completed':0,
 'back_substitutions_entered':0,'back_substitutions_completed':0,'pivots':0,
 'model_forwards':0,'Actor':0,'DP':0,'LP':0,'backward':0,'new_checkpoints':0,'new_policies':0}
METRICS={'maximum_stored_numerator_bits':0,'maximum_stored_denominator_bits':0,'maximum_temporary_bound_bits':0}
STORED_BITS=16384;TEMP_BITS=32769;ZERO=F(0);ONE=F(1)
def need(ok,text):
 if not ok:raise ValueError(text)
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(x):
 if isinstance(x,F):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,(list,tuple)):return [clean(v) for v in x]
 return x
def emit(event,**fields):
 global OUTPUT_BYTES
 row={'event':event,**fields};b=(json.dumps(clean(row),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 need(OUTPUT_BYTES+len(b)<=700000,'aggregate scientific stdout cap')
 sys.stdout.buffer.write(b);sys.stdout.buffer.flush();OUTPUT_BYTES+=len(b)
def checked(x):
 nb=abs(x.numerator).bit_length();db=x.denominator.bit_length()
 METRICS['maximum_stored_numerator_bits']=max(METRICS['maximum_stored_numerator_bits'],nb)
 METRICS['maximum_stored_denominator_bits']=max(METRICS['maximum_stored_denominator_bits'],db)
 need(nb<=STORED_BITS and db<=STORED_BITS,'stored rational bit limit');return x
def temp(*sizes):
 m=max(sizes,default=0);METRICS['maximum_temporary_bound_bits']=max(METRICS['maximum_temporary_bound_bits'],m)
 need(m<=TEMP_BITS,'pre-operation rational temporary bit bound')
def add(a,b):
 temp(max(abs(a.numerator).bit_length()+b.denominator.bit_length(),abs(b.numerator).bit_length()+a.denominator.bit_length())+1,
      a.denominator.bit_length()+b.denominator.bit_length());return checked(a+b)
def neg(a):return checked(-a)
def sub(a,b):return add(a,neg(b))
def mul(a,b):
 temp(abs(a.numerator).bit_length()+abs(b.numerator).bit_length(),a.denominator.bit_length()+b.denominator.bit_length())
 return checked(a*b)
def div(a,b):
 need(b!=0,'nonzero frozen pivot')
 temp(abs(a.numerator).bit_length()+b.denominator.bit_length(),a.denominator.bit_length()+abs(b.numerator).bit_length())
 return checked(a/b)
def rat(o):
 need(type(o) is dict and set(o)=={'numerator','denominator'},'fraction fields')
 n,d=o['numerator'],o['denominator'];need(type(n) is str and type(d) is str and len(n)<=5000 and len(d)<=5000,'fraction strings')
 ni,di=int(n),int(d);need(str(ni)==n and str(di)==d and di>0,'canonical fraction integers')
 v=checked(F(ni,di));need(v.numerator==ni and v.denominator==di,'reduced rational');return v
def f64(s):
 need(type(s) is str and len(s)==16 and all(c in '0123456789abcdef' for c in s),'canonical F64 word')
 word=int(s,16);sign=-1 if word>>63 else 1;e=(word>>52)&2047;mantissa=word&((1<<52)-1)
 need(e!=2047,'finite saved F64 word')
 if e:mantissa|=1<<52;power=e-1075
 else:power=-1074
 value=F(sign*mantissa*(1<<power),1) if power>=0 else F(sign*mantissa,1<<(-power))
 return checked(value)
def profile():
 import fractions
 p=Path(sys.executable);fb=Path(fractions.__file__).read_bytes()
 return {'python_version':sys.version,'implementation':platform.python_implementation(),'executable':str(p),
  'executable_sha256':sha(p.read_bytes()),'fractions_source_sha256':sha(fb),'platform':platform.platform(),
  'isolated':sys.flags.isolated,'no_site':sys.flags.no_site,'cpu_affinity':sorted(os.sched_getaffinity(0)),
  'rlimit_cpu':list(resource.getrlimit(resource.RLIMIT_CPU)),'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),
  'rlimit_fsize':list(resource.getrlimit(resource.RLIMIT_FSIZE)),'integer_arithmetic':'Python int and stdlib Fraction only'}
def run():
 need(len(sys.argv)==5,'witness path/hash and protocol path/hash')
 witness_path,digest,protocol_path,protocol_digest=sys.argv[1:]
 raw=Path(witness_path).read_bytes();praw=Path(protocol_path).read_bytes()
 need(sha(raw)==digest and sha(praw)==protocol_digest,'witness and protocol SHA')
 P=json.loads(praw);need(P['schema']=='hepta.closed2241-exact-nullspace-solve-once.v1','protocol schema')
 need(P['worker_sha256']==sha(Path(__file__).read_bytes()),'frozen worker SHA')
 need(P['witness']['sha256']==digest and P['witness']['bytes']==len(raw),'frozen witness extent')
 need(P['matrix_shape']==[49,50] and P['integerization_power']==69,'fixed dimensions/grid')
 need(P['positive_ideal_rhs_only'] and P['original_R4_outer_check'] and not P['zero_rhs_strict_branch_allowed'],'fixed proof branches')
 need(P['stored_fraction_bits']==STORED_BITS and P['temporary_bound_bits']==TEMP_BITS,'frozen bit guards')
 observation=profile()
 need(observation['implementation']=='CPython' and sys.version_info>=(3,11),'qualified standard integer implementation')
 need(observation['isolated']==observation['no_site']==1 and len(observation['cpu_affinity'])==1,'isolated single CPU')
 need(observation['rlimit_cpu']==[45,45] and observation['rlimit_as']==[268435456,268435456] and observation['rlimit_fsize']==[1048576,1048576],'hard resource limits active before computation')
 emit('PROFILE_BEFORE',profile=observation,protocol_sha256=protocol_digest,witness_sha256=digest,counts=COUNTS.copy())
 decompressed=gzip.decompress(raw);need(len(decompressed)==P['witness']['uncompressed_bytes'] and sha(decompressed)==P['witness']['uncompressed_sha256'],'inner witness extent/SHA')
 W=json.loads(decompressed);need(W['schema']=='hepta.closed2241-exact-nullspace-original50.v1','witness schema')
 need(W['source_pins']==P['source_pins'] and W['full_source_hashes_checked_before_extraction'],'three original complete source bindings')
 rows=W['rows'];need(len(rows)==50 and [r['support_order'] for r in rows]==list(range(50)),'fixed support order')
 original_ids=[r['original_comparison_row'] for r in rows]
 need(original_ids==P['original_comparison_indices'] and original_ids==sorted(set(original_ids)),'original row selection')
 need(len({r['saved_position'] for r in rows})==50,'distinct states')
 H=[];signs=[];weights=[];ideal=[];outer=[]
 for r in rows:
  w,u=r['winner'],r['competitor'];need((w==1 and u in (4,5)) or (u==1 and w in (4,5)),'WAIT-only matrix')
  sign=1 if w==1 else -1;need(r['WAIT_sign']==sign and r['original_strict_comparison']==(u<w),'row sign/tie identity')
  need(r['fixed_terminal_action']==(u if w==1 else w),'fixed terminal column')
  need(len(r['hidden49_F64_words'])==49,'hidden dimension')
  h=[f64(x) for x in r['hidden49_F64_words']]
  need(all(abs(x)<=1 and (x*(1<<69)).denominator==1 for x in h) and h[48]==1,'qualified H grid/range/bias')
  lam=rat(r['original_positive_lambda']);need(lam>0,'original positive free values')
  H.append(h);signs.append(sign);weights.append(lam)
  ideal.append(mul(F(sign),f64(r['fixed_terminal_F64_word'])))
  outer.append(rat(r['original_R4_outer_rhs']))
 need(W['historical_full196_L2_radius_squared']==16 and W['all_actual_finite_F32_original_radius_solutions_satisfy_original_outer'],'original R4 necessary-outer contract')
 original_matrix=[[mul(F(signs[i]*(1<<69)),H[i][j]) for i in range(50)] for j in range(49)]
 need(all(x.denominator==1 for row in original_matrix for x in row),'exact uniform integerization')
 matrix=[row[:] for row in original_matrix]
 emit('INPUTS_VERIFIED',matrix_shape=[49,50],source_pins=W['source_pins'],original_comparison_indices=original_ids,
  integerization_power=69,counts=COUNTS.copy(),no_rank_or_elimination_before_this_event=True)
 COUNTS['exact_linear_systems_entered']=1;COUNTS['forward_eliminations_entered']=1
 emit('ELIMINATION_ENTERED',counts=COUNTS.copy(),column_order='0..49',pivot_row_choice='smallest current unused row with nonzero entry')
 pivot_columns=[];row_permutation=list(range(49));rank=0;swaps=[]
 for col in range(50):
  selected=next((i for i in range(rank,49) if matrix[i][col]!=0),None)
  if selected is None:continue
  if selected!=rank:
   matrix[rank],matrix[selected]=matrix[selected],matrix[rank]
   row_permutation[rank],row_permutation[selected]=row_permutation[selected],row_permutation[rank]
   swaps.append([rank,selected])
  pivot=matrix[rank][col]
  for i in range(rank+1,49):
   if matrix[i][col]==0:continue
   factor=div(matrix[i][col],pivot)
   for j in range(col+1,50):matrix[i][j]=sub(matrix[i][j],mul(factor,matrix[rank][j]))
   matrix[i][col]=ZERO
  pivot_columns.append(col);rank+=1;COUNTS['pivots']=rank
  emit('PIVOT_COMPLETED',rank=rank,column=col,selected_row_before_swap=selected,row_permutation=row_permutation,
   integer_metrics=METRICS.copy(),CPU_seconds=time.process_time()-CPU)
  if rank==49:break
 COUNTS['forward_eliminations_completed']=1
 free_columns=[j for j in range(50) if j not in pivot_columns]
 need(len(free_columns)==50-rank and len(free_columns)>=1,'at least one frozen positive free variable')
 need(all(all(v==0 for v in row) for row in matrix[rank:]),'zero residual echelon rows')
 candidate=[ZERO]*50
 for j in free_columns:candidate[j]=weights[j]
 emit('ELIMINATION_COMPLETED',rank=rank,pivot_columns=pivot_columns,free_columns=free_columns,
  row_swaps=swaps,final_row_permutation=row_permutation,free_values=[{'index':j,'value':weights[j]} for j in free_columns],counts=COUNTS.copy())
 COUNTS['back_substitutions_entered']=1
 for i in range(rank-1,-1,-1):
  col=pivot_columns[i];total=ZERO
  for j in range(col+1,50):total=add(total,mul(matrix[i][j],candidate[j]))
  candidate[col]=div(neg(total),matrix[i][col])
 COUNTS['back_substitutions_completed']=1
 residuals=[]
 for row in original_matrix:
  total=ZERO
  for a,b in zip(row,candidate):total=add(total,mul(a,b))
  residuals.append(total)
 nonnegative=all(x>=0 for x in candidate);zeros=[i for i,x in enumerate(candidate) if x==0];negative=[i for i,x in enumerate(candidate) if x<0]
 residual_zero=all(x==0 for x in residuals);free_unchanged=all(candidate[j]==weights[j] for j in free_columns)
 base={'counts':COUNTS.copy(),'rank':rank,'pivot_columns':pivot_columns,'free_columns':free_columns,'row_swaps':swaps,
  'lambda_prime':candidate,'all_49_scaled_residuals':residuals,'scaled_residuals_exactly_zero':residual_zero,
  'all_free_values_equal_original_lambda':free_unchanged,'nonnegative':nonnegative,'zero_indices':zeros,'negative_indices':negative,
  'nonzero_candidate':any(x!=0 for x in candidate),'multiplier_clipping':False,'support_reselection':False,'automatic_retry':False}
 emit('SINGLE_CANDIDATE',**base)
 need(residual_zero and free_unchanged,'exact original-matrix/free-value verification')
 if not nonnegative:return {**base,'status':'FAILED_NEGATIVE_MULTIPLIER','ideal_real_head_infeasible_proved':False,'original_R4_F32_infeasible_reverified':False}
 need(any(x>0 for x in candidate),'nonzero nonnegative combination')
 bsum=ZERO;csum=ZERO
 for lam,b,c in zip(candidate,ideal,outer):bsum=add(bsum,mul(lam,b));csum=add(csum,mul(lam,c))
 ideal_proved=bsum>0;R4_proved=csum>0
 return {**base,'status':'BOTH_FIXED_SCOPE_CONTRADICTIONS_PROVED' if ideal_proved and R4_proved else 'UNRESOLVED_ONE_OR_BOTH_STRICT_POSITIVITY_GATES',
  'weighted_ideal_saved_terminal_rhs':bsum,'weighted_original_R4_outer_rhs':csum,
  'ideal_real_head_infeasible_proved':ideal_proved,'original_R4_F32_infeasible_reverified':R4_proved,
  'zero_rhs_strict_branch_used':False,'unbounded_F32_infeasibility_claim':False,
  'ideal_scope':'Only these fixed labels, original H49, saved binary64 terminal constants and an ideal real linear WAIT head; no radius bound is used for this ideal statement.',
  'F32_scope':'Only original fixed2241 H/body/Belief/labels and qualified Actor arithmetic with full196 L2 distance to original R <= 4. The original RHS retains its radius-dependent rounding allowance.',
  'no_claim_about_alternative_safe_actions_global_NDU_or_unique_fault_neuron':True}

def main():
 if hasattr(sys,'set_int_max_str_digits'):sys.set_int_max_str_digits(20000)
 code=0
 try:result=run();code=0 if result['status']=='BOTH_FIXED_SCOPE_CONTRADICTIONS_PROVED' else 1
 except BaseException as error:
  code=1;result={'status':'FAILED_CLOSED','error':repr(error),'traceback':traceback.format_exc(),
   'counts':COUNTS.copy(),'ideal_real_head_infeasible_proved':False,'original_R4_F32_infeasible_reverified':False,'automatic_retry':False}
 result.update(integer_metrics=METRICS.copy(),CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-START,
  maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 emit('RESULT',result=result);raise SystemExit(code)
if __name__=='__main__':main()
