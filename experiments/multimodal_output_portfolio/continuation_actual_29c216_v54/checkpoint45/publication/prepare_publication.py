"""Append complete reviewed originals and explicitly scoped source-only research."""
from pathlib import Path
import gzip,hashlib,io,json,zipfile
R=Path(__file__).resolve().parent;B=R.parent;C=R/'candidate';C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint45/'
PARENT='787f22201599a0a4d303c74bafb725e54762a7f0';TREE='7f738b808d331e4d48a53e6ad400fbde66730cc1'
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

check=js(R/'ROOT_DELIVERABLES_METADATA_ADMISSION.json')
assert len(check['source_packages'])==3 and len(check['whole_archives'])==8 and check['implicit_actual']['continuous_values_precision_passed']==10

d=B/'ndu_theory/finite_state_implicit_desktop_fallback_v1_delivery'
for n in ('SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip'):bundle(d/n,'implicit_desktop/source/'+n)
group(d,'implicit_desktop/source','SOURCE_MANIFEST.json HANDOFF.json FREEZE_CHECKS.json PARENT_DELTA_COMPLETE.json NORMAL_INSTALL.json NORMAL_PRODUCER.template.json NORMAL_SAVED.template.json')
bundle(pack(d/'comparison_adapter','IMPLICIT_COMPARISON_ADAPTER.zip'),'implicit_desktop/comparison_adapter/ORIGINALS.zip')
d=B/'runtime_hia/finite_state_implicit_desktop_fallback_peer_v1_delivery'
bundle(d/'COMPLETE_REVIEW.zip','implicit_desktop/peer/COMPLETE_REVIEW.zip');add(d/'HANDOFF.json','implicit_desktop/peer/HANDOFF.json')
group(B/'runtime_hia/finite_state_implicit_desktop_fallback_peer_v1','implicit_desktop/peer','REVIEW_ZH.md FINDINGS.json SOURCE_METADATA_CHECKS.json')
actual(B/'root_implicit_desktop_execution_v1','implicit_desktop/actual','IMPLICIT_DESKTOP_ACTUAL_ORIGINALS.zip')

assert (R/'DYNAMIC_PREPARATION_AND_LAUNCH_ORIGINALS.zip').is_file()
bundle(R/'DYNAMIC_PREPARATION_AND_LAUNCH_ORIGINALS.zip','dynamic/actual_launch_snapshot/COMPLETE_ORIGINALS.zip')
for p in sorted((B/'root_dynamic_share_execution_v1').rglob('*ADMISSION.json')):add(p,'dynamic/actual_launch_snapshot/'+p.relative_to(B/'root_dynamic_share_execution_v1').as_posix())
add(B/'root_dynamic_share_execution_v1/producer/STATUS03.original.json','dynamic/actual_launch_snapshot/producer/STATUS03.original.json')
p=B/'runtime_hia/dynamic_share_launch_review_map_v1'
bundle(p/'MAP_ONLY.zip','dynamic/launch_map/MAP_ONLY.zip')
group(p,'dynamic/launch_map','HANDOFF.json README_ZH.md REVIEW_MAP.json FINAL_VERIFICATION.json')
for n in ('ACTUAL_ORIGINALS.zip','ACTUAL_SAVED_REVIEW_RECORDS.zip'):
    bundle(p/'recovery'/n,'dynamic/launch_map/historical_recovery/'+n)

p=B/'ndu_theory/ndu_joint_encoder_actor_gradient_v1';d=B/'ndu_theory/ndu_joint_encoder_actor_gradient_v1_delivery'
for n in ('SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip'):bundle(d/n,'theory/joint_gradient/'+n)
group(p,'theory/joint_gradient','THEORY_ZH.md IMPLEMENTATION_CONTRACT_ZH.md SOURCE_MANIFEST.json FUTURE_EXPERIMENT_CONTRACT.json AUTHOR_SELF_REVIEW_ZH.md')
add(d/'HANDOFF.json','theory/joint_gradient/HANDOFF.json')
p=B/'runtime_hia/ndu_joint_encoder_actor_gradient_peer_v1';d=B/'runtime_hia/ndu_joint_encoder_actor_gradient_peer_v1_delivery'
bundle(d/'COMPLETE_REVIEW.zip','theory/joint_gradient/peer/COMPLETE_REVIEW.zip')
group(p,'theory/joint_gradient/peer','REVIEW_ZH.md FINDINGS.json LOCATION_ERRATUM_ZH.md LAUNCH_BOUNDARY.json')
add(d/'HANDOFF.json','theory/joint_gradient/peer/HANDOFF.json')

p=B/'repo_audit/ndu_shared_actor_improvement_v1';d=p/'_delivery'
bundle(d/'SOURCE_ORIGINALS.zip','theory/shared_actor/SOURCE_ORIGINALS.zip')
group(p,'theory/shared_actor','SOURCE_MANIFEST.json THEORY_ZH.md EXPERIMENT_PROTOCOL_ZH.md GATE_INPUT_ZH.md PROVED_CONSTANTS.json STATIC_REVIEW.json')
add(p/'source/VERIFY_ACTOR_INTERVALS.py','theory/shared_actor/source/VERIFY_ACTOR_INTERVALS.py')
add(d/'HANDOFF.json','theory/shared_actor/HANDOFF.json')

p=B/'ndu_root/physical_clock_consistency_v1'
bundle(pack(p,'PHYSICAL_CLOCK_ROOT_ORIGINALS.zip'),'theory/physical_clock/ROOT_ORIGINALS.zip')
group(p,'theory/physical_clock','THEORY_ZH.md SOURCE_READSET.json SOURCE_MANIFEST.json')

p=B/'ndu_root/physical_clock_consistency_v2'
bundle(pack(p,'PHYSICAL_CLOCK_V2_ORIGINALS.zip'),'theory/physical_clock/v2/ROOT_ORIGINALS.zip')
group(p,'theory/physical_clock/v2','THEORY_ZH.md SOURCE_MANIFEST.json CHANGELOG.json')
p=B/'ndu_theory/physical_clock_consistency_peer_v1';d=B/'ndu_theory/physical_clock_consistency_peer_v1_delivery'
bundle(d/'COMPLETE_PEER.zip','theory/physical_clock/peer/COMPLETE_PEER.zip')
group(p,'theory/physical_clock/peer','REVIEW_ZH.md SOURCE_MANIFEST.json READSET.json')
add(d/'HANDOFF.json','theory/physical_clock/peer/HANDOFF.json')

p=B/'runtime_hia/euler_implicit_comparison_execution_v1';d=B/'runtime_hia/euler_implicit_comparison_execution_v1_delivery'
bundle(d/'SOURCE_ORIGINALS.zip','comparison/source/SOURCE_ORIGINALS.zip')
bundle(d/'COMPLETE_DELIVERY.zip','comparison/source/COMPLETE_DELIVERY.zip')
group(d,'comparison/source','HANDOFF.json ROOT_COMPARISON_GATE.template.json NORMAL.template.json LOCAL_COMMAND.template.json')
group(p,'comparison/actual','ROOT_COMPARISON_GATE.actual.json NORMAL.actual.json')
bundle(pack(p/'actual_once_v1','COMPARISON_ACTUAL_ORIGINALS.zip'),'comparison/actual/COMPLETE_ORIGINALS.zip')
actual(B/'root_euler_implicit_comparison_execution_v1','comparison/actual_review','COMPARISON_ROOT_REVIEW_ORIGINALS.zip')
group(B/'root_euler_implicit_comparison_execution_v1','comparison/actual_review','SAVED_COMPARISON_DATA.csv Euler_Implicit_Saved_Comparison.png Euler_Implicit_Saved_Comparison.svg FIGURE_MANIFEST.json')

p=B/'runtime_hia/main_9733_to_2d7c_incremental_audit_v1';d=B/'runtime_hia/main_9733_to_2d7c_incremental_audit_v1_delivery'
bundle(d/'COMPLETE_AUDIT.zip','repository_audit/COMPLETE_AUDIT.zip')
group(p,'repository_audit','REVIEW_ZH.md FINDINGS.json SEMANTIC_READSET.json SAVED_OBSERVATION_VERIFICATION.json')
group(d,'repository_audit','HANDOFF.json WHOLE_ZIP_VERIFICATION.json')

group(B/'root_publication_v54_checkpoint44','publication/parent_checkpoint44','ROOT_PUBLICATION_COMPLETE.json COMMIT_CREATE.original.json TREE_CREATE.original.json REF_AFTER.original.json')
group(R,'publication','VERIFY_FROZEN_DELIVERABLES.py ROOT_DELIVERABLES_METADATA_ADMISSION.json REF_BEFORE.original.json MAIN_REF_BEFORE.original.json PARENT_COMMIT.original.json MAIN_INCREMENTAL_COMPARE.original.json')
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu-cp45-complete-archive-coverage-v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu-cp45-append-only-upload-plan-v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'root_is_only_ref_writer':True,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'whole_archives':len(archives)},ensure_ascii=False))
