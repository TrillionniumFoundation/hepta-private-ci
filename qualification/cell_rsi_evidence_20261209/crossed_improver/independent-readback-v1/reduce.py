from pathlib import Path
import gzip,json,hashlib,statistics,math,collections,sys
D=Path('/home/qian-qi/.local/share/hepta-cell-audit-043f/crossed-improver-solver-043f-v1');O=D/'independent-readback-v1';O.mkdir(mode=0o700)
def h(x):return hashlib.sha256(x).hexdigest()
r=json.loads((D/'COLLECT_V1.json').read_bytes())['result']
assert r['state']=='COLLECTED' and r['outcome']['compute_succeeded'] and not r['outputs']['missing_expected_artifacts']
assert r['intent']['source_sha256']==r['execution_source']['original_sha256']==h((D/'source.py').read_bytes())
data={}
for f in r['outputs']['files']:
 p=Path(f['path'])
 assert p.is_file() and not p.is_symlink() and str(p.parent.parent)==r['outputs']['directory'] and p.name==f['name']
 b=p.read_bytes();assert len(b)==f['bytes'] and h(b)==f['sha256'];(O/p.name).write_bytes(b);data[p.name]=b
manifest=json.loads(data.pop('hepta-execution-manifest.json'))
assert manifest['request_id']==r['provider_request_id'] and {j['path']:(j['bytes'],j['sha256']) for j in manifest['files']}=={n:(len(b),h(b)) for n,b in data.items()}
arms={k:json.loads(gzip.decompress(b)) for k,b in data.items()};method=arms['cross-methods.json.gz'];confirm=arms['cross-confirm.json.gz']
assert method['passed'] and confirm['passed']
meta=method['measurements'];new=confirm['measurements'];P=json.loads((D/'source/CROSS_PLAN.json').read_bytes())
assert method['deployment_sha256']==new['checkpoint_sha256'] and method['plan_sha256']==confirm['plan_sha256']==h((D/'source/CROSS_PLAN.json').read_bytes())
seeds=P['seeds']['confirm'];penalty=P['lambda'];roles=P['policy']
train=meta['train_rows'];valid=meta['valid_rows']
assert len(train)==len(valid)==32 and all(len(x['options'])==8 for x in train+valid)
action_order=[x[0] for x in train[0]['options']]
rules=[]
for t in P['thresholds']:
 p={}
 for base in (0,1):
  allb=[x for x in train if x['base']==base]
  for high in ([0,1] if t is not None else [0]):
   group=[x for x in allb if t is None or int(x['probe']>t)==high] or allb
   rank=[]
   for i,a in enumerate(action_order):
    pairs=[(v[1],v[2]) for x in group for v in x['options'] if v[0]==a]
    rank.append((statistics.fmean(m+penalty*cost for m,cost in pairs),i,a))
   p[str(base)+'-'+str(high)]=min(rank)[2]
 rules.append(dict(choices=p,threshold=t))
def choose(rule,base,probe):
 return rule['choices'][str(base)+'-'+str(0 if rule['threshold'] is None else int(probe>rule['threshold']))]
vals=[]
for rule in rules:
 obs=[]
 for row in valid:
  a=choose(rule,row['base'],row['probe']);op=next(x for x in row['options'] if x[0]==a)
  obs.append(op[1]+penalty*(op[2]+(row['probe_mac'] if rule['threshold'] is not None else 0)))
 vals.append(statistics.fmean(obs))
ix=min(range(len(vals)),key=lambda i:(vals[i],i));assert rules==meta['rules'] and ix==meta['selected'] and rules[ix]==method['deployment']['independent_rule']
rows=new['rows'];key=lambda x:(tuple(x['case']),x['base']);dct={}
for row in rows:
 part,seed,fam,res=row['case'];assert part=='confirm' and seed in seeds and fam in P['confirm_families'] and res in P['residuals']['confirm']
 assert row['mac']==row['adapt']+row['probe_mac'];g=dct.setdefault(key(row),{});assert row['role'] not in g;g[row['role']]=row
names=['identity','first_mutation','trained_global','trained_point2','validated_generator','ordinary_table']
assert len(rows)==864 and len(dct)==144 and all(set(v)==set(names) for v in dct.values())
for group in dct.values():
 x=group['validated_generator'];y=group['ordinary_table']
 assert {k:v for k,v in x.items() if k!='role'}=={k:v for k,v in y.items() if k!='role'}
def loss(row,price):return row['mse']+price*row['mac']
summaries=[]
for base in (0,1):
 for role in names:
  a=[v[role] for (case,bi),v in dct.items() if bi==base]
  summaries.append(dict(base=base,role=role,rows=len(a),mean_mse=statistics.fmean(e['mse'] for e in a),mean_mac=statistics.fmean(e['mac'] for e in a),mean_probe_mac=statistics.fmean(e['probe_mac'] for e in a),mean_J=statistics.fmean(loss(e,penalty) for e in a),actions=dict(collections.Counter(e['action'] for e in a))))
diffs=[];all_clusters={}
for base in (0,1):
 for other in ['identity','first_mutation','trained_global','trained_point2','ordinary_table']:
  for price in [0.,penalty,2*penalty]:
   groups={k:[] for k in seeds};families={k:[] for k in P['confirm_families']}
   for (case,bi),v in dct.items():
    if bi!=base:continue
    delta=loss(v['validated_generator'],price)-loss(v[other],price);groups[case[1]].append(delta);families[case[2]].append(delta)
   assert all(len(y)==6 for y in groups.values())
   clusters={str(k):statistics.fmean(v) for k,v in groups.items()};ca=list(clusters.values());m=statistics.fmean(ca)
   diffs.append(dict(base=base,comparator=other,lambda_price=price,mean_delta=m,median_delta=statistics.median(ca),cluster_better=sum(x<0 for x in ca),cluster_equal=sum(x==0 for x in ca),cluster_worse=sum(x>0 for x in ca),cluster_deltas=clusters,family_deltas={k:statistics.fmean(v) for k,v in families.items()}))
   all_clusters[base,other,price]=ca
did=[b-a for a,b in zip(all_clusters[0,'identity',penalty],all_clusters[1,'identity',penalty])]
meta_total={k:meta['training_cost'][k]+meta['validation_cost'][k] for k in meta['training_cost']}
result=dict(state='independently_reduced',source=r['intent']['source_sha256'],plan=method['plan_sha256'],selected_rule=rules[ix],selected_index=ix,all_validation_means=vals,rule_library=rules,
 meta_costs=meta_total,confirmation_costs=dict(priors=72,initialization_mac=new['initialization_mac'],physically_fitted_policy_cases=len(rows),physically_fitted_shared_private=sum(x['proposal_count'] for x in rows),
 sum_probe_mac=sum(x['probe_mac'] for x in rows),sum_adaptation_mac=sum(x['adapt'] for x in rows),sum_evaluation_mac=sum(x['evaluation_mac'] for x in rows)),
 deployment_sha256=method['deployment_sha256'],independent_ordinary_pairs=144,cluster_count=12,panel_summaries=summaries,paired=diffs,difference_in_differences_by_seed=did,mean_difference_in_differences=statistics.fmean(did),
 children={k:{f:rec[f] for f in ['wall_ns','cpu_ns','maxrss_kib_linux','python','executable','numpy']} for k,rec in arms.items()},
 assessment='Negative delta favors selected generator. Per-seed contrasts pair six panel conditions; no confirmation-based reselection. This is a fixed two-solver finite proposal policy under a declared MAC price. End-to-end scientific preparedness/plumbing and hardware overhead not translated to task loss.')
(O/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'selected':rules[ix],'base_vs_identity':[{'base':d['base'],'delta':d['mean_delta'],'better':d['cluster_better'],'worse':d['cluster_worse'],'equal':d['cluster_equal']} for d in diffs if d['comparator']=='identity'and d['lambda_price']==penalty],
 'base_vs_global':[d['mean_delta'] for d in diffs if d['comparator']=='trained_global' and d['lambda_price']==penalty],'DID':statistics.fmean(did),'ordinary_equality':144,'costs':meta_total}))
