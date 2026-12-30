"""Append-only CP41 source/review/preparation-evidence publication."""
from pathlib import Path
import hashlib, io, json, zipfile
R=Path(__file__).resolve().parent;B=R.parent;C=R/'candidate';C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint41/'
PARENT='236aba9a77daec1f482d33f895bc70ff8c3b47c0';TREE='a2c18a847118d59ab201fd21c7dc81fe10a1372e'
entries=[];archives=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def write(p,obj):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def add(src,dst,receipt=None):
    raw=src.read_bytes();existing=None
    if receipt:
        original=js(receipt)
        if set(original)=={'item','response'}:
            item=original['item'];assert {k:item[k] for k in ('bytes','sha256')}==pin(raw)
            assert item['git_blob_sha1']==git(raw);original=original['response']
        assert not original.get('isError',False)
        existing=original['structuredContent']['sha'];assert existing==git(raw)
    target=C/dst;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    entries.append({'path':PREFIX+dst,'local_path':str(target),'mode':'100644','type':'blob',
                    **pin(raw),'git_blob_sha1':git(raw),'existing_blob':existing})
    if src.suffix=='.zip':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist();assert len(names)==len(set(names)) and z.testzip() is None
            members={n:pin(z.read(n)) for n in names}
        archives.append({'path':dst,**pin(raw),'members':members,'member_count':len(names)})
def add_tree(src,label):
    for p in sorted(src.rglob('*')):
        if p.is_file():assert not p.is_symlink();add(p,label+'/'+p.relative_to(src).as_posix())
def pack(src,name):
    target=R/name;buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(src.rglob('*')):
            if p.is_file():
                assert not p.is_symlink()
                n=p.relative_to(src).as_posix();i=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0))
                i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100444<<16;z.writestr(i,p.read_bytes())
    target.write_bytes(buf.getvalue());return target
def mapped(rows,label,index):
    for name,source,receipt in rows:
        add(source,label+'/'+name,receipt);add(receipt,label+'/immutable/'+receipt.name)
    add(index,label+'/immutable/INDEX.json')

d=B/'ndu_theory/current_main_ndu_semantic_integration_v1_delivery';idx=d/'immutable/INDEX.json'
mapped([(x['file'],d/x['file'],d/'immutable'/x['receipt']) for x in js(idx)['objects']], 'main_integration',idx)
for n in ('PROPOSED_INTERFACE.json','READSET.json','METADATA_CHECKS.json'):
    add(d/n,'main_integration/'+n)
add_tree(B/'ndu_root/current_main_semantic_publication_review_v1','main_integration/root_review')

d=B/'ndu_theory/four_modal_second_reader_source_peer_v1_delivery';idx=d/'immutable/INDEX.json'
mapped([(x['name'],Path(x['path']),d/'immutable'/x['receipt_name']) for x in js(idx)['artifacts']], 'second_reader/independent_peer',idx)
peer=B/'ndu_theory/four_modal_second_reader_source_peer_v1/corrected_originals'
for n in ('exact_relations.py','bound_audit.py','selected_originals.py','original_joins.py','test_exact_relations.py'):
    src=B/'ndu_root/four_modal_second_reader_v1'/n;assert src.read_bytes()==(peer/n).read_bytes()
    add(src,'second_reader/core/'+n)
for n in ('CORE_READSET_01.json','CORE_READSET_02.json'):
    add(B/'ndu_root/four_modal_second_reader_v1'/n,'second_reader/core/'+n)

d=B/'runtime_hia/four_modal_joint_dual_volume_source_v1_delivery';idx=d/'IMMUTABLE_BLOBS.json'
mapped([(x['name'],Path(x['path']),d/x['response_file']) for x in js(idx)['objects']], 'dual_volume/source',idx)
for n in ('STORAGE_OBSERVATION_CORRIGENDUM_ZH.md','STORAGE_OBSERVATION_CORRIGENDUM.json'):
    add(B/'runtime_hia/four_modal_joint_dual_volume_source_v1'/n,'dual_volume/source/'+n)
add_tree(B/'ndu_root/dual_volume_source_review_v1','dual_volume/root_review')
add(pack(B/'root_dual_volume_execution_v1','DUAL_COMPLETE_EXECUTION_ORIGINALS.zip'),'dual_volume/actual/COMPLETE_EXECUTION_ORIGINALS.zip')
for sub,name in (('staging_install','ROOT_COMPLETE_INSTALL_ADMISSION.json'),
                 ('legacy_copy_actual_v1','ROOT_COMPLETE_FAILURE_ADMISSION.json'),
                 ('current_observer_actual_v1','ROOT_COMPLETE_FAILURE_ADMISSION.json')):
    add(B/'root_dual_volume_execution_v1'/sub/name,'dual_volume/actual/'+sub+'/'+name)

d=B/'repo_audit/exact_joint_law_hia_task_owned_v1_delivery';idx=d/'IMMUTABLE_BLOBS.json'
mapped([(Path(x['path']).name,Path(x['path']),Path(x['receipt_path'])) for x in js(idx)['files']], 'hia_task_owned/source',idx)
add_tree(B/'ndu_root/hia_task_owned_source_peer_v1','hia_task_owned/root_review')
add(pack(B/'root_hia_task_owned_execution_v1','HIA_COMPLETE_EXECUTION_ORIGINALS.zip'),'hia_task_owned/actual/COMPLETE_EXECUTION_ORIGINALS.zip')
add(B/'root_hia_task_owned_execution_v1/staging_install/STAGE00_ROOT_FAILURE_ADMISSION.json',
    'hia_task_owned/actual/STAGE00_ROOT_FAILURE_ADMISSION.json')

for n in ('ROOT_PUBLICATION_COMPLETE.json','COMMIT_CREATE.original.json','TREE_CREATE.original.json','REF_AFTER.original.json'):
    add(B/'root_publication_v54_checkpoint40'/n,'publication/parent_checkpoint40/'+n)
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu-cp41-complete-archive-coverage-v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu-cp41-append-only-upload-plan-v1',
 'repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216',
 'parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'root_is_only_ref_writer':True,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),
 'reuse':sum(e['existing_blob'] is not None for e in entries),'whole_archives':len(archives)},ensure_ascii=False))
