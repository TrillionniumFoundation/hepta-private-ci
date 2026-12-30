"""Append complete reviewed originals and explicitly scoped source-only research."""
from pathlib import Path
import gzip,hashlib,io,json,zipfile
R=Path(__file__).resolve().parent;B=R.parent;C=R/'candidate';C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v55/checkpoint47/'
PARENT='54c6b58e748f080d5c74a722737e7da7b05de9e8';TREE='9b4d582171c9b46a5830110713073453976e4da3'
entries=[];archives=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def write(p,o):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def whole(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        ns=z.namelist();assert len(ns)==len(set(ns)) and z.testzip() is None
        members={n:pin(z.read(n)) for n in ns}
    return members
def add(src,dst):
    raw=src.read_bytes();target=C/dst;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    entries.append({'path':PREFIX+dst,'local_path':str(target),'mode':'100644','type':'blob',**pin(raw),'git_blob_sha1':git(raw),'existing_blob':None})
    if dst.endswith(('.zip','.zip.gz')):
        zr=gzip.decompress(raw) if dst.endswith('.gz') else raw;members=whole(zr)
        archives.append({'path':dst,'transport':pin(raw),'original_zip':pin(zr),'members':members,'member_count':len(members)})
def bundle(src,dst):
    raw=src.read_bytes();gz=gzip.compress(raw,compresslevel=9,mtime=0)
    if len(raw)>11<<20:
        parent=Path(dst).parent;parts=[]
        for i,off in enumerate(range(0,len(raw),8<<20)):
            body=raw[off:off+(8<<20)];name=Path(dst).name+'.part'+str(i).zfill(2)
            p=R/'transport'/parent/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
            add(p,(parent/name).as_posix());parts.append({'name':name,'offset':off,**pin(body)})
        manifest={'schema':'ndu.lossless-archive-transport-parts.v1','original_name':Path(dst).name,'original_zip':pin(raw),'parts':parts,'scientific_source_or_archive_bytes_changed':False}
        p=R/'transport'/parent/(Path(dst).name+'.parts.json');write(p,manifest);add(p,(parent/p.name).as_posix())
        add(R/'REASSEMBLE_ARCHIVE.py',(parent/'REASSEMBLE_ARCHIVE.py').as_posix())
        assert b''.join((R/'transport'/parent/x['name']).read_bytes() for x in parts)==raw
        members=whole(raw);archives.append({'path':dst,'transport_parts':parts,'manifest':(parent/p.name).as_posix(),'original_zip':pin(raw),'members':members,'member_count':len(members)})
    elif len(raw)>1<<20 and len(gz)*10<len(raw)*9:
        p=R/'transport'/Path(dst+'.gz').name;p.parent.mkdir(exist_ok=True);p.write_bytes(gz)
        assert gzip.decompress(gz)==raw;add(p,dst+'.gz')
    else:add(src,dst)
def pack(src,name):
    assert src.is_dir(),str(src);buf=io.BytesIO();snapshot={}
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(src.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc':
                assert not p.is_symlink();body=p.read_bytes();snapshot[p]=pin(body)
                i=zipfile.ZipInfo(p.relative_to(src).as_posix(),date_time=(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100444<<16;z.writestr(i,body)
    for p,v in snapshot.items():assert pin(p.read_bytes())==v,'Input changed while packing: '+str(p)
    p=R/name;p.write_bytes(buf.getvalue());return p
def group(src,dst,names):
    for n in names.split():add(src/n,dst+'/'+n)
def actual(src,dst,name):
    bundle(pack(src,name),dst+'/COMPLETE_ORIGINALS.zip')
    for p in sorted(src.rglob('*ADMISSION.json')):add(p,dst+'/'+p.relative_to(src).as_posix())

# Prefer a whole lossless gzip transport before splitting an original ZIP.
bundle_split = bundle
def bundle(src,dst):
    raw=src.read_bytes();gz=gzip.compress(raw,compresslevel=9,mtime=0)
    if len(raw)>1<<20 and len(gz)*10<len(raw)*9 and len(gz)<11<<20:
        p=R/'transport'/(dst+'.gz');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(gz)
        assert gzip.decompress(gz)==raw and len(gz)<11<<20;add(p,dst+'.gz')
    else:
        if len(raw)>=11<<20:return bundle_split(src,dst)
        add(src,dst)

manifests=[]
def declared(p,name='SOURCE_MANIFEST.json'):
    raw=(p/name).read_bytes();m=json.loads(raw);r=m['files']
    rows=r if isinstance(r,dict) else {x['path']:{k:x[k] for k in ('bytes','sha256')} for x in r}
    assert all(pin((p/n).read_bytes())==v for n,v in rows.items())
    manifests.append({'path':str(p.relative_to(B)),'manifest_name':name,'manifest':pin(raw),'files':len(rows),'bytes':sum(x['bytes'] for x in rows.values()),'semantic_audit_not_inferred_from_byte_check':True})
    return m

def fetched(p):
    x=js(p);assert not x.get('isError');return json.loads(x['structuredContent']['content'])
assert fetched(R/'REF_BEFORE.original.json')['object']['sha']==PARENT
assert fetched(R/'PARENT_COMMIT.original.json')['tree']['sha']==TREE
for i in (1,2):(R/f'PARENT_TREE_{i}.original.json').write_bytes((B/'root_publication_v54_checkpoint46'/f'NEW_TREE_{i}.original.json').read_bytes())

p=B/'ndu_root/reachable_policy_and_hard_drift_v1';m=declared(p)
for n in sorted(set(m['files'])|{'SOURCE_MANIFEST.json'}):add(p/n,'reachable_policy_and_hard_drift/'+n)
p=B/'ndu_theory/reachable_policy_and_hard_drift_peer_v1';declared(p)
group(p,'reachable_policy_and_hard_drift/peer','REVIEW_ZH.md READSET.json SOURCE_MANIFEST.json')
bundle(p.with_name(p.name+'_delivery')/'PEER_ORIGINALS.zip','reachable_policy_and_hard_drift/peer/PEER_ORIGINALS.zip')
p=B/'ndu_theory/reachable_policy_and_hard_drift_peer_delta_v1';declared(p)
bundle(p/'PEER_DELTA_ORIGINALS.zip','reachable_policy_and_hard_drift/peer_delta/PEER_DELTA_ORIGINALS.zip')
group(p,'reachable_policy_and_hard_drift/peer_delta','CLOSURE_ZH.md EXACT.patch READSET.json SOURCE_MANIFEST.json')
p=B/'ndu_theory/ndu_dynamic_share_gradient_v1r1';m=declared(p)
for n in m['active_sources']:add(p/n,'dynamic_gradient_math/source_package/'+n)
group(p,'dynamic_gradient_math/source_package','SOURCE_MANIFEST.json README_ZH.md THEORY_ZH.md IMPLEMENTATION_CONTRACT_ZH.md RUNTIME_SCOPE_ZH.md PHYSICS_SELF_REVIEW_ZH.md DOC_FEE_CORRECTION.patch PHYSICS_SCALE_EXACT.patch FRESH_PROFILE_INTERFACE.json')
d=p.with_name(p.name+'_delivery')
for n in ('SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip'):bundle(d/n,'dynamic_gradient_math/source/'+n)
group(d,'dynamic_gradient_math/source','HANDOFF.json FINAL_RUNTIME_COMPATIBILITY_ADDENDUM.json')
actual(B/'root_dynamic_gradient_math_source_review_v1','dynamic_gradient_math/root_review','MATH_ROOT_REVIEW.zip')
p=B/'repo_audit/ndu_root_exposure_successor_v1/source_package';declared(p);d=p.parent/'_delivery'
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):bundle(d/n,'root_exposure/source/'+n)
group(d,'root_exposure/source','HANDOFF.json ROOT_EXPOSURE_THEORY_ZH.md README_ROOT_EXPOSURE_ZH.md ROOT_EXPOSURE_RESOURCE_INCREMENT.json')
actual(B/'root_root_exposure_source_review_v1','root_exposure/root_review','ROOT_EXPOSURE_ROOT_REVIEW.zip')
p=B/'repo_audit/ndu_root_exposure_fresh_gradient_v1/source_package';declared(p);d=p.parent/'_delivery'
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):bundle(d/n,'fresh_gradient_blocked_source/source/'+n)
group(d,'fresh_gradient_blocked_source/source','HANDOFF.json FINAL_HANDOFF.json CROSSFILE_REVIEW_ZH.md')
group(p,'fresh_gradient_blocked_source/source','FRESH_GRADIENT_MATH_READSET.json SOURCE_MANIFEST.json')
p=B/'repo_audit/ndu_root_exposure_fresh_gradient_v1_findings'
bundle(p/'COMPLETE_FINDINGS.zip','fresh_gradient_blocked_source/findings/COMPLETE_FINDINGS.zip')
for f in sorted(p.iterdir()):
    if f.is_file() and f.suffix in ('.md','.json'):add(f,'fresh_gradient_blocked_source/findings/'+f.name)
p=B/'runtime_hia/ndu_shared_actor_training_peer_v1'
bundle(p.with_name(p.name+'_delivery')/'COMPLETE_PEER.zip','shared_actor_training/peer/COMPLETE_PEER.zip')
group(p,'shared_actor_training/peer','REVIEW_ZH.md')
actual(B/'root_shared_actor_training_execution_v1','shared_actor_training/source_install','SHARED_ACTOR_SOURCE_INSTALL.zip')
actual(B/'root_shared_actor_witness_execution_v1','shared_actor_training/witness_source','SHARED_ACTOR_WITNESS_INSTALL.zip')
for v in ('v1','v1r1'):
    p=B/('runtime_hia/copy15_deployment_closure_'+v);declared(p);d=p.with_name(p.name+'_delivery')
    for n in ('SOURCE_PACKAGE.zip','COMPLETE_DEPLOYMENT.zip'):bundle(d/n,'copy15/'+v+'/source/'+n)
    group(p,'copy15/'+v+'/source','README_ZH.md SOURCE_MANIFEST.json RESOURCE_CONTRACT.json')
    group(d,'copy15/'+v+'/source','HANDOFF.json')
    actual(B/('root_copy15_deployment_execution_'+v),'copy15/'+v+'/actual','COPY15_'+v+'_ACTUAL.zip')
group(B/'runtime_hia/copy15_deployment_closure_v1r1_delivery','copy15/v1r1/source','ACTIVE_SOURCE.delta.patch INSTALL_SOURCE.delta.patch')
actual(B/'root_copy15_canonical_git_v1','copy15/canonical_before','COPY15_CANONICAL_BEFORE.zip')
p=B/'runtime_hia/cloud_profiles_and_kaggle_readiness_followup_v1';declared(p,'FILE_MANIFEST.json')
bundle(p.with_name(p.name+'_delivery')/'COMPLETE_REVIEW.zip','cloud_resources/COMPLETE_REVIEW.zip')
group(p,'cloud_resources','README_ZH.md HTTP_FIELD_CHAIN_ZH.md COLAB_RESOURCE_MATRIX.json FILE_MANIFEST.json')
p=B/'runtime_hia/kaggle_readiness_http_projection_draft_v1';declared(p,'FILE_MANIFEST.json')
bundle(p.with_name(p.name+'_delivery')/'SOURCE_AND_TESTS.zip','cloud_resources/http_projection/SOURCE_AND_TESTS.zip')
group(p,'cloud_resources/http_projection','README_ZH.md HTTP_FIELD_PROJECTION.patch TEST_HTTP_PROJECTION.py')
actual(B/'root_kaggle_http_projection_test_v1','cloud_resources/http_projection/actual','HTTP_PROJECTION_ACTUAL.zip')
actual(B/'root_kaggle_quota_diagnostic_v1','cloud_resources/quota_actual','KAGGLE_QUOTA_ACTUAL.zip')
p=B/'root_dynamic_share_execution_v1/producer'
group(p,'dynamic_status_snapshot','STATUS06.original.json STATUS07.original.json STATUS08.original.json STATUS09.original.json STATUS10.original.json STATUS11.original.json LOGS04.original.json')
p=B/'root_dynamic_share_execution_v1/progress_observation'
actual(p,'dynamic_status_snapshot/progress_observation','DYNAMIC_READONLY_PROGRESS.zip')
group(p,'dynamic_status_snapshot/progress_observation','ROOT_READONLY_OBSERVATION.json')

plan=js(B/'runtime_hia/copy15_deployment_closure_v1/CANONICAL_CHANGE_PLAN.json');assert len(plan['actions'])==133
base={}
for cat in ('research','tools'):
    t=fetched(B/'root_copy15_canonical_git_v1'/(cat+'_TREE.original.json'));assert not t['truncated']
    base[cat]={cat+'/'+e['path']:e for e in t['tree']}
mod=fetched(R/'PARENT_TREE_2.original.json');assert not mod['truncated']
assert not any(e['path'] in ('forward_process_interface_20261229','continuation_actual_29c216_v55') for e in mod['tree'])
assert not any(e['path']=='AGENTS.md' for e in mod['tree'])
assert not any(e['path']=='AGENTS.md' for e in fetched(R/'PARENT_TREE_1.original.json')['tree'])
canonical=[]
for a in plan['actions']:
    path=a['path'];cat=path.split('/')[0]
    if cat in base:
        assert path not in base[cat]
        for par in Path(path).parents:
            if str(par) in base[cat]:assert base[cat][str(par)]['type']=='tree'
    else:assert path.startswith('experiments/multimodal_output_portfolio/forward_process_interface_20261229/')
    src=B/'runtime_hia/copy15_deployment_closure_v1r1/source_repo'/path;raw=src.read_bytes()
    assert pin(raw)=={k:a[k] for k in ('bytes','sha256')} and git(raw)==a['git_blob_sha1']
    target=R/'canonical_candidate'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    e={'path':path,'local_path':str(target),'mode':'100644','type':'blob',**pin(raw),'git_blob_sha1':git(raw),'existing_blob':git(raw),'operation':'create-only-original-restore'}
    entries.append(e);canonical.append({k:e[k] for k in ('path','bytes','sha256','git_blob_sha1','operation')})
assert sum(x['bytes'] for x in canonical)==941171
write(R/'CANONICAL_SOURCE_PLAN.json',{'schema':'copy15.cp47.exact-canonical-additions.v1','parent':PARENT,'overwrites':0,'original_files':133,'entries':canonical,'import_actual':js(B/'root_copy15_deployment_execution_v1r1/import/ROOT_COMPLETE_IMPORT_ADMISSION.json')})
add(R/'CANONICAL_SOURCE_PLAN.json','copy15/CANONICAL_SOURCE_PLAN.json')
group(B/'root_publication_v54_checkpoint46','publication/parent_checkpoint46','ROOT_PUBLICATION_COMPLETE.json COMMIT_CREATE.original.json COMMIT_READBACK.original.json REF_AFTER.original.json')
group(R,'publication','REF_BEFORE.original.json PARENT_COMMIT.original.json');add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ROOT_DELIVERABLES_METADATA_ADMISSION.json',{'schema':'ndu.cp47.complete-source-and-originals-metadata.v1','manifests':manifests,'archive_count':len(archives),'fresh89d4_runtime_admitted':False,'known_fresh_source_blockers':['FG-B01','FG-B02']})
add(R/'ROOT_DELIVERABLES_METADATA_ADMISSION.json','publication/ROOT_DELIVERABLES_METADATA_ADMISSION.json')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu.cp47.complete-archive-coverage.v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu.cp47.additive-checkpoint-and-canonical-plan.v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'root_is_only_ref_writer':True,'canonical_additions':133,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'whole_archives':len(archives),'source_manifests':len(manifests),'unique_blobs':len({e['git_blob_sha1'] for e in entries}),'canonical_originals':133},sort_keys=True))

