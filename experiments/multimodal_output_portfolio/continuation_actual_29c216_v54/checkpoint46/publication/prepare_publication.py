"""Append complete reviewed originals and explicitly scoped source-only research."""
from pathlib import Path
import gzip,hashlib,io,json,zipfile
R=Path(__file__).resolve().parent;B=R.parent;C=R/'candidate';C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint46/'
PARENT='8869add849d62180d1c0808f25a74a006f24ede3';TREE='5467508145494937e0d656123dee7f31c7b34dab'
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

check=js(R/'ROOT_DELIVERABLES_METADATA_ADMISSION.json');assert len(check['whole_archives'])==11 and len(check['source_packages'])==3

def package(src,dst):
    mf=js(src/'SOURCE_MANIFEST.json')
    for n in sorted(set(mf['files'])|{'SOURCE_MANIFEST.json'}):add(src/n,dst+'/source_package/'+n)

p=B/'ndu_theory/ndu_joint_gradient_validation_v1/source_package';d=B/'ndu_theory/ndu_joint_gradient_validation_v1_delivery'
package(p,'joint_gradient_validation')
for n in ('SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip'):bundle(d/n,'joint_gradient_validation/source/'+n)
group(d,'joint_gradient_validation/source','HANDOFF.json FREEZE_CHECKS.json NORMAL_PRODUCER.template.json NORMAL_SAVED.template.json')
p=B/'runtime_hia/ndu_joint_gradient_validation_peer_v1';d=B/'runtime_hia/ndu_joint_gradient_validation_peer_v1_delivery'
bundle(d/'COMPLETE_REVIEW.zip','joint_gradient_validation/peer/COMPLETE_REVIEW.zip')
group(p,'joint_gradient_validation/peer','REVIEW_ZH.md FINDINGS.json STATIC_RESULT.json')
add(d/'HANDOFF.json','joint_gradient_validation/peer/HANDOFF.json')
actual(B/'root_joint_gradient_validation_execution_v1','joint_gradient_validation/actual','JOINT_GRADIENT_VALIDATION_ACTUAL_ORIGINALS.zip')

p=B/'repo_audit/ndu_shared_actor_witness_path_v1';d=p/'_delivery'
package(p,'shared_actor_witness')
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):bundle(d/n,'shared_actor_witness/source/'+n)
group(d,'shared_actor_witness/source','HANDOFF.json FROZEN_BYTE_VERIFICATION.json')
p=B/'ndu_theory/ndu_shared_actor_witness_path_peer_v1';d=p.with_name(p.name+'_delivery')
bundle(d/'COMPLETE_PEER.zip','shared_actor_witness/peer/COMPLETE_PEER.zip')
group(p,'shared_actor_witness/peer','REVIEW_ZH.md SOURCE_MANIFEST.json READSET.json')
add(d/'HANDOFF.json','shared_actor_witness/peer/HANDOFF.json')
actual(B/'root_shared_actor_witness_execution_v1','shared_actor_witness/root_source_review','SHARED_ACTOR_WITNESS_ROOT_REVIEW.zip')

p=B/'repo_audit/ndu_shared_actor_training_v1';d=p/'_delivery'
package(p,'shared_actor_training')
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):bundle(d/n,'shared_actor_training/source/'+n)
group(d,'shared_actor_training/source','HANDOFF.json NORMAL_INSTALL_REQUEST.json TRAIN_NORMAL.pending.json SAVED_NORMAL.pending.json')

p=B/'runtime_hia/main_2d7c_to_025e_incremental_audit_v1';d=p.with_name(p.name+'_delivery')
bundle(d/'COMPLETE_AUDIT.zip','repository_audit/COMPLETE_AUDIT.zip')
group(p,'repository_audit','REVIEW_ZH.md FINDINGS.json FULL_TREE_SUMMARY.json READ_SCOPE.json SAVED_RELATIONS.json CURRENT_VS_COPY_ACTUAL_CLOSURE.json FINAL_VERIFICATION.json')
group(d,'repository_audit','HANDOFF.json ZIP_INDEX.json')

p=B/'root_dynamic_share_execution_v1/producer'
group(p,'dynamic_status_snapshot','STATUS04.original.json STATUS05.original.json LOGS03.original.json')
group(B/'root_publication_v54_checkpoint45','publication/parent_checkpoint45','ROOT_PUBLICATION_COMPLETE.json COMMIT_CREATE.original.json COMMIT_READBACK.original.json REF_AFTER.original.json')
group(R,'publication','VERIFY_DELIVERABLES.py ROOT_DELIVERABLES_METADATA_ADMISSION.json REF_BEFORE.original.json PARENT_COMMIT.original.json')
for p in sorted((R/'provenance').iterdir()):add(p,'publication/provenance/'+p.name)
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu-cp46-complete-archive-coverage-v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu-cp46-append-only-upload-plan-v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'root_is_only_ref_writer':True,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'whole_archives':len(archives),'unique_blobs':len({e['git_blob_sha1'] for e in entries})},ensure_ascii=False))
