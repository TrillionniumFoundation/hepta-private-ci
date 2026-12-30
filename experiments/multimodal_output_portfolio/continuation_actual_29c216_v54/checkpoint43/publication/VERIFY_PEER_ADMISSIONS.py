"""Metadata-only whole-source/peer admission; no candidate imports or execution."""
from pathlib import Path
import hashlib,io,json,zipfile,ast
R=Path(__file__).resolve().parent;B=R.parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def js(p):return json.loads(p.read_bytes())
def save(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
def verify_peer(root,delivery,expected_manifest,expected_zip):
    raw=(root/'SOURCE_MANIFEST.json').read_bytes();assert pin(raw)['sha256']==expected_manifest
    mf=json.loads(raw);rows=mf['files'];names=set()
    for row in rows:
        n=row['path'];assert n not in names and not n.startswith('/') and '..' not in Path(n).parts;names.add(n)
        p=root/n;assert not p.is_symlink() and pin(p.read_bytes())=={k:row[k] for k in ('bytes','sha256')}
        if n.endswith('.py'):ast.parse(p.read_bytes(),filename=n)
    archive=(delivery/'SOURCE_ORIGINALS.zip').read_bytes();assert pin(archive)==expected_zip
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert set(z.namelist())==names|{'SOURCE_MANIFEST.json'} and len(z.namelist())==len(names)+1
        assert z.testzip() is None
        for n in z.namelist():assert z.read(n)==(root/n).read_bytes()
    return {'manifest':pin(raw),'archive':pin(archive),'payload_files':len(names),'archive_members':len(names)+1,'all_members_complete_and_equal':True}
cond=B/'ndu_root/context_conditioning_and_training_v1'
cp=B/'ndu_theory/context_conditioning_and_training_peer_v1';cd=B/'ndu_theory/context_conditioning_and_training_peer_v1_delivery'
c=verify_peer(cp,cd,'95915207330ecc0d346d9cb8dcbd2bc8735a7c54b114863ba389c46b1f8aad65',{'bytes':44487,'sha256':'e2d27401105d5c374a6e0954eab2364654e9627d5543811cda639245d259999a'})
assert (cond/'THEORY_ZH.md').read_bytes()==(cp/'provenance/THEORY.corrected.original.md').read_bytes()
assert (cond/'provenance/THEORY_before_peer.original.md').read_bytes()==(cp/'provenance/THEORY.b7c6452d.original.md').read_bytes()
assert pin((cond/'THEORY_ZH.md').read_bytes())=={'bytes':11339,'sha256':'9de5aebd248196cbbffe0ee13cc3b3c2c8ffa358e14dbb5103a857b941dba1d2'}
c.update(schema='ndu-context-conditioning-root-peer-admission-v1',status='ADMIT_CONDITIONAL_THEORY_ONLY',theory=pin((cond/'THEORY_ZH.md').read_bytes()),peer_report=pin((cp/'REVIEW_ZH.md').read_bytes()),peer_full_sections_read=list(range(1,10)),closed_corrections=['discounted pooled asymptotic includes finite -rho E[v]','H Jensen comparison domain lies in H image; strictness on positive-mass support'],main_actual_audit='Root separately read the complete existing main RESULT; peer does not claim that independent main audit.',new_science_executed=False,all_blockers_closed=False)
save(cond/'ROOT_PEER_ADMISSION.json',c)
dr=B/'ndu_root/dynamic_share_forward_v1';dp=B/'ndu_theory/dynamic_share_forward_source_peer_v1';dd=B/'ndu_theory/dynamic_share_forward_source_peer_v1_delivery'
d=verify_peer(dp,dd,'9cc15860dae0a6d5deb19382d55ae666bc8f670004e475cb661df50cd1c6b257',{'bytes':424380,'sha256':'7ce62874533d925684bb53c9814a739a82fc1fff171efcee1a967c5d4259100e'})
pins=[]
for p in sorted([*dr.glob('source/*.py'),*dr.glob('saved/*.py')]):
    rel=p.relative_to(dr).as_posix();q=dp/'readset_v2'/rel
    if not q.exists():q=dp/'readset_v1'/rel
    assert q.is_file() and p.read_bytes()==q.read_bytes();ast.parse(p.read_bytes(),filename=rel)
    pins.append({'name':rel,**pin(p.read_bytes())})
assert len(pins)==14
assert pin((dr/'source/ds_recording.py').read_bytes())=={'bytes':1581,'sha256':'14eee68091179e35b0714fdeec01de65a41c7459c67da4bee11b5cdabbc1b6d8'}
assert pin((dr/'provenance/modal_recording.58b6.original.py').read_bytes())=={'bytes':6755,'sha256':'df6a1168034caa92f344be2316dc3d3545eb3cee86f815cb14cd572310bc495f'}
d.update(schema='ndu-dynamic-core-root-peer-admission-v1',status='CONDITIONAL_CORE_SOURCE_REVIEW',peer_full_sections_read=list(range(1,13)),core_files=pins,peer_authored_module='source/ds_recording.py',root_independently_reviewed_peer_authored_module=True,original_recorder_methods_inherited=True,root_closed_rejected_cap_plus_one_ledger=True,root_closed_lowercase_phase=True,core_import_or_execution=False,new_science_executed=False,actual=None,remaining=['complete new source closure and outer bootstrap','physical resource and archive closure','independent full saved consumer','new actual producer and saved reader'])
save(dr/'ROOT_CORE_PEER_ADMISSION.json',d)
old=dr/'DRAFT_STATUS.json';backup=dr/'provenance/DRAFT_STATUS.before_checkpoint43.original.json'
assert not backup.exists();backup.write_bytes(old.read_bytes())
save(old,{'schema':'ndu-dynamic-share-forward-draft-v2','stage':'PEER_REVIEWED_CORE_ONLY_NOT_FULLY_FROZEN','files':pins,'parent_manifest_sha256':'3e1b9d6a1e04d6ee8dcd72ab1a7987330feb2d93f27dd3274de49469cbc13707','core_import_or_execution':False,'new_project_calls':0,'science_actual':None,'remaining':d['remaining'],'independent_word_reader_source_present':True,'maximum_value_enclosures':160,'maximum_risk_sqrt_constructions':320,'recorder_limits':[5376,12288],'maximum_saved_ledger_rows_including_failed_last':12289,'maximum_joint_plus_ordinary_nodes':440,'maximum_joint_plus_ordinary_q_steps':6912,'maximum_joint_plus_ordinary_payloads':1760})
save(R/'ROOT_PEER_ADMISSIONS_COMPLETE.json',{'conditional':c,'dynamic':d,'candidate_or_core_imports':0,'scientific_calls':0})
print(json.dumps({'conditional':c['status'],'dynamic':d['status'],'dynamic_files':len(pins),'conditional_archive_members':c['archive_members'],'dynamic_archive_members':d['archive_members'],'candidate_or_core_imports':0}))
