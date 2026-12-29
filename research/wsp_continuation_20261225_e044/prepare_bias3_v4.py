"""Host-only freeze of five fixed semantic programs; no quality evaluation."""
import ast,gzip,hashlib,json,os,shutil,zipfile
from pathlib import Path
B=Path(__file__).resolve().parent;S=B/'bias3_v4';R=B/'bias3_v4_prepared';O=B/'cloud_bias3_v4_programs'
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(path,obj):
    with path.open('x') as stream:json.dump(obj,stream,sort_keys=True,indent=2);stream.write('\n')

prior=json.loads((B/'head147_v3_prepared/PROTOCOL.json').read_text())
model=(B/'head147_v3_prepared/MODEL.private.json.gz').read_bytes()
assert pin(model)==prior['model'] and 'nominal_raw' not in json.loads(gzip.decompress(model))
qualification=json.loads((B/'BIAS3_V4_FUNCTIONAL_QUALIFICATION.json').read_text())
for name,ident in qualification['sources'].items():assert pin((S/name).read_bytes())==ident
assert qualification['completed'] and qualification['new_world_samples']==0 and qualification['parameter_fit_calls']==0
domain=next(ast.literal_eval(node.value) for node in ast.parse((S/'worlds.py').read_text()).body if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DOMAIN' for t in node.targets))
labels=['bias_g'+str(k) for k in range(5)]
p={'schema':'hepta-original-bias3-e044-v4','checkpoint':prior['checkpoint'],'model':prior['model'],
   'evaluation_law':prior['evaluation_law'],'radius':prior['radius'],'eta':'1','domain':domain,
   'gammas':['1/1024','1/256','1/64','1/16','1/4'],'training_worlds':0,'selection_worlds':16,'test_worlds':64,
   'selection_seed':int.from_bytes(os.urandom(16),'big'),
   'sources':{str(f.relative_to(S)):pin(f.read_bytes()) for f in sorted(S.rglob('*.py'))},
   'functional_qualification':pin((B/'BIAS3_V4_FUNCTIONAL_QUALIFICATION.json').read_bytes()),
   'parameters':'only original b2[:3]; all other4321 network words, tables and fields fixed',
   'program':'five fixed b2[:3] -= gamma F64 programs; no gradient, training labels, target compilation or parameter fitting',
   'behavior_feedback':'selection and test evaluate complete original-Actor behavior; no claim of being data-free',
   'writeback':'componentwise original F64 add; actual difference Fraction(saved)-Fraction(before); original bytes on zero',
   'semantic_gate':'all physical states: edited continuation implies same baseline action; original terminal words and legal mask protected; all3 continuation scores nonincreasing',
   'finite_scope':'prefix proof only for the checked finite graphs; each law separately checked, no universal unseen-world guarantee',
   'selection':'all16 world semantic gates plus mean>=E6, pooledCVaR95<=E6, inclusive_calls<=E6; maximize original J, strict improvement else E6; gamma-order first tie',
   'prediction':'actual serialized checkpoint and original NumpyPolicy.predict; only protected represent cached; three uncached predict probes per unique model/world',
   'duplicates':'only identical complete checkpoint bytes reuse actions/qualification; E6 evaluated first; actual/logical counts separate',
   'primary_comparison':['semantic_selected','e6'],'exploratory_comparisons':[[label,'e6'] for label in labels],
   'report_all':['e6','zero_bias3',*labels,'semantic_selected'],
   'sampling':'new16/64 IID declared product domain; old TRAIN used only fixed-menu functional qualification; prior tests not reused',
   'stages':['programs','select_seal','full_materialize','evaluate_and_statistics'],
   'test_seed_creation':'after verified candidate seal and full-checkpoint materialization receipt',
   'nominal_before_seal':False,'full_materialization':'only after seal load complete172222B original; match3 bias words and canonical reduced model; original Actor qualification',
   'rollback':'research staging selected only; any test semantic or either-law mean/risk/calls gate failure restores exact before gzip; all immutable arms retained; no reselection',
   'J':'mean - pooled_CVaR95(loss)/4 - inclusive_calls/100',
   'graph_arithmetic':'original F64 Oracle words; exact rational row normalization and sum of F64 edge fees',
   'environment':'program stage records actual Python/NumPy/zlib/thread environment/pools; every dependent phase must match',
   'execution':'official Colab/Kaggle priority; recorded bounded local fallback if unavailable, same frozen source and menus',
   'caps':{'selection_augmented_states':200000,'test_augmented_states':500000,'per_world_states':5461,
       'CPU_soft':45,'CPU_hard':46,'wall_seconds':60,'AS_bytes':1<<30,'file_bytes':4<<20},
   'statistics':{'bootstrap_replicates':4000,'bootstrap_seed':20261225047,
       'contrasts':[['semantic_selected','e6']]+[[label,'e6'] for label in labels],
       'method':'paired whole-world multinomial resampling; same weights all candidates/laws; re-pool PMF then CVaR',
       'scope':'pointwise approximate percentile95 conditional on frozen programs/selection; no simultaneous or population superiority; mean/calls Hoeffding widths8/12'},
   'quality_claim':'finite research worlds only; no new market data or production adoption; no same-objective Adam comparison'}

R.mkdir(mode=0o700,exist_ok=False);O.mkdir(mode=0o700,exist_ok=False)
(R/'MODEL.private.json.gz').write_bytes(model);write(R/'PROTOCOL.json',p)
with zipfile.ZipFile(O/'sources.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for name,ident in p['sources'].items():
        raw=(S/name).read_bytes();assert pin(raw)==ident
        info=zipfile.ZipInfo(name,date_time=(2026,12,25,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
        archive.writestr(info,raw)
for name in ['PROTOCOL.json','MODEL.private.json.gz']:shutil.copyfile(R/name,O/name)
shutil.copyfile(S/'cloud_entry.py',O/'cloud_entry.py')
write(O/'REQUEST.json',{'schema':'hepta-bias3-v4-cloud-request','phase':'programs','protocol':pin((O/'PROTOCOL.json').read_bytes())})
remote='/home/qian-qi/hepta-wsp-e044-bias3-v4/programs';request='wsp-e044-bias3-programs-v4-r1'
files=[{'name':name,'path':remote+'/'+name,**pin((O/name).read_bytes())} for name in ['sources.zip','PROTOCOL.json','MODEL.private.json.gz','REQUEST.json']]
manifest={'schema':'hepta-private-input-manifest-v1','owning_task':request,'is_private':True,
    'license_name':'LicenseRef-User-Authorized-Private-Research','total_bytes':sum(f['bytes'] for f in files),'files':files}
write(O/'private-inputs.json',manifest)
write(O/'UPLOAD_IDENTITIES.json',{'remote_directory':remote,'request_id':request,
    'files':{f.name:pin(f.read_bytes()) for f in sorted(O.iterdir()) if f.is_file()},
    'artifacts':['results/bias3_programs_core.zip','results/bias3_programs_checkpoints.zip','results/bias3_programs_receipt.json'],
    'following_requests':['wsp-e044-bias3-'+phase+'-v4-r1' for phase in ('select','materialize','evaluate')],'science_runs_created':0})
for folder in (R,O):
    for f in folder.iterdir():os.chmod(f,0o600)
assert len(files)==4 and all(0<f['bytes']<=4<<20 for f in files) and manifest['total_bytes']<=8<<20
assert (O/'cloud_entry.py').stat().st_size<=262144
print(json.dumps({'output':str(O),'protocol':pin((O/'PROTOCOL.json').read_bytes()),'input_bytes':manifest['total_bytes'],
    'source':pin((O/'cloud_entry.py').read_bytes()),'source_archive':pin((O/'sources.zip').read_bytes())},indent=2))
