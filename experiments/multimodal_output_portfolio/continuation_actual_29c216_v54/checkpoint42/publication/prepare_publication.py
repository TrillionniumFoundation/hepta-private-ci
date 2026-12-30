"""Append-only CP42 source/review/preparation-evidence publication."""
from pathlib import Path
import hashlib, io, json, zipfile
R=Path(__file__).resolve().parent;B=R.parent;C=R/'candidate';C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint42/'
PARENT='b1b22404b18452188780234fd054a03e0d92be77';TREE='f13dbeff2255e97a3bef6943221dd999caf39790'
entries=[];archives=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def write(p,obj):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def add(src,dst,receipt=None):
    raw=src.read_bytes();existing=None
    if receipt:
        original=receipt if isinstance(receipt,dict) else js(receipt)
        if set(original)=={'item','response'}:
            item=original['item'];assert {k:item[k] for k in ('bytes','sha256')}==pin(raw)
            assert item['git_blob_sha1']==git(raw);original=original['response']
        if 'response' in original:original=original['response']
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


add_tree(B/'ndu_root/finite_state_ndu_qvi_v1','theory/finite_state_qvi/root')
d=B/'ndu_theory/finite_state_ndu_qvi_peer_v1_delivery';idx=d/'immutable/INDEX.json'
mapped([(x['name'],Path(x['local_path']),d/'immutable'/f'{i:02d}.original.json') for i,x in enumerate(js(idx)['files'])],'theory/finite_state_qvi/peer',idx)
add_tree(B/'ndu_root/output_portfolio_control_semantics_v1','theory/portfolio_control/root')
d=B/'runtime_hia/output_portfolio_control_semantics_peer_v1_delivery';idx=d/'IMMUTABLE_BLOBS.original.json'
for x in js(idx)['records']:add(Path(x['path']),'theory/portfolio_control/peer/'+Path(x['path']).name,x)
add(idx,'theory/portfolio_control/peer/IMMUTABLE_BLOBS.original.json')
for n in ('DYNAMIC_SHARE_EXPERIMENT_CONTRACT.json','SOURCE_READSET.json'):
    add(B/'runtime_hia/output_portfolio_control_semantics_peer_v1'/n,'theory/portfolio_control/peer/'+n)

d=B/'ndu_theory/finite_state_ndu_policy_verification_v1_delivery';idx=d/'immutable/INDEX.json'
mapped([(x['name'],Path(x['path']),d/'immutable'/f'{i:02d}.original.json') for i,x in enumerate(js(idx)['files'])],'theory/policy_verification/author',idx)
d=B/'repo_audit/finite_state_ndu_policy_verification_peer_v1_delivery';idx=d/'IMMUTABLE_BLOBS.json'
mapped([(x['name'],Path(x['path']),Path(x['receipt'])) for x in js(idx)['files']],'theory/policy_verification/peer',idx)
add_tree(B/'ndu_root/finite_state_ndu_policy_verification_review_v1','theory/policy_verification/root')

d=B/'repo_audit/dual_volume_legacy_copy_recovery_v1/delivery';idx=d/'IMMUTABLE_BLOBS.json'
mapped([(x['name'],Path(x['path']),d/x['response_file']) for x in js(idx)['objects']],'recovery/source',idx)
add_tree(B/'ndu_root/legacy_copy_recovery_source_review_v1','recovery/root_review')
add(pack(B/'root_legacy58_recovery_execution_v1','RECOVERY_COMPLETE_EXECUTION_ORIGINALS.zip'),'recovery/actual/COMPLETE_EXECUTION_ORIGINALS.zip')
add(B/'root_legacy58_recovery_execution_v1/ROOT_COMPLETE_RECOVERY_ADMISSION.json','recovery/actual/ROOT_COMPLETE_RECOVERY_ADMISSION.json')

d=B/'runtime_hia/four_modal_joint_home_volume_source_v1_delivery';idx=d/'IMMUTABLE_BLOBS.json'
mapped([(x['name'],Path(x['path']),Path(x['receipt_path'])) for x in js(idx)['files']],'home_volume/source',idx)
add_tree(B/'ndu_root/home_volume_source_review_v1','home_volume/root_review')
add(pack(B/'root_home_volume_execution_v1','HOME_COMPLETE_EXECUTION_ORIGINALS.zip'),'home_volume/actual/COMPLETE_EXECUTION_ORIGINALS.zip')
for sub,name in [('source_install','ROOT_COMPLETE_INSTALL_ADMISSION.json'),('private_copy','ROOT_COMPLETE_COPY_ADMISSION.json'),('current_observer','ROOT_COMPLETE_FAILURE_ADMISSION.json')]:
    add(B/'root_home_volume_execution_v1'/sub/name,'home_volume/actual/'+sub+'/'+name)

d=B/'runtime_hia/continuous_output_control_finite_colab_v1r1_delivery';idx=d/'IMMUTABLE_BLOBS.json'
mapped([(x['name'],Path(x['path']),d/x['original_tool_receipt']) for x in js(idx)['entries']],'continuous36/source',idx)
add_tree(B/'ndu_root/continuous36_account_successor_review_v1','continuous36/root_review')
add(pack(B/'root_continuous36_execution_v1','CONTINUOUS36_PRIOR_FAILURE_ORIGINALS.zip'),'continuous36/prior/COMPLETE_EXECUTION_ORIGINALS.zip')
add(pack(B/'root_continuous36_execution_v1r1','CONTINUOUS36_COMPLETE_EXECUTION_ORIGINALS.zip'),'continuous36/actual/COMPLETE_EXECUTION_ORIGINALS.zip')
for sub,name in [('source_install','ROOT_COMPLETE_INSTALL_ADMISSION.json'),('private_metadata','ROOT_COMPLETE_PRIVATE_ADMISSION.json'),('plan','ROOT_COMPLETE_PLAN_ADMISSION.json'),('execute','ROOT_COMPLETE_EXECUTE_ADMISSION.json'),('collect','ROOT_COMPLETE_COLLECTION_ADMISSION.json'),('saved_reader','ROOT_COMPLETE_SAVED_ADMISSION.json')]:
    add(B/'root_continuous36_execution_v1r1'/sub/name,'continuous36/actual/'+sub+'/'+name)
for n in ('ROOT_PUBLICATION_COMPLETE.json','COMMIT_CREATE.original.json','TREE_CREATE.original.json','REF_AFTER.original.json'):
    add(B/'root_publication_v54_checkpoint41'/n,'publication/parent_checkpoint41/'+n)
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu-cp42-complete-archive-coverage-v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu-cp42-append-only-upload-plan-v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'root_is_only_ref_writer':True,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'reuse':sum(e['existing_blob'] is not None for e in entries),'whole_archives':len(archives)},ensure_ascii=False))
