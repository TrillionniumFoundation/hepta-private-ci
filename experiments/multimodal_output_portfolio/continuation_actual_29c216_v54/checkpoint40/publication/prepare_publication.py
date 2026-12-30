"""Append-only publication of completed, independently reviewed mathematical/source work."""
from pathlib import Path
import hashlib, io, json, zipfile

R=Path(__file__).resolve().parent
B=R.parent
C=R/'candidate'
C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint40/'
PARENT='37d9bf118cecd9bf0a81ec1445297c4db45d148e'
TREE='6ca66e46fc6cb673a897dc85f51bbfbc87cede53'
entries=[]
archives=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def write(p,obj):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def add(src,dst,receipt=None):
    raw=src.read_bytes();existing=None
    if receipt is not None:
        original=js(receipt)
        assert original.get('isError',False) is False
        existing=original['structuredContent']['sha']
        assert existing==git(raw)
    target=C/dst;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    entries.append({'path':PREFIX+dst,'local_path':str(target),'mode':'100644','type':'blob',
                    **pin(raw),'git_blob_sha1':git(raw),'existing_blob':existing})
    if src.suffix=='.zip':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist();assert len(names)==len(set(names)) and z.testzip() is None
            members={n:pin(z.read(n)) for n in names}
        archives.append({'path':dst,**pin(raw),'members':members,'member_count':len(names)})
def add_tree(src,label):
    for f in sorted(src.rglob('*')):
        if f.is_file():
            assert not f.is_symlink();add(f,label+'/'+f.relative_to(src).as_posix())
def immutable(d,label,mapping):
    for name,source,receipt in mapping:
        add(source,label+'/'+name,receipt)
        add(receipt,label+'/immutable/'+receipt.name)
    add(d/'immutable/INDEX.json',label+'/immutable/INDEX.json')

d=B/'ndu_theory/continuous_output_control_limit_v1_delivery'
rows=js(d/'immutable/INDEX.json')['blobs']
immutable(d,'continuous_control',[(Path(x['path']).name,Path(x['path']),Path(x['receipt'])) for x in rows])
s=B/'ndu_theory/continuous_output_control_limit_v1'
for n in ('README_ZH.md','CONDITIONS_AND_COUNTEREXAMPLES_ZH.md','FUTURE_EXPERIMENT_CONTRACT.json',
          'REFERENCES_ZH.md','WEB_REFERENCE_METADATA.json','SELF_AUDIT_ZH.md'):
    add(s/n,'continuous_control/'+n)
add_tree(B/'ndu_root/continuous_control_peer_v1','continuous_control/root_peer')
assert pin((s/'THEORY_ZH.md').read_bytes())=={'bytes':27833,'sha256':'9ea39f6d2349cd90b5f4d46c663c2d08d88e0ffcfd12635ce731e39b714aa7a6'}

add_tree(B/'ndu_root/encoder_control_abstraction_v1','encoder_control/source')
add_tree(B/'ndu_root/encoder_control_abstraction_v1_delivery','encoder_control/delivery')
d=B/'ndu_theory/encoder_control_abstraction_peer_v1_delivery'
rows=js(d/'immutable/INDEX.json')['blobs']
immutable(d,'encoder_control/independent_peer',[(Path(x['path']).name,Path(x['path']),d/'immutable'/(Path(x['path']).name+'.CREATE_BLOB.original.json')) for x in rows])
add(d/'SOURCE_MANIFEST.json','encoder_control/independent_peer/SOURCE_MANIFEST.json')
assert pin((B/'ndu_root/encoder_control_abstraction_v1/THEORY_ZH.md').read_bytes())=={'bytes':11069,'sha256':'b41216bb4182223af7916411a20b80a6571e3e961c44ac9466d4c575fc359a44'}

d=B/'ndu_theory/four_modal_saved_frontier_consumer_v1_delivery'
rows=js(d/'immutable/INDEX.json')['files']
immutable(d,'saved_frontier',[(x['name'],d/x['name'],Path(x['original_receipt'])) for x in rows])
s=B/'ndu_theory/four_modal_saved_frontier_consumer_v1'
for n in ('README_ZH.md','THEORY_ZH.md','READ_ONLY_INPUT_CONTRACT_ZH.md','RESOURCE_AND_EXECUTION_ZH.md',
          'RESOURCE_PROFILE.json','INDEPENDENT_VERIFIER_PLAN_ZH.md','AUTHOR_SOURCE_REVIEW_ZH.md'):
    add(s/n,'saved_frontier/'+n)
add_tree(B/'ndu_root/four_modal_saved_frontier_peer_v1','saved_frontier/root_peer')
assert pin((s/'SOURCE_MANIFEST.json').read_bytes())=={'bytes':11303,'sha256':'7727c856953f5a59d6a3a3675a2589bf319578eb8abfbbbeec7754c8cf0b615d'}

for n in ('ROOT_PUBLICATION_COMPLETE.json','COMMIT_CREATE.original.json','TREE_CREATE.original.json','REF_AFTER.original.json'):
    add(B/'root_publication_v54_checkpoint39'/n,'publication/parent_checkpoint39/'+n)
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu-cp40-complete-archive-coverage-v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json')
add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu-cp40-append-only-upload-plan-v1',
      'repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216',
      'parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,
      'root_is_only_ref_writer':True,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),
                  'reuse':sum(e['existing_blob'] is not None for e in entries),
                  'whole_archives':len(archives)},ensure_ascii=False))
