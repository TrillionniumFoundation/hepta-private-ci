"""Host-only freeze and first-stage packet; never executes a scientific fit."""
from pathlib import Path
import gzip,hashlib,json,os,shutil,zipfile
B=Path(__file__).resolve().parent;S=B/'head147_v3';R=B/'head147_v3_prepared';O=B/'cloud_head147_v3_fit'
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(path,obj):
    with path.open('x') as stream:json.dump(obj,stream,sort_keys=True,indent=2);stream.write('\n')
R.mkdir(exist_ok=False);O.mkdir(mode=0o700,exist_ok=False)
p=json.loads((B/'ls159_v2_prepared/PROTOCOL.json').read_text())
original=Path('/workspace/scratch/4ee13ef21c5c/ci/research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz').read_bytes();assert pin(original)==p['checkpoint']
model=(B/'ls159_v2_prepared/MODEL.private.json.gz').read_bytes();assert pin(model)==p['model'] and 'nominal_raw' not in json.loads(gzip.decompress(model))
(R/'MODEL.private.json.gz').write_bytes(model)
p.update(schema='hepta-original-head147-e044-v3',sources={str(f.relative_to(S)):pin(f.read_bytes()) for f in sorted(S.rglob('*.py'))},
    train_seed=int.from_bytes(os.urandom(16),'big'),selection_seed=int.from_bytes(os.urandom(16),'big'),
    parameters='original w2[:3,:48] and b2[:3], 147 existing coordinates; all other semantic fields and parameter words fixed',
    teacher='original legal F64 terminal t and score m; target m+(E[V_lambda(child)]-U_t)/A with common A>0; inclusive teacher price .01+lambda',
    support_limit='if computed original sigmoid p differs from .5, STOP cannot win legal terminal comparison',
    writeback='componentwise F64 add; exact realized difference Fraction(saved)-Fraction(before); original bytes on zero edit',
    method_scope='same147 support and radius for Direct/Adam; finite fixed-price menu, not optimal dual; no encoder training',
    prediction='original NumpyPolicy.predict on actual serialized checkpoint; only protected represent values cached; each unique model/world three uncached predict qualifications',
    duplicates='reuse action arrays only for identical complete checkpoint byte identity; e6 checked first; logical/actual counts separate',
    primary_comparison=['selected_direct','selected_adam'],secondary_comparisons=[['selected_direct','e6'],['selected_direct','noprice_direct']],
    report_all=['e6','zero147']+[f'{m}_l{k}_raw' for k in range(4) for m in ['direct','adam']]+['selected_direct','selected_adam','noprice_direct','noprice_adam'],
    sampling='new32/16/64 IID declared product domain; duplicates retained; prior tests exposed and not reused',
    stages=['fit','select_seal','full_materialize','evaluate_and_statistics'],
    execution='priority official Colab cpu60 private profile; bounded local fallback only if route unavailable and origin recorded; no change to science',
    environment='fit records actual Python/Numpy/zlib/threads/pools; subsequent phases must match before science; no historical cloud version assumed',
    test_seed_creation='after verified candidate seal and full-checkpoint materialization receipt',fit_nominal_access=False,
    full_materialization='only after seal load full original172222B; match saved147 words and original Actor to fit-only checkpoint; zero full original gzip identity',
    rollback='research staging only; if either law mean/risk/calls finite-test gate fails, restore exact before bytes; never subtract delta; retain immutable candidate',
    graph_arithmetic='original F64 Oracle words, exact rational row normalization and sum of F64 edge fees',
    caps={'train_augmented_states':200000,'per_world_states':5461,'CPU_soft':45,'CPU_hard':46,'wall_seconds':60,'AS_bytes':1<<30,'file_bytes':4<<20},
    quality_claim='research finite-world quality only; no market data or production adoption')
p['statistics']['bootstrap_seed']=20261225046
p['statistics']['contrasts']=[['selected_direct','selected_adam'],['selected_direct','e6'],['selected_adam','e6'],['selected_direct','noprice_direct'],['selected_adam','noprice_adam'],['direct_l0_raw','adam_l0_raw']]
write(R/'PROTOCOL.json',p)
with zipfile.ZipFile(O/'sources.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for name,ident in p['sources'].items():
        raw=(S/name).read_bytes();assert pin(raw)==ident
        info=zipfile.ZipInfo(name,date_time=(2026,12,25,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;archive.writestr(info,raw)
for name in ['PROTOCOL.json','MODEL.private.json.gz']:shutil.copyfile(R/name,O/name)
shutil.copyfile(S/'cloud_entry.py',O/'cloud_entry.py')
write(O/'REQUEST.json',{'schema':'hepta-head147-v3-cloud-request','phase':'fit','protocol':pin((O/'PROTOCOL.json').read_bytes())})
remote='/home/qian-qi/hepta-wsp-e044-head147-v3/fit';request='wsp-e044-head147-fit-v3-r1'
files=[{'name':name,'path':remote+'/'+name,**pin((O/name).read_bytes())} for name in ['sources.zip','PROTOCOL.json','MODEL.private.json.gz','REQUEST.json']]
manifest={'schema':'hepta-private-input-manifest-v1','owning_task':request,'is_private':True,'license_name':'LicenseRef-User-Authorized-Private-Research','total_bytes':sum(x['bytes'] for x in files),'files':files}
write(O/'private-inputs.json',manifest)
identities={f.name:pin(f.read_bytes()) for f in sorted(O.iterdir()) if f.is_file()}
write(O/'UPLOAD_IDENTITIES.json',{'remote_directory':remote,'request_id':request,'files':identities,'artifacts':['results/head147_fit_core.zip','results/head147_fit_checkpoints.zip','results/head147_fit_receipt.json'],'following_requests':['wsp-e044-head147-select-v3-r1','wsp-e044-head147-materialize-v3-r1','wsp-e044-head147-evaluate-v3-r1'],'science_runs_created':0})
for f in O.iterdir():os.chmod(f,0o600)
assert len(files)==4 and all(f['bytes']<=4<<20 for f in files) and manifest['total_bytes']<=8<<20
print(json.dumps({'output':str(O),'protocol':pin((O/'PROTOCOL.json').read_bytes()),'input_bytes':manifest['total_bytes'],'source':pin((O/'cloud_entry.py').read_bytes()),'source_archive':pin((O/'sources.zip').read_bytes())},indent=2))
