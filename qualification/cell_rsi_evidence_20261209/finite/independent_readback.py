from pathlib import Path
import hashlib,json,gzip,math,statistics,sys,time
d=Path('/home/qian-qi/.local/share/hepta-cell-audit-043f/finite-independent-control-043f-v1')
out=d/'independent-readback-v1';out.mkdir(mode=0o700)
record=json.loads((d/'COLLECT_V1.json').read_bytes())['result'];rid='hepta-finite-independent-beam-043f-20261209-kaggle-v1'
assert record['request_id']==rid and record['provider']=='kaggle' and record['state']=='COLLECTED'
assert record['outcome']['compute_succeeded'] and not record['outputs']['missing_expected_artifacts']
assert record['intent']['source_sha256']==record['execution_source']['original_sha256']=='db16f666b486ad921a50b4b7813f87874a5fc0af2f7c83a140c44e7d2277ae3e'
def h(x):return hashlib.sha256(x).hexdigest()
files={}
for row in record['outputs']['files']:
 name=row['name'];p=Path(row['path'])
 assert str(p.parent.parent)==record['outputs']['directory'] and p.name==name and p.is_file() and not p.is_symlink() and row['bytes']<122881
 data=p.read_bytes();assert len(data)==row['bytes'] and h(data)==row['sha256']
 (out/name).write_bytes(data);files[name]=data
manifest=json.loads(files.pop('hepta-execution-manifest.json'))
assert manifest['request_id']==record['provider_request_id']
assert {x['path']:(x['bytes'],x['sha256']) for x in manifest['files']}=={k:(len(v),h(v)) for k,v in files.items()}
arms={}
costs={}
for arm in ('ordinary','repository'):
 raw=gzip.decompress(files['finite-'+arm+'.json.gz']);assert len(raw)<1048576
 obj=json.loads(raw);assert obj['arm']==arm and obj['source_commit']=='ba31fbf3e0e0f63bb123a686159cf2077d76e068' and obj['passed'] and len(obj['initials'])==32
 rows=obj['candidates'];assert len(rows)==15
 for i,r in enumerate(rows):
  assert len(r['observations'])==16 and r['digest']==h(json.dumps(r['program'],sort_keys=True).encode())
  assert [(o['seed'],o['residual']) for o in r['observations']]==[(n,t) for n in ([17,29,43,59] if i<12 else [67,79,97,109]) for t in [0.,0.2,0.6,1.]]
  assert sum(o['charged'] for o in r['observations'])==r['adaptation_macs'] and sum(o['evaluated'] for o in r['observations'])==r['outer_macs']
  assert all(o['fitted'] in [q[1] for q in o['proposals']] and set(o['predictions'])=={'A0','A1','B'} for o in r['observations'])
 def choose(records):
  ref=[o['loss']['B'] for o in records[0]['observations']]
  good=[]
  for r in records:
   obs=[o['loss']['B'] for o in r['observations']];avg=statistics.fmean(obs)
   if avg<=statistics.fmean(ref)+.02 and all(a<=b+.10 for a,b in zip(obs,ref)):
    good.append((r['adaptation_macs'],avg,r['digest']))
  return min(good)[-1]
 assert [rows[0]['digest'],choose(rows[:5]),choose(rows[:12])]==obj['lineage']
 assert [r['digest'] for r in rows[12:]]==obj['lineage'] and choose(rows[12:])==obj['promoted']
 costs[arm]=dict(physical_prior_fits=len(obj['initials']),physical_policy_cases=sum(len(r['observations']) for r in rows),
    physical_shared_or_private_proposals=sum(len(o['proposals']) for r in rows for o in r['observations']),
    initialization_macs=sum(o['initialization_macs'] for o in obj['initials']),adaptation_macs=sum(r['adaptation_macs'] for r in rows),outer_macs=sum(r['outer_macs'] for r in rows),wall_ns=obj['wall_ns'],cpu_ns=obj['cpu_ns'],maxrss_kib=obj['maxrss_kib_linux'],python=obj['python'],numpy=obj['numpy'])
 arms[arm]=obj
a,b=arms['ordinary'],arms['repository']
assert a['candidates']==b['candidates'] and a['initials']==b['initials'] and a['lineage']==b['lineage'] and a['promoted']==b['promoted']
result=dict(state='matched',cross_arm_identical_policy_case_records=240,physical_policy_case_evaluations_both_arms=480,physically_recomputed_initial_priors_both_arms=64,
       charged_by_arm=costs,seed_clusters={'training':4,'validation':4,'fresh_confirmation':0},training_candidates_per_arm=12,validation_rows_per_arm=3,
       lineage=a['lineage'],selected_program=next(r['program'] for r in a['candidates'] if r['digest']==a['promoted']),promoted=a['promoted'],
       raw_artifacts={k:{'bytes':len(v),'sha256':h(v)} for k,v in files.items()},frozen_source_sha256=record['intent']['source_sha256'],
       independent_reduction='Python standard library arithmetic mean, original decision recomputed independently per arm. Every per-case observation object is strictly equal across arms including all three prediction digests and both losses, candidate/selected digests and measured adaptation/outer MACs.')
(out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
