"""Saved-data identity/baseline cross-check and lossless packaging, no solver or logs."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,zlib,base64
P=Path('/workspace/scratch/722d298732ac/.audit_tmp/p50_all_floor_column_generation_v1/actual_local_one')
O=Path(__file__).resolve().parent
def read(n):return json.loads((P/n).read_bytes())
def q(v):return F(int(v[0]),int(v[1]))
def qs(v):return [q(x) for x in v]
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'computed_git_object':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
checks=[]
def ck(n,v):
 checks.append({'name':n,'passed':bool(v)})
 if not v:raise ValueError(n)
old=read('SAVED_BASELINE_CERTIFICATES.original.json');prior=read('PRIOR_MANIFEST.original.json')
for target,n in [('CERTIFICATES.json','SAVED_BASELINE_CERTIFICATES.original.json'),('RECEIPT.json','PRIOR_RECEIPT.original.json'),('ADMISSION.json','PRIOR_ADMISSION.original.json')]:
 records=[r for r in prior['files'] if r['name']==target];ck('prior/unique/'+target,len(records)==1)
 i=ident((P/n).read_bytes());r=records[0];ck('prior/identity/'+target,all(i[k]==r[k] for k in ('bytes','sha256','computed_git_object')))
report=json.loads((O/'REPORT.json').read_bytes());mapping=read('MAPPING_PUBLIC.original.json')
base={(r['domain'],r['context']):r for r in read('BASELINE.json')['records']}
now={(r['domain'],r['context']):r for r in report['roots']}
relations=[]
for key,r in base.items():
 d,c=key;oldr=old['roots'][d][c];b=oldr['baseline_feasible'];new=now[key]
 ck(f'{key}/baseline_exact',b['origin']=='original_677d_baseline' and qs(b['occupancy'])==qs(mapping['baseline_occupancy'][45*c:45*c+45]) and b['quality_means']==r['quality'] and b['cost_interval']==r['cost_interval'])
 ck(f'{key}/baseline_slacks',qs(b['floor_residuals'])==[a-k for a,k in zip(qs(r['quality']),qs(r['kappa']))])
 olddual=q(oldr['best_dual']['value']);oldprimal=q(oldr['feasible']['cost_interval'][0]);newlo=q(new['lo'])
 ck(f'{key}/old_closed',olddual==oldprimal)
 ck(f'{key}/restricted_order',olddual<=newlo<=q(r['cost_interval'][0]))
 ck(f'{key}/same_primal_width',q(new['hi'])>=newlo)
 relations.append({'domain':d,'context':c,'old_c_minus_optimum':oldr['best_dual']['value'],'P50_c_minus_optimum':new['lo'],'baseline_c_minus':r['cost_interval'][0]})
for c in range(8):ck(f'feature_subset_public/{c}',q(now['actor_feature',c]['lo'])>=q(now['public_history',c]['lo']))
iv=read('BASELINE_INTERVAL.original.json');ck('four_old_endpoints',set(iv['ce_interval'])==set(iv['partition_interval'])=={'lower','upper'})
original=(O/'CHECKS.json').read_bytes();events=json.loads(original)
ck('206847_records',len(events)==206847 and all(x['passed'] is True for x in events))
payload=base64.b64encode(zlib.compress(original,9)).decode()
ck('lossless_check_package',zlib.decompress(base64.b64decode(payload))==original)
package={'schema':'hepta.control.saved-checks.lossless-zlib-base64.v1','decoded_identity':ident(original),'records':len(events),'all_passed':True,'content_zlib_base64':payload}
addition={'schema':'hepta.p50.control.prior-relation.v1','checks':checks,'old_original_four_endpoints':{'ce_interval':iv['ce_interval'],'partition_interval':iv['partition_interval']},'relations':relations,'new_exp_log_solver_model_calls':0,'checks_passed':len(checks)}
for n,v in [('CHECKS_LOSSLESS.json',package),('PRIOR_RELATION.json',addition)]:
 with (O/n).open('x') as f:json.dump(v,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({'checks':len(checks),'all_passed':True,'lossless_package_bytes':(O/'CHECKS_LOSSLESS.json').stat().st_size,'prior_relation_bytes':(O/'PRIOR_RELATION.json').stat().st_size}))
