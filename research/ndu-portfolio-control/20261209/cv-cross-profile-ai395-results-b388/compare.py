"""Frozen cross-profile numerical comparison; never rerun a scientific case."""
import hashlib,json,math
from pathlib import Path
import numpy as np
import torch

PAIRS={
 ('hepta.output-portfolio.sampled-interval-end-core.log-complement.v4','hepta.output-portfolio.sampled-interval-end-core.log-complement.v5'),
 ('hepta.sampled-interval-end-reset.implicit-gradient.log-complement.research.v4','hepta.sampled-interval-end-reset.implicit-gradient.log-complement.research.v5')
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 with p.open('x') as f:json.dump(v,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
def run(left,right,reference,destination):
 stats={'tensor_files':0,'tensor_leaves':0,'tensor_scalars':0,'npz_files':0,'array_leaves':0,'array_scalars':0,'media_files':0,'path_receipts':0,'paired_gradient_receipts':0,'public_input_receipts':0,'case_seed_receipts':0,'allowed_profile_string_changes':0,'risk_hex_pairs':0,'summary_pairs':0}
 differences=[]
 def fail(path,reason):
  differences.append({'path':path,'reason':reason})
 def compare(a,b,path):
  if torch.is_tensor(a) or torch.is_tensor(b):
   if not (torch.is_tensor(a) and torch.is_tensor(b)) or a.dtype!=b.dtype or a.shape!=b.shape:
    fail(path,'tensor type/dtype/shape differs');return
   stats['tensor_leaves']+=1;stats['tensor_scalars']+=a.numel()
   x=a.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
   y=b.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
   if x!=y:fail(path,'tensor raw bits differ')
   return
  if isinstance(a,np.ndarray) or isinstance(b,np.ndarray):
   if not (isinstance(a,np.ndarray) and isinstance(b,np.ndarray)) or a.dtype!=b.dtype or a.shape!=b.shape:
    fail(path,'array type/dtype/shape differs');return
   stats['array_leaves']+=1;stats['array_scalars']+=int(a.size)
   if a.tobytes(order='C')!=b.tobytes(order='C'):fail(path,'array raw bits differ')
   return
  if type(a) is not type(b):
   fail(path,'Python leaf/container type differs');return
  if isinstance(a,dict):
   if a.keys()!=b.keys():fail(path,'dictionary keys differ');return
   for k in a:compare(a[k],b[k],path+'/'+str(k))
  elif isinstance(a,(tuple,list)):
   if len(a)!=len(b):fail(path,'sequence length differs');return
   for i,(x,y) in enumerate(zip(a,b,strict=True)):compare(x,y,path+'/'+str(i))
  elif isinstance(a,float):
   if a.hex()!=b.hex():fail(path,'binary64 hex differs')
  elif isinstance(a,str) and a!=b and (a,b) in PAIRS:
   stats['allowed_profile_string_changes']+=1
  elif a!=b:fail(path,'scalar or non-allowlisted provenance differs')
 def files(root,suffix):
  return {p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file() and p.suffix in suffix}
 for suffix,kind in [({'.pt'},'tensor'),({'.npz'},'array'),({'.wav','.png','.apng','.txt'},'media')]:
  a,b=files(left,suffix),files(right,suffix)
  if a.keys()!=b.keys():fail(kind,'retained member population differs')
  for n in sorted(a.keys()&b.keys()):
   if kind=='tensor':
    stats['tensor_files']+=1;compare(torch.load(a[n],map_location='cpu',weights_only=True),torch.load(b[n],map_location='cpu',weights_only=True),n)
   elif kind=='array':
    stats['npz_files']+=1
    with np.load(a[n],allow_pickle=False) as x,np.load(b[n],allow_pickle=False) as y:
     compare({k:x[k] for k in x.files},{k:y[k] for k in y.files},n)
   else:
    stats['media_files']+=1
    if a[n].read_bytes()!=b[n].read_bytes():fail(n,'delivered media bytes differ')
 for name,key in [('INPUT.json','public_input_receipts'),('CASE.json','case_seed_receipts'),('GRADIENTS.json','paired_gradient_receipts')]:
  a={p.relative_to(left).as_posix():p for p in left.rglob(name)};b={p.relative_to(right).as_posix():p for p in right.rglob(name)}
  if a.keys()!=b.keys():fail(name,'receipt population differs')
  for n in sorted(a.keys()&b.keys()):
   stats[key]+=1;compare(json.loads(a[n].read_text()),json.loads(b[n].read_text()),n)
 a={p.relative_to(left).as_posix():p for p in left.rglob('PATH.json')};b={p.relative_to(right).as_posix():p for p in right.rglob('PATH.json')}
 if a.keys()!=b.keys():fail('PATH.json','path population differs')
 for n in sorted(a.keys()&b.keys()):
  stats['path_receipts']+=1;x=json.loads(a[n].read_text());y=json.loads(b[n].read_text())
  fields=('particle','status','kernel_score_hex','emission_score_hex','observation_sha256','media_sha256','service_account','stop_receipt')
  compare({k:x[k] for k in fields},{k:y[k] for k in fields},n)
  compare([r['score_hex'] for r in x['core_transitions']],[r['score_hex'] for r in y['core_transitions']],n+'/core_scores')
 x=json.loads((left/'RESULTS.json').read_text());y=json.loads((right/'RESULTS.json').read_text());old=json.loads(reference.read_text())
 for key in ('complete_student_paths','core_transitions','media_files','gradient_vectors','optimizer_updates','clipping_calls','model_unchanged_sha256','actual_original_operations'):
  compare(x[key],y[key],'RESULTS/'+key)
 compare(x['summaries'],y['summaries'],'RESULTS/summaries');stats['summary_pairs']=len(x['summaries'])
 for i,(a,b) in enumerate(zip(x['completed'],y['completed'],strict=True)):
  compare({k:a[k] for k in ('mask','replicate','risk')},{k:b[k] for k in ('mask','replicate','risk')},'RESULTS/completed/'+str(i));stats['risk_hex_pairs']+=1
 assert stats['tensor_files']==1365 and stats['media_files']==780 and stats['path_receipts']==195 and stats['paired_gradient_receipts']==48 and stats['public_input_receipts']==3 and stats['case_seed_receipts']==48 and stats['risk_hex_pairs']==48
 cross_risks=[{'mask':a['mask'],'replicate':a['replicate'],'reference_risk_hex':float(a['risk']).hex(),'current_risk_hex':float(b['risk']).hex(),'current_minus_reference':float(b['risk'])-float(a['risk'])} for a,b in zip(old['completed'],x['completed'],strict=True)]
 cross_summary=[]
 for a,b in zip(old['summaries'],x['summaries'],strict=True):
  assert a['mask']==b['mask']
  cross_summary.append({'mask':a['mask'],'reference_ROG_v5':a['whole_generator'],'current_AI395_v4':b['whole_generator']})
 result={'schema':'hepta.cv.cross-backend-two-profile-qualification.comparison.v1','status':'passed' if not differences else 'failed_bit_identity','same_host_profiles':{'left':'AI395 v4','right':'AI395 v5'},'permitted_string_pairs':[list(p) for p in sorted(PAIRS)],'all_numeric_and_media_bit_identity':not differences,'counts':stats,'all_differences':differences,'rog_v5_reference_sha256':sha(reference),'ai395_results_sha256':{'v4':sha(left/'RESULTS.json'),'v5':sha(right/'RESULTS.json')},'cross_backend_reference_comparison':{'gate':False,'why':'Different Torch/NumPy backend; every difference is descriptive and cannot relax same-host profile bit identity','risk_hex_equal':sum(r['reference_risk_hex']==r['current_risk_hex'] for r in cross_risks),'risk_pairs':cross_risks,'whole_generator_summaries':cross_summary},'new_neural_operations':0,'new_optimizer_updates':0,'archive_container_hash_used_as_numeric_equivalence':False}
 write(destination,result)
 if differences:raise ValueError('Frozen numerical cross-profile bit-identity gate failed; all differences retained')
 return result
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('v4',type=Path);p.add_argument('v5',type=Path);p.add_argument('reference',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
 run(a.v4,a.v5,a.reference,a.output)
