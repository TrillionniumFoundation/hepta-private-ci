import hashlib,json,os,stat,sys,zipfile
from fractions import Fraction as F
from pathlib import Path
os.umask(0o077)
spec=json.load(sys.stdin);root=Path(sys.argv[1]);out=Path(sys.argv[2])
assert root.resolve()==root and out.resolve()==out and not out.exists()
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canon(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def read(path):
 p=Path(path);s=p.lstat()
 assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1
 return p.read_bytes()
def put(name,raw):
 p=out/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:
  assert f.write(raw)==len(raw);f.flush();os.fsync(f.fileno())
 assert read(p)==raw
 return dict(ident(raw),git_blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
def frac(pair):
 assert type(pair) is list and len(pair)==2 and all(type(x) is str for x in pair)
 assert int(pair[1])>0
 return F(int(pair[0]),int(pair[1]))
def interval(pair):
 a,b=map(frac,pair);assert a<=b;return a,b
def fm(d):
 r={k:frac(d[k]) for k in ('joint_quality','fee','reward','failure_mass','explicit_stop_mass')}
 r['modal_means']=list(map(frac,d['modal_means']));r['depth_masses']=list(map(frac,d['depth_masses']))
 assert r['reward']==r['joint_quality']-r['fee']
 assert len(r['modal_means'])==4 and len(r['depth_masses'])==3
 return r
def wire(x):
 if type(x) is F:return [str(x.numerator),str(x.denominator)]
 if type(x) is tuple or type(x) is list:return [wire(y) for y in x]
 if type(x) is dict:return {k:wire(v) for k,v in x.items()}
 return x
archive_name='ACTUAL_PORTFOLIO_ORIGINALS.private.zip'
before=read(root/archive_name);assert ident(before)==spec['archive']
with zipfile.ZipFile(root/archive_name) as z:
 names=z.namelist()
 assert len(names)==len(set(names))==256 and z.testzip() is None
 assert all(not n.startswith('/') and '..' not in Path(n).parts for n in names)
 words={n:z.read(n) for n in names}
assert sum(map(len,words.values()))==30584094
files={n:ident(w) for n,w in words.items()}
def doc(n):return json.loads(words[n])
control=doc('CONTROL_FILE_MANIFEST.json')
assert control['files']=={n:v for n,v in files.items() if n!='CONTROL_FILE_MANIFEST.json'}
for n,w in words.items():assert read(root/n)==w
current=set()
for parent,dirs,fnames in os.walk(root,followlinks=False):
 for d in dirs:assert stat.S_ISDIR((Path(parent)/d).lstat().st_mode)
 for n in fnames:current.add((Path(parent)/n).relative_to(root).as_posix())
assert current==set(words)|{archive_name,'CONTROL_TERMINAL.json'}
terminal_raw=read(root/'CONTROL_TERMINAL.json');terminal=json.loads(terminal_raw)
native=spec['native_status']
assert native['job_id']=='1a2a47e11a0-d253-156df' and type(native['exit_code']) is int and native['exit_code']==0
assert native['state']=='succeeded' and native['output_durable'] is True and native['output_complete'] is True
assert native['timed_out'] is False and native['automatic_retry'] is False
assert native['log_truncated']=={'stdout':False,'stderr':False}
assert native['log_synced']=={'stdout':True,'stderr':True}
assert native['log_bytes']=={'stdout':{'seen':1444,'stored':1444},'stderr':{'seen':0,'stored':0}}
assert spec['native_stderr']=='' and len(spec['native_stdout'].encode())==1444
assert terminal==json.loads(spec['native_stdout'])
assert terminal['passed'] is True and terminal['finalization_complete'] is True
assert terminal['process_absence_established'] is True and terminal['hold_runtime'] is False
assert terminal['completed_graphs']==5 and terminal['completed_solver_requests']==10
assert terminal['driver_real_exit_code']==terminal['gate_real_exit_code']==0
assert terminal['source_manifest_sha256']==spec['candidate'] and terminal['control_manifest_sha256']==spec['control']
assert terminal['input_specification_sha256']==spec['input']
assert terminal['archive']['archive']==dict(name=archive_name,**spec['archive'])
assert terminal['archive']['files']==256 and terminal['archive']['raw_bytes']==30584094
assert ident(terminal_raw)==spec['terminal']
for prefix in ('ORIGINAL_SOURCE','STAGED_SOURCE','ORIGINAL_INPUT'):
 assert doc(prefix+'_IDENTITIES_BEFORE.json')==doc(prefix+'_IDENTITIES_AFTER.json')
assert len(doc('ORIGINAL_INPUT_IDENTITIES_BEFORE.json'))==67
for n,pin in spec['sources'].items():assert files['stage/research/'+n]=={k:pin[k] for k in ('bytes','sha256')}
assert len(spec['sources'])==81
for n,pin in spec['controller'].items():assert files['controller_source/'+n]=={k:pin[k] for k in ('bytes','sha256')}
cc=doc('CONTROL_CONTENT.private.json')
assert cc['passed'] is False and cc['verification_passed'] is True and cc['finalization_pending'] is True
assert cc['failures']==[] and cc['driver_launches']==cc['gate_launches']==1
for role in ('driver','gate'):
 d=cc[role];assert type(d['actual_exit_code']) is int and d['actual_exit_code']==0
 assert d['leader_and_group_absent'] is True and d['timed_out'] is False and d['automatic_retry'] is False
 assert words[role+'_process/CHILD_STDERR.original.bin']==b''
child={n[len('driver_output/'):]:v for n,v in files.items() if n.startswith('driver_output/')}
assert len(child)==139
def cd(n):return doc('driver_output/'+n)
ct=cd('TERMINAL.private.json');content=cd('RESULT.private.json');listing=cd('OUTPUT_MANIFEST.json')
assert ct['passed'] is True and ct['finalization_complete'] is True
for key,n in [('content_record','RESULT.private.json'),('output_manifest','OUTPUT_MANIFEST.json')]:
 assert ct[key]==dict(name=n,**child[n])
assert content['passed'] is False and content['finalization_pending'] is True
assert content['arithmetic_completed'] is True and content['failures']==[]
assert content['source_manifest_sha256']==spec['candidate'] and content['input_specification_sha256']==spec['input']
assert content['expected_graphs']==5 and content['expected_solver_results']==10
assert content['source_and_inputs_fully_rechecked'] is True
assert set(listing['files'])==set(child)-{'OUTPUT_MANIFEST.json','TERMINAL.private.json'}
for n,row in listing['files'].items():
 assert {k:row[k] for k in ('bytes','sha256')}==child[n]
 assert row['write_status']=='complete' and row['write_attempt']==dict(intended=child[n],created=True,durability_confirmed=True)
gate=doc('gate_process/CHILD_STDOUT.original.bin')
assert gate['passed'] is True and gate['original_process_exit_code']==0
assert gate['source_manifest_sha256']==spec['candidate'] and gate['input_specification_sha256']==spec['input']
assert gate['terminal_sha256']==child['TERMINAL.private.json']['sha256']
assert gate['complete_output_files']==139 and gate['complete_output_bytes']==sum(x['bytes'] for x in child.values())
assert gate['graphs']==5 and gate['solver_requests']==10 and len(gate['graph_checks'])==5
assert gate['numeric_source_law_and_policy_arithmetic_rechecked'] is True
assert gate['independent_optimizer_or_original_science_reexecuted'] is False
assert gate['original_full_a16_gate_rechecked'] is True
assert doc('driver_process/CHILD_STDOUT.original.bin')=={k:content[k] for k in ('mode','arm','progress')}|{'passed':True}
assert content['progress']==dict(fresh_posterior_graphs_built=5,graphs_completed=5,original_trees_preserved=40,pending=None,solver_results_preserved=10,stage='complete',typed_laws_preserved=40)
graph_checks=[];aggregate=[]
stages=['initial','supervised_08','supervised_32','joint_01','joint_02']
assert [g['prefix'] for g in content['graphs']]==['actual/'+s for s in stages]
for i,g in enumerate(content['graphs']):
 row=dict(g);binding=row.pop('binding_record');n=binding['name']
 assert binding==dict(name=n,**child[n]) and cd(n)['summary']==row
 assert g['counts']['source_trees']==8 and g['counts']['source_terminals']==584
 assert g['counts']['conditional_source_atoms']==648 and g['counts']['solver_requests']==2
 assert g['checkpoint_sha256']==spec['checkpoint_sha256'][i]
 b=fm(g['baseline_metrics']);lo,hi=interval(g['baseline_ce_interval'])
 assert sum(b['depth_masses'])==1 and b['explicit_stop_mass']==sum(b['depth_masses'][:2])
 assert all(0<=x<=1 for x in b['modal_means']+[b['joint_quality'],b['failure_mass']])
 assert b['failure_mass']==(1 if i==0 else 0)
 requests=g['request_statuses']
 assert [r['contract'] for r in requests]==['free_CE','hard_failure_zero']
 assert requests[0]['status']=='feasible_certified_gap'
 assert requests[1]['status']==('exact_constraint_infeasible' if i==0 else 'feasible_certified_gap')
 if i:assert requests[0]['physical_differences']==requests[1]['physical_differences'] and requests[0]['ce_gain_interval']==requests[1]['ce_gain_interval']
 d=fm(requests[0]['physical_differences']);dl,du=interval(requests[0]['ce_gain_interval'])
 assert dl>0 and d['joint_quality']>=0 and d['modal_means'][0]>=0 and d['fee']<0
 assert sum(d['depth_masses'])==0 and d['failure_mass']==0
 assert d['explicit_stop_mass']==sum(d['depth_masses'][:2])
 opt={k:(b[k]+d[k]) for k in ('joint_quality','fee','reward','failure_mass','explicit_stop_mass')}
 opt['modal_means']=[x+y for x,y in zip(b['modal_means'],d['modal_means'])]
 opt['depth_masses']=[x+y for x,y in zip(b['depth_masses'],d['depth_masses'])]
 assert all(0<=x<=1 for x in opt['modal_means']+opt['depth_masses']+[opt['joint_quality'],opt['failure_mass']])
 assert sum(opt['depth_masses'])==1
 graph_checks.append(dict(stage=stages[i],full_binding_summary_equal=True,checkpoint_sha256=g['checkpoint_sha256'],exact_linear_reward_decomposition=True,completed_contracts=[r['status'] for r in requests],baseline=wire(b),optimized=wire(opt),differences=wire(d),baseline_CE=wire((lo,hi)),CE_gain=wire((dl,du))))
 aggregate.append(dict(stage=stages[i],decimal_values_are_display_approximations=True,
 baseline_text=float(b['modal_means'][0]),optimized_text=float(opt['modal_means'][0]),
 baseline_G=float(b['joint_quality']),optimized_G=float(opt['joint_quality']),
 quality_gain=float(d['joint_quality']),fee_saving=-float(d['fee']),
 baseline_CE_midpoint=float((lo+hi)/2),CE_gain_midpoint=float((dl+du)/2),
 optimized_CE_midpoint=float((lo+hi+dl+du)/2),failure=float(opt['failure_mass']),
 STOP_mass=float(opt['explicit_stop_mass'])))
assert read(root/archive_name)==before
report=dict(schema='a16-v4-actual-root-original-collection-v1',passed=True,archive=spec['archive'],
 members=256,raw_bytes=30584094,child_files=139,graphs=5,requests=10,trees=40,leaves=2920,conditional_atoms=3240,
 all_original_bytes_CRC_namespace_SHA_checked=True,all_sources_and_inputs_before_after_equal=True,
 source_files=81,controller_files=len(spec['controller']),original_input_files=67,
 graph_checks=graph_checks,aggregate_display=aggregate,original_gate=gate,terminal=terminal,
 scope='Full saved originals and independent exact aggregate arithmetic; no model/codec/optimizer/exp-log replay.',
 source_commit=spec['source_commit'],candidate_manifest_sha256=spec['candidate'],
 control_manifest_sha256=spec['control'],native_job=native['job_id'],
 scientific_heldout_execution=False,shared_actor_or_general_recursive_NDU_optimum=False,
 failed_first_actual_preserved='562587be666ef46b4afbde410553d29940a74c2fd8dee54c0e6b3345f4d63cee')
out.mkdir(mode=0o700)
ids={}
for name,raw in {'ROOT_COLLECTION.json':canon(report),'ROOT_FILE_IDENTITIES.json':canon(files),
 'ROOT_COLLECTION_CHECK.py':spec['checker_source'].encode(),'NATIVE_STATUS.original.json':canon(native),
 'NATIVE_STDOUT.original.txt':spec['native_stdout'].encode(),'NATIVE_STDERR.original.txt':b''}.items():ids[name]=put(name,raw)
print(json.dumps(dict(passed=True,graphs=5,requests=10,members=256,files=ids),sort_keys=True))
