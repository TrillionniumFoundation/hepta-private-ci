"""Independent exact-rational review of saved interval outputs, no model calls."""
from pathlib import Path
from fractions import Fraction as F
import argparse,hashlib,tarfile,io,lzma,json,gzip

def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def main():
 p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 b=a.archive.read_bytes();assert sha(b)=='a42f62599fb9873dffde90e4a0be44f1846fa113827965bf7d627d326e50164f'
 raw=lzma.decompress(b);assert sha(raw)=='26cc767c733a9d7773c95f4deb350e18f8cde8085830c2403e3fc153b533ffdf'
 with tarfile.open(fileobj=io.BytesIO(raw))as t:files={x.name:t.extractfile(x).read()for x in t.getmembers()if x.isfile()}
 manifest=json.loads(files['DELIVERY_MANIFEST.json'])
 for n,v in manifest['files'].items():assert len(files[n])==v['bytes'] and sha(files[n])==v['sha256']
 frozen=json.loads(files['pairs/FROZEN_PAIRS.json']);assert sha(files['pairs/FROZEN_PAIRS.json'])=='618077b519967b4b60eb4bbda461a0bf21baea98e68ef0cff1b781ea810cbc12'
 result=json.loads(files['result/INTERVAL_RESULT.json']);assert sha(files['result/INTERVAL_RESULT.json'])=='b51e14bddadcfadaae055f95f9b0a6d773ee390669900c78005f6348864d63ad'
 checks=0
 def require(v):
  nonlocal checks
  assert v;checks+=1
 def bounds(x):
  lo,hi=F(x['lower']),F(x['upper']);require(lo<=hi);require(F(x['width_upper'])>=hi-lo);return lo,hi
 pairs={}
 for v in frozen['pairs']:
  data=files['pairs/'+v['file']];require(sha(data)==v['sha256'] and len(data)==v['bytes']);pair=json.loads(gzip.decompress(data));require(pair['name']==v['name']);pairs[v['name']]=pair
 require(len(pairs)==19);require(len(result['records'])==19);require(result['ok']);require(result['precision']==80)
 byname={r['name']:r for r in result['records']};require(set(byname)==set(pairs));seen={};positive=[]
 for name,pair in pairs.items():
  row=byname[name];require(row['request_sha256']==pair['request_sha256']);require(row['output_sha256']==pair['output_sha256'])
  rate=int(pair['rate_q40_decimal']);require(rate==int(row['rate_q40_decimal']))
  if rate==0:
   require(pair['parameters_before']==pair['parameters_after']);require(pair['native_before_loss_q40_decimal']==pair['native_after_loss_q40_decimal']);require(row['assessment']=='exact_identity'and row['ok']);continue
  losses=[]
  for side in ('before','after'):
   identity=sha(canon({'parameters':pair['parameters_'+side],'rows':pair['rows'],'initial_state':pair['initial_state'],'targets':pair['targets']}));require(row[side+'_endpoint_id']==identity)
   e=result['endpoints'][identity];require(e['ok']and e['input_sha256']==identity);original=files['result/'+e['file']];require(sha(original)==e['sha256']and len(original)==e['bytes']);require(json.loads(original)=={k:v for k,v in e.items()if k not in ('file','sha256','bytes')})
   values=e['result'];lo,hi=bounds(values['loss']);losses.append((lo,hi))
   if identity in seen:require(seen[identity]==pair['targets']);continue
   seen[identity]=pair['targets'];require(values['parameter_count']==37212 and values['precision_decimal_digits']==80 and values['phi_degree']==64);require(len(values['heads'])==len(pair['targets']))
   lower=upper=F(0)
   for heads,targets in zip(values['heads'],pair['targets']):
    require(len(heads)==len(targets)==28)
    for x,target in zip(heads,targets):
     u,v=bounds(x);u-=F(target,1<<40);v-=F(target,1<<40);lower+=0 if u<=0<=v else min(u*u,v*v);upper+=max(u*u,v*v)
   divisor=2*len(pair['targets']);require(lo<=lower/divisor);require(hi>=upper/divisor)
   require(len(values['state'])==256)
   for x in values['state']:bounds(x)
   require(len(values['rms'])==len(pair['targets']))
   for two in values['rms']:
    require(len(two)==2)
    for x in two:require(bounds(x)[0]>0)
  low=losses[0][0]-losses[1][1];high=losses[0][1]-losses[1][0];d=row['reduction_exact'];require(low==F(int(d['lower_numerator']),int(d['lower_denominator'])));require(high==F(int(d['upper_numerator']),int(d['upper_denominator'])));require(low>0 and row['ok']and row['assessment']=='strict_decrease');positive.append((name,low,high))
 require(len(positive)==5);require(len(seen)==result['interval_endpoint_evaluations']==7);require(set(seen)==set(result['endpoints']))
 journal=[json.loads(x)for x in files['result/endpoint_journal.jsonl'].splitlines()]
 require(sum(x['event']=='begin'for x in journal)==7);require(sum(x['event']=='end'for x in journal)==7);require(sum(x['event']=='pair'for x in journal)==19)
 def ratio(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'display_float':float(x)}
 out={'schema':'hepta.full-update.root-exact-interval-review.v1','ok':True,'assertions':checks,'archive_files':len(manifest['files']),'complete_accepted_pairs':19,'positive':5,'zero':14,'unique_endpoints':7,'all_head_loss_aggregations_rechecked':True,'minimum_positive_lower_bound':ratio(min(x[1]for x in positive)),'positive_pairs':[{'name':n,'lower':ratio(lo),'upper':ratio(hi)}for n,lo,hi in positive],'new_model_calls':0,'new_gradient_calls':0,'new_native_calls':0,'original_interval_wall_ns':result['wall_ns'],'original_interval_cpu_ns':result['cpu_ns'],'archive_sha256':sha(b),'interval_result_sha256':sha(files['result/INTERVAL_RESULT.json'])}
 a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in out.items()if k!='positive_pairs'}))
if __name__=='__main__':main()
