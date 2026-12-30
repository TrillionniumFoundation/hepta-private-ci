"""Prepare a create-only research checkpoint from complete frozen originals."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import zipfile

R = Path(__file__).resolve().parent
B = R.parent
C = R / 'candidate'
C.mkdir(exist_ok=True)
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v58/checkpoint50/'
PARENT = 'b89e249c5da9061d2db412d8dfe43000dad7ff79'
TREE = '0c26cc30fa2ca2b70de9516752180832f64ac85c'
entries, archives, manifests = [], [], []


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def keep(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, str(path)
    else:
        with path.open('xb') as stream:
            stream.write(raw)


def write(path, value):
    keep(path, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())


def whole_zip(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        assert len(names) == len(set(names))
        rows = {n: pin(z.read(n)) for n in names}
        assert z.testzip() is None
    return rows


def add(source, destination):
    assert source.is_file() and not source.is_symlink(), str(source)
    raw = source.read_bytes()
    target = C / destination
    keep(target, raw)
    entries.append({'path': PREFIX + destination, 'local_path': str(target), 'mode': '100644',
                    'type': 'blob', **pin(raw), 'git_blob_sha1': git_blob(raw), 'existing_blob': None})


def archive(source, destination):
    raw = source.read_bytes()
    if source.name.endswith('.gz'):
        original = gzip.decompress(raw)
    else:
        original = raw
    members = whole_zip(original)
    if len(raw) > 8 << 20:
        compressed = gzip.compress(original, compresslevel=9, mtime=0)
        if len(compressed) <= 8 << 20:
            path = R / 'transport' / (destination + '.gz')
            keep(path, compressed)
            assert gzip.decompress(compressed) == original
            add(path, destination + '.gz')
            transport = {'path': destination + '.gz', **pin(compressed)}
        else:
            pieces = []
            for index, offset in enumerate(range(0, len(original), 8 << 20)):
                body = original[offset:offset + (8 << 20)]
                name = destination + '.part%02d' % index
                path = R / 'transport' / name
                keep(path, body)
                add(path, name)
                pieces.append({'name': Path(name).name, 'offset': offset, **pin(body)})
            descriptor = {'schema': 'ndu.lossless-archive-transport-parts.v1', 'original_name': Path(destination).name,
                          'original_zip': pin(original), 'parts': pieces, 'scientific_bytes_changed': False}
            path = R / 'transport' / (destination + '.parts.json')
            write(path, descriptor)
            add(path, destination + '.parts.json')
            add(B / 'root_publication_v55_checkpoint47/REASSEMBLE_ARCHIVE.py',
                str(Path(destination).parent / 'REASSEMBLE_ARCHIVE.py'))
            transport = {'parts': pieces, 'manifest': destination + '.parts.json'}
    else:
        add(source, destination)
        transport = {'path': destination, **pin(raw)}
    archives.append({'original_zip': pin(original), 'transport': transport,
                     'members': members, 'member_count': len(members)})


def group(directory, destination, names):
    for name in names.split():
        add(directory / name, destination + '/' + name)


def pack(directory, name):
    assert directory.is_dir(), str(directory)
    buf, snapshot = io.BytesIO(), {}
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(directory.rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts or path.suffix == '.pyc':
                continue
            assert not path.is_symlink()
            raw = path.read_bytes()
            snapshot[path] = pin(raw)
            zi = zipfile.ZipInfo(path.relative_to(directory).as_posix(), (1980, 1, 1, 0, 0, 0))
            zi.create_system = 3
            zi.external_attr = 0o100444 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, raw)
    for path, wanted in snapshot.items():
        assert pin(path.read_bytes()) == wanted, 'Changed during packing: ' + str(path)
    result = R / name
    keep(result, buf.getvalue())
    return result


def declared(directory, filename='SOURCE_MANIFEST.json'):
    raw = (directory / filename).read_bytes()
    value = json.loads(raw)
    rows = value['files']
    if isinstance(rows, list):
        rows = {r['path']: r for r in rows}
    for name, row in rows.items():
        assert pin((directory / name).read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')}, name
    manifests.append({'directory': str(directory.relative_to(B)), 'manifest': pin(raw),
                      'payload_count': len(rows), 'semantic_audit_inferred_from_metadata': False})
    return value


def actual(directory, destination, zip_name):
    archive(pack(directory, zip_name), destination + '/COMPLETE_ORIGINALS.zip')
    for path in sorted(directory.rglob('*ADMISSION.json')):
        add(path, destination + '/' + path.relative_to(directory).as_posix())


def fetched(path):
    value = load(path)
    assert not value.get('isError')
    return json.loads(value['structuredContent']['content'])


assert fetched(R/'REF_BEFORE.original.json')['object']['sha']==PARENT
assert fetched(R/'PARENT_COMMIT.original.json')['tree']['sha']==TREE
for i in range(3):
    t=fetched(R/('PARENT_TREE_%d.original.json'%i));assert t['truncated'] is False
    if i>0:assert not any(x['path']=='AGENTS.md' for x in t['tree'])
assert not any(x['path']=='continuation_actual_29c216_v58' for x in t['tree'])
root_tree=fetched(R/'PARENT_TREE_0.original.json')
agent=next(x for x in root_tree['tree'] if x['path']=='AGENTS.md')
agentraw=(B/'root_publication_v56_checkpoint48/AGENTS.original.md').read_bytes()
assert git_blob(agentraw)==agent['sha']=='faa57cc0db48123e1011f1eb47692cd3bbbcfc3a'
add(B/'root_publication_v56_checkpoint48/AGENTS.original.md','publication/AGENTS.original.md')

actual(B/'root_actor_realizability_execution_v1r1','encoder/actual','ACTOR_ACTUAL_FULL.zip')
add(B/'root_actor_realizability_execution_v1r1/REPORT_ZH.md','encoder/actual/REPORT_ZH.md')
p=B/'ndu_theory/finite_phi_linear_actor_realizability_v1r1';declared(p)
d=p.with_name(p.name+'_delivery')
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):archive(d/n,'encoder/source/'+n)
group(p,'encoder/source','SOURCE_MANIFEST.json THEORY_ZH.md REVISION_ZH.md A243_TO_V1R1_EXACT.patch')
group(d,'encoder/source','HANDOFF.json')
add(B/'root_actor_realizability_source_review_v1/FINDINGS.json','encoder/preserved_AR_B01/FINDINGS.json')

p=B/'ndu_root/encoder_ndu_homomorphism_v1'
archive(pack(p,'ENCODER_HOMOMORPHISM_FULL.zip'),'encoder/homomorphism/COMPLETE_SOURCE.zip')
group(p,'encoder/homomorphism','THEORY_ZH.md STATUS.json')

p=B/'ndu_root/hybrid_jump_ndu_generator_v1'
archive(pack(p,'HYBRID_THEORY_FULL.zip'),'hybrid_jump/theory/COMPLETE_SOURCE.zip')
group(p,'hybrid_jump/theory','THEORY_ZH.md APPLICATION_AND_BOUNDS_ZH.md STATUS.json')
p=B/'ndu_theory/hybrid_jump_ndu_generator_peer_v1';declared(p)
group(p,'hybrid_jump/peer','REVIEW_ZH.md SOURCE_MANIFEST.json CONCLUSION.json')
d=p.with_name(p.name+'_delivery')
archive(d/'PEER_ORIGINALS.zip','hybrid_jump/peer/PEER_ORIGINALS.zip')
group(d,'hybrid_jump/peer','HANDOFF.json')

p=B/'runtime_hia/probability_dual_active_set_reader_v2';declared(p)
group(p,'support_set/reader','SOURCE_MANIFEST.json README_ZH.md PROOF_AND_SOURCE_ZH.md RESOURCE_AND_FAILURE_ZH.md')
d=p.with_name(p.name+'_delivery')
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):archive(d/n,'support_set/reader/'+n)
group(d,'support_set/reader','HANDOFF.json FINAL_HANDOFF.json')
p=B/'repo_audit/probability_dual_active_set_reader_v2_peer_v1'
group(p,'support_set/reader_peer','REVIEW_ZH.md FINDINGS.json PEER_MANIFEST.json')
d=p.with_name(p.name+'_delivery')
archive(d/'COMPLETE_PEER.zip','support_set/reader_peer/COMPLETE_PEER.zip')
group(d,'support_set/reader_peer','HANDOFF.json')
p=B/'runtime_hia/probability_dual_active_set_producer_v2r1_peer_v1'
group(p,'support_set/producer_peer','REVIEW_ZH.md PEER_MANIFEST.json VERDICT.json')
d=p.with_name(p.name+'_delivery')
archive(d/'COMPLETE_PEER.zip','support_set/producer_peer/COMPLETE_PEER.zip')
group(d,'support_set/producer_peer','HANDOFF.json')

p=B/'ndu_theory/dynamic_share_deadline_preservation_v1';declared(p)
group(p,'dynamic_preservation/source','SOURCE_MANIFEST.json REVIEW_ZH.md CONTROL_PROOF_ZH.md BFD325_CONTROL_EXACT.patch')
d=p.with_name(p.name+'_delivery')
for n in ('SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip'):archive(d/n,'dynamic_preservation/source/'+n)
group(d,'dynamic_preservation/source','HANDOFF.json FINAL_DELIVERY.json')
p=B/'runtime_hia/dynamic_share_deadline_preservation_peer_v1'
group(p,'dynamic_preservation/peer','REVIEW_ZH.md PEER_MANIFEST.json VERDICT.json')
d=p.with_name(p.name+'_delivery')
archive(d/'COMPLETE_PEER.zip','dynamic_preservation/peer/COMPLETE_PEER.zip')
group(d,'dynamic_preservation/peer','HANDOFF.json')

group(B/'root_publication_v57_checkpoint49','publication/checkpoint49','ROOT_PUBLICATION_COMPLETE.json REF_AFTER.original.json COMMIT_READBACK.original.json')
group(R,'publication','REF_BEFORE.original.json PARENT_COMMIT.original.json')
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'SOURCE_METADATA_ADMISSION.json',{'schema':'ndu.cp50.complete-source-metadata.v1','manifests':manifests,'archive_count':len(archives),'finite_actor_actual_closed':True,'hybrid_jump_theory_peer':'ADMIT_CONDITIONAL_THEORY_SOURCE_ONLY','hybrid_jump_actual':None,'encoder_homomorphism_peer':None,'support_set_v2r1_actual':None,'DS_control_source_peer':'ADMIT_CONDITIONAL_CONTROL_SOURCE_ONLY','DS_control_actual':None,'dynamic_original_state':'FAILED_124','full_repository_semantic_audit_claimed':False})
add(R/'SOURCE_METADATA_ADMISSION.json','publication/SOURCE_METADATA_ADMISSION.json')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu.cp50.complete-archive-coverage.v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json')
add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
assert all(e['bytes']<=8<<20 for e in entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu.cp50.create-only-checkpoint-plan.v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'old_files_modified':0,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'archives':len(archives),'manifests':len(manifests),'unique_blobs':len({e['git_blob_sha1'] for e in entries})},sort_keys=True))
