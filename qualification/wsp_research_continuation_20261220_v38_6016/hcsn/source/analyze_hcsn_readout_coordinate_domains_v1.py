"""Exact 48-row coordinate domains; no trajectories, optimizer, or new holdout."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,os,resource,signal,struct,sys,time
ROOT=Path('/tmp/wsp601614-hcsn-coordinate-domains-20261220-v1')
ORIGINAL=Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1')
KEY='wsp601614-hcsn-fixed-readout-coordinate-domains-20261220-v1'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(c,s):
 if not c:raise ValueError(s)
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
def prior(x):return F(int(x['numerator']),int(x['denominator']))
def word(w):
 need(type(w)is int and 0<=w<1<<64,'binary64 word')
 v=struct.unpack('<d',struct.pack('<Q',w))[0];need(math.isfinite(v),'finite stored value');return F(v)
def write(p,v):
 b=(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb')as f:f.write(b)
 return {'bytes':len(b),'sha256':sha(b)}
def main():
 for k,v in ((resource.RLIMIT_CPU,(10,12)),(resource.RLIMIT_AS,(256<<20,256<<20)),(resource.RLIMIT_FSIZE,(1<<20,1<<20)),(resource.RLIMIT_NOFILE,(32,32)),(resource.RLIMIT_CORE,(0,0))):resource.setrlimit(k,v)
 signal.alarm(15);need(sys.flags.isolated and len(sys.argv)==1,'isolated exact request')
 pb=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(pb)
 need(p['key']==KEY and sha(Path(__file__).read_bytes())==p['worker_sha256'],'frozen source')
 out=ROOT/'actual';out.mkdir(exist_ok=False)
 write(out/'CLAIM.json',{'key':KEY,'pid':os.getpid(),'protocol_sha256':sha(pb),'automatic_retry':False})
 t0,c0=time.monotonic(),time.process_time();raw={}
 for i in p['inputs']:
  b=(ORIGINAL/i['path']).read_bytes();need(len(b)==i['bytes']and sha(b)==i['sha256'],'complete input pin');raw[i['role']]=b
 c,rows,old=(json.loads(raw[k])for k in ('contract','rows','previous'))
 need(old['completed']and old['all_original_inputs_unchanged'],'completed predecessor')
 need(len(rows)==48 and all(len(r)==10 for r in rows),'original48 rows')
 need(sha(b''.join(struct.pack('<Q',w)for r in rows for w in r))=='d18bbe4f83ca66bf26bee56afe2088f290879cd55c76c664b715bf8b1467d928','same row words')
 h=c['base']['readout'];need(h['weight']['shape']==[1,7]and h['bias']['shape']==[1],'eight coordinates')
 words=h['weight']['bits']+h['bias']['bits'];w=list(map(word,words));X=[[word(v)for v in r[:7]]+[F(1)]for r in rows]
 oldrows=old['shadow']['all_rows'];need([r['row']for r in oldrows]==list(range(48)),'previous order')
 errors=[prior(r['exact_base_error'])for r in oldrows];base=prior(old['shadow']['exact_real_base_MSE'])
 need(sum((e*e for e in errors),F(0))/48==base,'saved exact MSE')
 names=c['graph']['ordered_features']+['bias'];need(len(names)==8,'coordinate semantics');results=[]
 counts={'coordinate_domains':0,'row_interval_checks':0,'stored_endpoint_squared_error_checks':0,'nonzero_stored_edits':0,'zero_feature_columns':0,'new_full_head_replays':0,'baseline_error_recomputations':0,'new_body_steps':0,'optimizer_calls':0,'backward_calls':0,'new_labels':0,'checkpoint_files_created':0}
 for j in range(8):
  lo=hi=None;intervals=[];cross=energy=F(0)
  for i,(x,e)in enumerate(zip(X,errors)):
   d=x[j];cross+=e*d;energy+=d*d;counts['row_interval_checks']+=1
   if not d:intervals.append({'row':i,'zero_coefficient':True});continue
   z=-2*e/d;a,b=min(F(0),z),max(F(0),z);lo=a if lo is None else max(lo,a);hi=b if hi is None else min(hi,b)
   intervals.append({'row':i,'lower':rat(a),'upper':rat(b)})
  need((lo is None)==(hi is None),'joint endpoints')
  if not energy:
   need(lo is None and not cross,'zero column');delta=F(0);unconstrained=None;counts['zero_feature_columns']+=1
  else:
   need(lo is not None and lo<=0<=hi,'incumbent contained');unconstrained=-cross/energy;delta=min(hi,max(lo,unconstrained))
  candidate=float(w[j]+delta);need(math.isfinite(candidate),'finite endpoint')
  newword=struct.unpack('<Q',struct.pack('<d',candidate))[0];sd=F(candidate)-w[j]
  counts['nonzero_stored_edits']+=int(newword!=words[j])
  changes=[2*e*x[j]*sd+x[j]*x[j]*sd*sd for x,e in zip(X,errors)]
  counts['stored_endpoint_squared_error_checks']+=len(changes)
  results.append({'coordinate':j,'feature':names[j],'complete_real_interval':{'lower':rat(lo)if lo is not None else None,'upper':rat(hi)if hi is not None else None,'null_means_zero_column':lo is None,'lower_binding_rows':[r['row']for r in intervals if 'lower'in r and prior(r['lower'])==lo],'upper_binding_rows':[r['row']for r in intervals if 'upper'in r and prior(r['upper'])==hi]},'real_unconstrained_optimum':rat(unconstrained)if unconstrained is not None else None,'real_constrained_optimum':rat(delta),'real_optimum_MSE_change':rat((2*cross*delta+energy*delta*delta)/48),'base_word_hex':f'{words[j]:016x}','stored_endpoint_word_hex':f'{newword:016x}','stored_endpoint_delta':rat(sd),'stored_endpoint_MSE_change':rat(sum(changes,F(0))/48),'stored_endpoint_MSE':rat(base+sum(changes,F(0))/48),'improved_rows':[i for i,d in enumerate(changes)if d<0],'worsened_rows':[i for i,d in enumerate(changes)if d>0],'equal_rows':[i for i,d in enumerate(changes)if d==0],'all_row_intervals':intervals})
  counts['coordinate_domains']+=1
 for i in p['inputs']:need((ORIGINAL/i['path']).read_bytes()==raw[i['role']],'original bytes unchanged')
 r={'key':KEY,'completed':True,'protocol_sha256':sha(pb),'all_input_bytes_unchanged':True,'counts':counts,'row_count':48,'all_rows_previously_exposed':True,'new_holdout_claimed':False,'coordinate_results':results,'base_MSE':rat(base),'full_flow_and_other_parameters_unchanged':True,'scope':'Exact real linear prediction and one stored binary64 endpoint per coordinate; not sequential-F64 or NDU qualification.','joint_eight_coordinate_impossibility_not_inferred':True,'analysis_CPU_seconds':time.process_time()-c0,'analysis_wall_seconds':time.monotonic()-t0,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
 pin=write(out/'RESULT.json',r);print(json.dumps({'key':KEY,'result':pin,'counts':counts,'CPU_seconds':r['analysis_CPU_seconds'],'wall_seconds':r['analysis_wall_seconds']}))
if __name__=='__main__':main()
