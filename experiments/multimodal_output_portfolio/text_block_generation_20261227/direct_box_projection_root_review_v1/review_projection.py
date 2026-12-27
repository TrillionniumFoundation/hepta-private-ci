"""Independent complete returned-word margin verification; stdlib only."""
import ast,hashlib,json,math,struct
from fractions import Fraction as F
from pathlib import Path

D=Path(__file__).resolve().parent
B=D.parent
S=B/'ndu_text_block_box_projection_v1'
CHECKS=[]

def check(ok,label):
 CHECKS.append({'check':label,'passed':bool(ok)})
 if not ok:raise ValueError(label)
def read(p):return json.loads(Path(p).read_bytes())
def pin(p):
 raw=Path(p).read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def ratios(raw):
 check(len(raw)%8==0,'Whole F64 words')
 vals=struct.unpack('<'+'d'*(len(raw)//8),raw)
 check(all(math.isfinite(x)for x in vals),'Finite original operands')
 return tuple(F(*x.as_integer_ratio())for x in vals)
def original_npy(path):
 raw=Path(path).read_bytes();check(raw[:8]==b'\x93NUMPY\x01\x00','Original NPY v1')
 end=10+int.from_bytes(raw[8:10],'little');header=ast.literal_eval(raw[10:end].decode())
 check(header=={'descr':'<f8','fortran_order':False,'shape':(6393,)}and len(raw)==end+6393*8,'Original complete LP array')
 return raw,end,ratios(raw[end:])
def tool(path):
 j=read(path);check(not j.get('isError'),'Successful saved tool');return j.get('structuredContent')or json.loads(j['content'][0]['text'])

def main():
 result=read(S/'exact_analysis_v1/RESULT.json')
 check(pin(S/'exact_analysis_v1/RESULT.json')=={'bytes':2969,'sha256':'911ab4c2b981390d5dcd2567b9e2d0d62b830588dc64e4c7cb97bc4a1795106d'},'Frozen exact result')
 data=read(result['input']['path'])
 check(pin(result['input']['path'])=={k:result['input'][k]for k in ('bytes','sha256')},'Saved operand export pin')
 check(data['original_status']=='FAILED'and data['original_job']=='1a2b61ca61a-d253-3a9f9'and data['saved_fallback_to_zero']and not data['saved_supported'],'Original failure and zero unchanged')
 check(data['new_target_source_reads']==data['new_model_LP_codec_score_native_or_candidate_calls']==0,'Readonly extraction scope')
 for name in ('original_X','shared_X'):
  check(pin(result[name]['path'])=={k:result[name][k]for k in ('bytes','sha256')},'Original '+name)
 raw,start,before=original_npy(result['original_X']['path'])
 _,_,shared=original_npy(result['shared_X']['path'])
 check(all(abs(v)<=4 for v in shared[:-1])and 0<shared[-1]<=4,'Shared projection identity')
 projected=[min(F(4),max(F(-4),x))for x in before[:-1]]+[before[-1]]
 changed=[i for i,(a,b)in enumerate(zip(before,projected))if a!=b]
 check(changed==[4531,5891]and all(before[i]-projected[i]==F(3135,1<<50)for i in changed),'Exact two bound changes')
 expected=bytearray(raw)
 for i in changed:expected[start+8*i:start+8*(i+1)]=struct.pack('<d',float(projected[i]))
 path=S/'exact_analysis_v1/strong_direct_T_LP_X.projected.npy'
 check(path.read_bytes()==bytes(expected),'All6393 projected words and original header')
 check(pin(path)=={k:result['projected_X'][k]for k in ('bytes','sha256')},'Projected NPY identity')
 allrows=read(S/'exact_analysis_v1/ALL_744_EXACT_MARGINS.json')['rows']
 check(len(allrows)==744 and pin(S/'exact_analysis_v1/ALL_744_EXACT_MARGINS.json')==result['all_margin_rows'],'All margin rows pin')
 expected_labels=[];samples=[]
 for sid,s in enumerate(data['samples']):
  feature=ratios(bytes.fromhex(s['feature_words_le_hex']))+(F(1),)
  logits=ratios(bytes.fromhex(s['selected_logits_le_hex']))
  check(len(feature)==17 and len(logits)==376 and s['sample_id']==sid and s['ordinal']==sid and s['path']==[],'Actual two sample layout')
  for slot,(position,target)in enumerate(zip(s['selected_positions'],s['selected_label_bytes'])):
   for other in range(94):
    if other!=target-33:expected_labels.append([sid,slot,position,target-33,other])
  samples.append((feature,logits))
 check(data['constraint_labels']==expected_labels and len(expected_labels)==744,'Complete94-class labels in order')
 beta=ratios(bytes.fromhex(data['beta_word_le_hex']))[0]
 check(beta==1,'Original beta')
 minimum_before=minimum_after=None;maximum_change=F();unchanged=0
 for i,label in enumerate(expected_labels):
  sid,slot,offset,target,other=label;feature,logits=samples[sid]
  a=(slot*94+target)*17;b=(slot*94+other)*17
  gap=logits[slot*94+target]-logits[slot*94+other]
  margins=[gap+sum(((vector[a+j]-vector[b+j])*feature[j]for j in range(17)),F())for vector in (before,projected)]
  delta=margins[1]-margins[0]
  upper=sum((abs(feature[j])*(abs(projected[a+j]-before[a+j])+abs(projected[b+j]-before[b+j]))for j in range(17)),F())
  old=allrows[i]
  check(old['index']==i and old['constraint']==label and F(old['before'])==margins[0] and F(old['after'])==margins[1] and F(old['change'])==delta and F(old['absolute_perturbation_bound'])==upper,'Independent exact constraint '+str(i))
  check(margins[0]>0 and margins[1]>0 and abs(delta)<=upper,'Positive margin and perturbation '+str(i))
  minimum_before=margins[0]if minimum_before is None else min(minimum_before,margins[0])
  minimum_after=margins[1]if minimum_after is None else min(minimum_after,margins[1])
  maximum_change=max(maximum_change,abs(delta));unchanged+=delta==0
 def q(v):return F(int(v['numerator']),int(v['denominator']))
 check(minimum_before==q(result['exact_margin_min_before'])and minimum_after==q(result['exact_margin_min_after'])and maximum_change==q(result['maximum_absolute_margin_change'])and unchanged==result['exact_constraints_unchanged']==556,'Whole margin summary')
 status=tool(S/'STATUS.tool.json');logs=tool(S/'LOGS.tool.json')
 check(status['job_id']==logs['job_id']=='1a2b644e5d9-d253-3b188' and status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'],'Original extraction normal')
 for stream,n in (('stdout',548),('stderr',0)):
  x=logs[stream];check(x['offset']==0 and x['eof'] and x['next_offset']==n and bytes.fromhex(x['bytes_hex'])==(S/(stream+'.original.bin')).read_bytes(),'Complete extraction '+stream)
 pins={}
 for name in ('proposed/tb2_training.py','proposed/tb2_box_projection.py','verify_saved_projection.py'):
  p=S/name;ast.parse(p.read_bytes());pins[name]=pin(p)
 report={'passed':True,'schema':'ndu.root.complete-Direct-projection-review.v1','checks':len(CHECKS),'constraints':744,
  'projected_parameter_words':6392,'only_changed_indices':changed,'minimum_margin_before':str(minimum_before),'minimum_margin_after':str(minimum_after),
  'maximum_margin_change':str(maximum_change),'unchanged_constraints':unchanged,'source_pins':pins,
  'new_model_solver_codec_score_native_target_calls':0,'original_failed_science_unchanged':True,
  'source_review':'Projection only changes outside-box parameters, retains raw gamma/return, applies to both candidates; owner uses projected_x; exact margins precede separate actual payload and objective gates.',
  'new_actual_T_owner_output_and_NDU_still_required':True}
 (D/'RESULT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
 (D/'CHECKS.json').write_text(json.dumps(CHECKS,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:report[k]for k in ('passed','checks','constraints','minimum_margin_after','new_actual_T_owner_output_and_NDU_still_required')}))

if __name__=='__main__':main()
