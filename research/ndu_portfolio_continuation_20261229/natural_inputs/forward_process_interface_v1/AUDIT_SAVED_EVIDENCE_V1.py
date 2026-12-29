import json,hashlib,pathlib,math
B=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
P=B/'execution/real_forward_interface_actual_rog_v1/public_review'
D=B/'natural_inputs/forward_process_interface_v1/actual_rog_v1'
D.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads(p.read_bytes())
F=B/'execution/real_forward_interface_v1/SOURCE_FREEZE.json'
f=load(F);r=load(P/'RUN_RECEIPT.json');q=load(P/'results/QUALIFICATION.json')
c=load(P/'results/resume_child/QUALIFICATION.json')
checks={'freeze_identity':sha(F.read_bytes())=='6b6b46efbe0376a293aa0dd8082837fc3a017bb6bcdcb327c9c35ca35bdc428b'}
checks['bundle']=r['bundle_sha256']=='5574a9e7bafd07882ec2b4400161b60b41108533d53c15c17e00fa16008c2fcb'
checks['source_bindings']=r['source_identities']==f['source_identities']
checks['18_source_files']=len(f['source_identities'])==18 and all(len((P/'source'/n).read_bytes())==v['bytes'] and sha((P/'source'/n).read_bytes())==v['sha256'] for n,v in f['source_identities'].items())
checks['10_input_bindings']=r['private_input_identities']==f['private_input_identities'] and len(f['private_input_identities'])==10 and sum(v['bytes'] for v in f['private_input_identities'].values())==1553084
A=('dense_macs','neural_calls','events','output_bytes')
C={'text':{'initialize':(1048576,1,64,0),'advance':(16384,1,1,0),'readout':(0,0,0,1)},'image':{'initialize':(254464,1,28,0),'readout':(58368,1,0,3136)},'speech':{'initialize':(655360,1,64,0),'readout':(270336,1,0,16384)}}
L=dict(zip(A,(2532864,20,171,19536)))
s=[('image','initialize'),('speech','initialize'),('text','initialize')]
for i in range(5):
 s.append(('text','readout'))
 if i<4:s.append(('text','advance'))
s += [('image','readout'),('speech','readout')]+[('text',a) for _ in range(11) for a in ('advance','readout')]
projections=[];sums={}
for n in ('uninterrupted','resumed'):
 rows=q[n+'_physical_records'];obs=q['main_budget_observations'][n]
 checks[n+'_exact_schedule']=len(rows)==36 and [(x['process_id'],x['action']) for x in rows]==s
 checks[n+'_quotes_equal_observed']=all(x['quoted_cost']==x['observed_cost']==dict(zip(A,C[x['process_id']][x['action']])) for x in rows)
 sums[n]={a:sum(x['observed_cost'][a] for x in rows) for a in A}
 checks[n+'_cost_sum']=sums[n]==L
 ops={x['operation_id']:x for x in obs['operations']}
 checks[n+'_owner_operations']=len(ops)==36 and all(ops[x['operation_id']]['ticket']['cost']==x['observed_cost'] and ops[x['operation_id']]['outcome']==x['outcome'] and ops[x['operation_id']]['result_digest']==x['state_digest'] for x in rows)
 checks[n+'_budget_zero']=obs['run']['initial']==L and obs['run']['remaining']==dict.fromkeys(A,0)
 checks[n+'_frontiers']=all(x['status']=='stopped' and x['pending_operation'] is None and x['epoch']==int(n=='resumed') and x['revision']=={'text':32,'image':2,'speech':2}[x['process_id']] for x in obs['processes'])
 projections.append([{k:v for k,v in x.items() if k!='numerical_kernel_seconds'} for x in rows])
checks['causal_projection']=projections[0]==projections[1]
for key,expected in [('all_parent_measured_model_forwards',{'text':(3702784,37,226),'image':(1134592,6,112),'speech':(2506752,5,192)}),('all_child_measured_model_forwards',{'text':(180224,11,11),'image':(58368,1,0),'speech':(270336,1,0)})]:
 checks[key]=q[key]=={k:dict(zip(A[:3],v)) for k,v in expected.items()}
checks['26_negatives']=len(q['negative_probes'])==26 and all(x['passed'] and all(x['facts'].values()) for x in q['negative_probes'].values())
checks['direct_fidelity']=all(math.isfinite(x) and 0<=x<=1e-6 for x in q['direct_reference']['max_abs_errors'].values()) and all(q['direct_reference']['exact_equalities'].values())
checks['child_identity']=c==q['child_report'] and sha((P/'results/resume_child/QUALIFICATION.json').read_bytes())==q['child_receipt']['report_sha256']
checks['19_main_3_child_gates']=len(q['gates'])==19 and len(c['gates'])==3 and all(q['gates'].values()) and all(c['gates'].values())
out={'schema':'hepta.real-forward-independent-actual-review.v1','passed':all(checks.values()),'checks':checks,'scientific_rerun':False,'torch_imported':False,'private_media_or_weights_read':False,'source_sha256':sha(pathlib.Path(__file__).read_bytes()),'original_report':{'bytes':(P/'results/QUALIFICATION.json').stat().st_size,'sha256':sha((P/'results/QUALIFICATION.json').read_bytes())},'source_freeze_sha256':sha(F.read_bytes()),'source_identities':f['source_identities'],'successful_run_costs':sums,'direct_reference':q['direct_reference'],'negative_probes':q['negative_probes'],'main_gates':q['gates'],'child_gates':c['gates'],'parent_counts':q['all_parent_measured_model_forwards'],'child_counts':q['all_child_measured_model_forwards'],'timing':{'scientific_seconds':r['scientific_elapsed_seconds'],'parent_seconds':q['elapsed_seconds'],'child_seconds':q['child_receipt']['wall_seconds']},'scope':q['limits'],'additional_limit':'A committed digest alone does not guarantee arbitrary-crash recovery before the next actual tensor snapshot.'}
raw=(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
path=D/'INDEPENDENT_REVIEW.json'
with path.open('xb') as h:h.write(raw)
print(json.dumps({'path':str(path),'bytes':len(raw),'sha256':sha(raw),'passed':out['passed'],'failed':[k for k,v in checks.items() if not v]}))
