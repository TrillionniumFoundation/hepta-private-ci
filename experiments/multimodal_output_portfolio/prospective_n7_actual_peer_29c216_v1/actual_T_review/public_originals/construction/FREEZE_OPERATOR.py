"""Freeze reviewed exact operator source and actual pre-target release pins."""
from pathlib import Path
import ast,json,sys,os,hashlib,zipfile
ROOT=Path('/home/qian-qi/work/ndu-n7-target-operator-93254713-v1')
REVIEW=Path('/home/qian-qi/work/ndu-n7-target-operator-source-review-93254713-v3')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def raw(p,cap,want=None):
 p=Path(p)
 if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):raise ValueError('Absolute ordinary path')
 a=p.stat()
 if not p.is_file() or a.st_nlink!=1 or a.st_size>cap:raise ValueError('Bounded single-link file')
 b=p.read_bytes();c=p.stat()
 if any(getattr(a,k)!=getattr(c,k) for k in ('st_dev','st_ino','st_size','st_nlink','st_mtime_ns','st_ctime_ns')):raise ValueError('Stable full read')
 if want is not None and pin(b)!={k:want[k] for k in ('bytes','sha256')}:raise ValueError('Exact full file identity')
 return b
def canon(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(p,b):
 p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 if raw(p,max(1,len(b)))!=b:raise ValueError('Complete created file readback')
 d=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 return {'path':str(p),**pin(b)}
spec=json.load(sys.stdin);mf=raw(REVIEW/'MANIFEST.json',16384,
 {'bytes':463,'sha256':'1d1d7365611102149c2a8f15d6aff832805ebd7908fa14389d7f928c773e7df0'})
reviewed=json.loads(mf);bodies={n:raw(REVIEW/n,65536,p) for n,p in reviewed.items()}
if set(bodies)!={'target_operator.py','read_target_originals.js','prepare_original_n7_stage.py','PROTOCOL_ZH.md'}:
 raise ValueError('Exact four independently reviewed operator source files')
for n,b in bodies.items():
 if n.endswith('.py'):ast.parse(b.decode())
gr=json.loads(raw(spec['new_G_R_complete']['path'],1<<20,spec['new_G_R_complete']))
if (not gr['passed'] or gr['schema']!='ndu.new7.actual-G-R-complete-before-T.v1'
    or gr['R_payloads_read_in_full']!=1120 or gr['T_access_permitted'] is not False):
 raise ValueError('Actual complete target-free candidate G/R')
sf=spec['scoring_source'];sm=json.loads(raw(sf['manifest']['path'],1<<20,sf['manifest']))
for n,p in sm['files'].items():
 path=Path(n)
 if path.is_absolute() or '..' in path.parts:raise ValueError('Contained complete scoring source')
 raw(Path(sf['root'])/path,4<<20,p)
sr=json.loads(raw(spec['scoring_source_review']['path'],1<<20,spec['scoring_source_review']))
if (sr['passed'] is not True or sr['source_manifest_sha256']!=sf['manifest']['sha256']
    or sr['canonical_string_to_int_binding_reviewed'] is not True
    or sr['private_target_reads']!=0 or sr['science_calls']!=0):
 raise ValueError('Independent exact S source review')
q=json.loads(raw(spec['scoring_source_qualification']['path'],1<<20,spec['scoring_source_qualification']))
if (q['passed'] is not True or q['source_manifest_sha256']!=sf['manifest']['sha256']
    or q['schema']!='ndu.new7.S.source-only-qualification.v1' or q['new_science_calls']!=0
    or q['new_target_or_public_data_reads']!=0 or q['source_before_after_equal'] is not True
    or q['target_admission_generation_native_score_API_called'] is not False):
 raise ValueError('Actual S zero-science qualification of this exact source')
t_review=raw(spec['operator_source_review']['path'],1<<20,spec['operator_source_review'])
regpath=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1/source/REGISTRATION.json')
reg=json.loads(raw(regpath,1<<20,{'bytes':55936,'sha256':'86642ae7f35d86757553a593f8dd15680520d959af77c787dee5b956c52f1655'}))
collect=json.loads(raw(spec['source_collect_metadata']['path'],1<<20,spec['source_collect_metadata']))
if collect['passed'] is not True or len(collect['windows'])!=7:raise ValueError('Original seven completed windows')
oldroot=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3')
if (oldroot/'first_target_install_r3').exists():raise ValueError('T must not have happened')
window_root='/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2/root_continuation_93254713_v1/window_recovery_v1'
rows=[]
for i,(p,w) in enumerate(zip(reg['public_rows'],collect['windows'])):
 if w['ordinal']!=i or w['root']!=window_root+'/first_window_%02d'%i:
  raise ValueError('Fixed original window order')
 rows.append({'episode_id':p['episode_id'],'participant_id':p['participant_id'],
  'original_window_root':w['root'],'descriptor_commitment':p['private_descriptor_commitment'],
  'window_identity':p['window_identity'],'source_asset_identity':p['source_asset_identity']})
plan={'schema':'ndu.n7.exact-target-operator-plan.v1',
 'new_generation_source_manifest_sha256':'1c91743e3f48fd4961534c294fa283623c66abc8e0aa4207be7b9c050af0dcf0',
 'source_host':'desktop','destination_host':'rog','source_calls_expected':35,
 'target_decode_score_encoder_model_calls':0,'global_never_exposed_claim':False,
 'new_G_R_complete':spec['new_G_R_complete'],'scoring_source':sf,
 'scoring_source_review':spec['scoring_source_review'],
 'scoring_source_qualification':spec['scoring_source_qualification'],
 'operator_source_review':spec['operator_source_review'],'reviewed_four_source_files':reviewed,
 'fixed_desktop_window_root':window_root,'source_collect_metadata':spec['source_collect_metadata'],
 'rows':rows,'normals_are_bounded_once_only':True,'no_automatic_target_source_retry':True,
 'source_qualification_and_readback_are_not_quality_optimization':True,
 'private_source_bodies_and_signed_URLs_never_for_public_Git':True,
 'formal_release_plan_supersedes_review_draft_label_only_not_its_fixed_semantics':True}
ROOT.mkdir(mode=0o700,exist_ok=False);src=ROOT/'source';src.mkdir(mode=0o700)
for n,b in bodies.items():write(src/n,b)
write(src/'RELEASE_PLAN.json',canon(plan))
files={n:pin(raw(src/n,1<<20)) for n in list(bodies)+['RELEASE_PLAN.json']}
mp=write(src/'SOURCE_MANIFEST.json',canon({'schema':'ndu.n7.exact-target-operator-source.v1','files':files}))
write(ROOT/'SOURCE_FREEZE_INPUT.original.json',canon(spec))
archive=ROOT/'SOURCE.original.zip'
with archive.open('xb') as stream:
 with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_STORED) as z:
  for n in list(files)+['SOURCE_MANIFEST.json']:z.writestr(n,raw(src/n,1<<20))
 stream.flush();os.fsync(stream.fileno())
with zipfile.ZipFile(archive) as z:
 if z.testzip() is not None:raise ValueError('Full source archive CRC')
 for n in files:
  if z.read(n)!=raw(src/n,1<<20,files[n]):raise ValueError('Exact archived source bytes')
result={'schema':'ndu.n7.target-operator-source-freeze.v1','passed':True,'source_manifest':mp,
 'reviewed_four_source_files_equal':True,'source_files':files,
 'source_archive':{'path':str(archive),**pin(raw(archive,4<<20))},
 'private_target_reads':0,'science_calls':0,'formal_frozen_plan':{'path':str(src/'RELEASE_PLAN.json'),**files['RELEASE_PLAN.json']}}
rp=write(ROOT/'SOURCE_INSTALL_RESULT.json',canon(result))
print(json.dumps({'passed':True,'result':rp,**result},sort_keys=True,separators=(',',':')))
