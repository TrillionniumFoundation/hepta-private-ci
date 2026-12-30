"""CP43: append complete new actual evidence, peer-reviewed theory and draft source."""
from pathlib import Path
import hashlib,io,json,zipfile
R=Path(__file__).resolve().parent;B=R.parent;C=R/'candidate';C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint43/'
PARENT='43a3562d5677f6aae47f805bc3c9e6408de22130';TREE='19c1f2c6f505b59f14cb98320372572e7de34888'
entries=[];archives=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def write(p,obj):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def add(src,dst,receipt=None):
    raw=src.read_bytes();existing=None
    if receipt is not None:
        original=receipt if isinstance(receipt,dict) else js(receipt)
        if 'response' in original:original=original['response']
        assert not original.get('isError',False)
        existing=original['structuredContent']['sha'];assert existing==git(raw)
    target=C/dst;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    entries.append({'path':PREFIX+dst,'local_path':str(target),'mode':'100644','type':'blob',**pin(raw),'git_blob_sha1':git(raw),'existing_blob':existing})
    if src.suffix=='.zip':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            ns=z.namelist();assert len(ns)==len(set(ns)) and z.testzip() is None
            members={n:pin(z.read(n)) for n in ns}
        archives.append({'path':dst,**pin(raw),'members':members,'member_count':len(ns)})
def pack(src,name):
    target=R/name;buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(src.rglob('*')):
            if p.is_file():
                assert not p.is_symlink();n=p.relative_to(src).as_posix();i=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100444<<16;z.writestr(i,p.read_bytes())
    target.write_bytes(buf.getvalue());return target

assert js(R/'ROOT_PEER_ADMISSIONS_COMPLETE.json')['candidate_or_core_imports']==0
d=B/'ndu_theory/finite_state_policy_verification_experiment_v1_delivery';idx=d/'immutable/INDEX.json'
for row in js(idx)['files']:
    src=d/row['name']
    if not src.exists():src=B/'ndu_theory/finite_state_policy_verification_experiment_v1/source_package'/row['name']
    assert pin(src.read_bytes())=={k:row[k] for k in ('bytes','sha256')}
    receipt=d/row['receipt'];add(src,'policy8/source/'+row['name'],receipt);add(receipt,'policy8/source/immutable/'+receipt.name)
add(idx,'policy8/source/immutable/INDEX.json')
p=B/'root_policy8_execution_v1'
assert js(p/'saved_reader/ROOT_COMPLETE_SAVED_ADMISSION.json')['passed'] is True
add(pack(p,'POLICY8_COMPLETE_EXECUTION_ORIGINALS.zip'),'policy8/actual/COMPLETE_EXECUTION_ORIGINALS.zip')
for q in sorted(p.rglob('*ADMISSION.json')):
    add(q,'policy8/actual/'+q.relative_to(p).as_posix())

p=B/'ndu_root/context_conditioning_and_training_v1'
add(pack(p,'CONTEXT_THEORY_ROOT_ORIGINALS.zip'),'theory/context/root/COMPLETE_ORIGINALS.zip')
for n in ('THEORY_ZH.md','ROOT_PEER_ADMISSION.json','MAIN_RESULT_READONLY_ANALYSIS.json','SOURCE_READSET.json'):
    add(p/n,'theory/context/root/'+n)
d=B/'ndu_theory/context_conditioning_and_training_peer_v1_delivery';idx=d/'IMMUTABLE_RECEIPTS.json'
for row in js(idx):
    n=row['file']['name'];src=d/n
    if not src.exists():src=B/'ndu_theory/context_conditioning_and_training_peer_v1'/n
    assert pin(src.read_bytes())=={k:row['file'][k] for k in ('bytes','sha256')}
    add(src,'theory/context/peer/'+n,row)
add(idx,'theory/context/peer/IMMUTABLE_RECEIPTS.json')

p=B/'ndu_root/dynamic_share_forward_v1'
add(pack(p,'DYNAMIC_CORE_DRAFT_ORIGINALS.zip'),'dynamic/core_draft/COMPLETE_ORIGINALS.zip')
for n in ('DRAFT_STATUS.json','ROOT_CORE_PEER_ADMISSION.json','ROUNDING_ARGUMENT_ZH.md','RECORDING_CONTROL_CHANGE_ZH.md'):
    add(p/n,'dynamic/core_draft/'+n)
for q in sorted([*p.glob('source/*.py'),*p.glob('saved/*.py')]):add(q,'dynamic/core_draft/'+q.relative_to(p).as_posix())
p=B/'ndu_theory/dynamic_share_forward_source_peer_v1';d=B/'ndu_theory/dynamic_share_forward_source_peer_v1_delivery'
for n in ('REVIEW_ZH.md','SOURCE_MANIFEST.json','STATUS.json'):add(p/n,'dynamic/peer/'+n)
for n in ('SOURCE_ORIGINALS.zip','HANDOFF.json'):add(d/n,'dynamic/peer/'+n)

p=B/'root_resource_snapshot_after_cp42_v1'
add(pack(p,'RESOURCE_OBSERVATION_COMPLETE_ORIGINALS.zip'),'resources/COMPLETE_ORIGINALS.zip')
add(p/'ROOT_COMPLETE_OBSERVATION.json','resources/ROOT_COMPLETE_OBSERVATION.json')
for n in ('ROOT_PUBLICATION_COMPLETE.json','COMMIT_CREATE.original.json','TREE_CREATE.original.json','REF_AFTER.original.json'):
    add(B/'root_publication_v54_checkpoint42'/n,'publication/parent_checkpoint42/'+n)
for n in ('VERIFY_PEER_ADMISSIONS.py','VERIFY_PEER_ADMISSIONS_EXEC00.original.json','ROOT_PEER_ADMISSIONS_COMPLETE.json','REF_BEFORE.original.json'):
    add(R/n,'publication/'+n)
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu-cp43-complete-archive-coverage-v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu-cp43-append-only-upload-plan-v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'root_is_only_ref_writer':True,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'reuse':sum(e['existing_blob'] is not None for e in entries),'whole_archives':len(archives)},ensure_ascii=False))
