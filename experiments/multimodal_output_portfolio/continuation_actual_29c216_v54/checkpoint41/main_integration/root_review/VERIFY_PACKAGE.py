"""Whole package and exact source-pin verification, without imported project code."""
from pathlib import Path
import ast, hashlib, io, json, zipfile
B=Path(__file__).resolve().parents[2]
S=B/'ndu_theory/current_main_ndu_semantic_integration_v1'
D=Path(str(S)+'_delivery')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
mfraw=(S/'SOURCE_MANIFEST.json').read_bytes();mf=json.loads(mfraw)
assert pin(mfraw)=={'bytes':9266,'sha256':'478e46e8cccfabd28d1f5973de1f40ca26b1879e991183ecd797fe6444c87270'}
assert mf['snapshot_head']=='9733f3e4a13727dbd92070086aef744519ab544d'
assert mf['active_project_executables']==0 and mf['new_scientific_actual'] is None
rows={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in mf['payload']}
assert len(rows)==len(mf['payload'])==mf['payload_count']==46
actual={p.relative_to(S).as_posix() for p in S.rglob('*') if p.is_file()}
assert actual==set(rows)|{'SOURCE_MANIFEST.json'}
asts=0
for n,w in rows.items():
    p=S/n;assert p.resolve()==p and not p.is_symlink()
    raw=p.read_bytes();assert pin(raw)==w
    if n.endswith('.py'):ast.parse(raw,filename=n);asts+=1
assert asts==7 and sum(v['bytes'] for v in rows.values())==mf['payload_bytes']
zraw=(D/'SOURCE_ORIGINALS.zip').read_bytes()
with zipfile.ZipFile(io.BytesIO(zraw)) as z:
    assert len(z.namelist())==len(set(z.namelist()))==47
    assert set(z.namelist())==actual and z.testzip() is None
    assert not z.comment and zraw[-22:-18]==b'PK\x05\x06' and zraw[-2:]==b'\0\0'
    for n in z.namelist():assert z.read(n)==(S/n).read_bytes()
immutable=json.loads((D/'immutable/INDEX.json').read_bytes())
for x in immutable['objects']:
    raw=(D/x['file']).read_bytes();assert pin(raw)=={k:x[k] for k in ('bytes','sha256')}
    git=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    receipt=json.loads((D/'immutable'/x['receipt']).read_bytes())
    assert not receipt.get('isError',False)
    assert receipt['structuredContent']['sha']==git==x['git_blob_sha']==x['returned_git_blob_sha']
result={'schema':'ndu.root.main-semantic-source-review.v1','source_manifest':pin(mfraw),
        'source_zip':pin(zraw),'source_payloads':46,'source_zip_members':47,'inert_AST':7,
        'whole_source_SHA_CRC_EOF':True,'immutable_blobs_verified':len(immutable['objects']),
        'snapshot_head':mf['snapshot_head'],'principal_review_texts':
        {n:pin((S/n).read_bytes()) for n in ('INTEGRATION_DELTA_ZH.md','PROPOSED_INTERFACE.json','SELF_AUDIT_ZH.md')},
        'root_read_scope':'principal report, interface and self-audit; exact package pins; not a full human read of every main blob',
        'review_publication_authorized':True,'new_experiment_authorized':False,
        'global_NDU_improvement_demonstrated':False,'full_repository_semantic_audit_claimed':False,
        'all_blockers_closed_claimed':False,'new_scientific_calls':0}
out=Path(__file__).parent/'ROOT_SOURCE_PUBLICATION_REVIEW.json'
raw=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode()
if out.exists():assert out.read_bytes()==raw
else:out.write_bytes(raw)
print(json.dumps(result,ensure_ascii=False,sort_keys=True))
