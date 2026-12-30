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
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v59/checkpoint51/'
PARENT = 'd15c08fb2e4d47bd979fa409edda1bfb1342533c'
TREE = 'e35b7d1c3430da42d4f26629ec1b3c7e71d1a602'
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
    rows = value['files'] if 'files' in value else value['records']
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
assert not any(x['path']=='continuation_actual_29c216_v59' for x in t['tree'])
root_tree=fetched(R/'PARENT_TREE_0.original.json')
agent=next(x for x in root_tree['tree'] if x['path']=='AGENTS.md')
agentraw=(B/'root_publication_v56_checkpoint48/AGENTS.original.md').read_bytes()
assert git_blob(agentraw)==agent['sha']=='faa57cc0db48123e1011f1eb47692cd3bbbcfc3a'
add(B/'root_publication_v56_checkpoint48/AGENTS.original.md','publication/AGENTS.original.md')

p=B/'ndu_root/uniform_hybrid_ndu_control_v1'
archive(pack(p,'UNIFORM_HYBRID_THEORY.zip'),'uniform_hybrid/theory/COMPLETE_SOURCE.zip')
group(p,'uniform_hybrid/theory','THEORY_ZH.md FINITE_FUEL_QVI_ZH.md PARENT_READSET.json STATUS.json')
p=B/'ndu_theory/uniform_hybrid_ndu_control_peer_v1';declared(p)
group(p,'uniform_hybrid/peer','SOURCE_MANIFEST.json REVIEW_ZH.md UNIFORM_LIMIT_REVIEW_ZH.md FINITE_FUEL_REVIEW_ZH.md READSET.json')
d=p.with_name(p.name+'_delivery');archive(d/'SOURCE_ORIGINALS.zip','uniform_hybrid/peer/SOURCE_ORIGINALS.zip');group(d,'uniform_hybrid/peer','HANDOFF.json STATIC_METADATA_CHECK.json')
p=B/'repo_audit/encoder_ndu_homomorphism_peer_v1';group(p,'encoder_homomorphism/peer','REVIEW_ZH.md PEER_MANIFEST.json')
d=p.with_name(p.name+'_delivery');archive(d/'COMPLETE_PEER.zip','encoder_homomorphism/peer/COMPLETE_PEER.zip');group(d,'encoder_homomorphism/peer','HANDOFF.json')

p=B/'runtime_hia/dynamic_share_real_signal_stub_v1r1';declared(p)
group(p,'real_signal/source','SOURCE_MANIFEST.json README_ZH.md REPAIR_SCOPE_ZH.md REPAIR_COVERAGE.json PARENT_TO_V1R1.patch')
d=p.with_name(p.name+'_delivery');archive(d/'COMPLETE_DELIVERY.zip','real_signal/source/COMPLETE_DELIVERY.zip');group(d,'real_signal/source','FINAL_HANDOFF.json')
p=B/'repo_audit/dynamic_share_real_signal_stub_peer_v1';group(p,'real_signal/parent_peer','REVIEW_ZH.md FINDINGS.json SUCCESSOR_CHECKLIST.json PEER_MANIFEST.json')
d=p.with_name(p.name+'_delivery');archive(d/'COMPLETE_PEER.zip','real_signal/parent_peer/COMPLETE_PEER.zip')
p=B/'root_dynamic_share_real_signal_execution_v1r1';archive(pack(p,'REAL_SIGNAL_ACTUAL_FULL.zip'),'real_signal/actual/COMPLETE_ORIGINALS.zip');group(p,'real_signal/actual','SOURCE_REVIEW.before_install.json ROOT_CONTROL_ACTUAL_CLOSURE.json CAPTURE_RETENTION.json REPORT_ZH.md')

p=B/'repo_audit/probability_dual_active_set_carrier_v1';d=p/'delivery';archive(d/'COMPLETE_DELIVERY.zip','active_set/carrier/COMPLETE_DELIVERY.zip');group(d,'active_set/carrier','FINAL_HANDOFF.json')
p=B/'runtime_hia/probability_dual_active_set_carrier_peer_v1';group(p,'active_set/carrier_peer','REVIEW_ZH.md PEER_MANIFEST.json')
d=p.with_name(p.name+'_delivery');archive(d/'COMPLETE_PEER.zip','active_set/carrier_peer/COMPLETE_PEER.zip');group(d,'active_set/carrier_peer','HANDOFF.json')
p=B/'root_probability_dual_active_set_execution_v1';archive(pack(p,'ACTIVE_SET_ACTUAL_AND_FAILED_COLLECTION_FULL.zip'),'active_set/producer_and_failed_collection/COMPLETE_ORIGINALS.zip');group(p,'active_set/producer_and_failed_collection','SOURCE_REVIEW.before_install.json DIRECT_PRODUCER_RETENTION.json PRODUCER_SOURCE_ADMISSION.json')
p=B/'repo_audit/probability_dual_active_set_transport_v1';declared(p/'source_package');d=p/'delivery';archive(d/'COMPLETE_DELIVERY.zip','active_set/transport_pending_root_review/COMPLETE_DELIVERY.zip');group(d,'active_set/transport_pending_root_review','FINAL_HANDOFF.json HANDOFF.json REPORT_ZH.md')

p=B/'ndu_theory/hybrid_jump_ndu_exact_v1';declared(p)
d=p.with_name(p.name+'_delivery');archive(d/'DELIVERY_ORIGINALS.zip','hybrid_exact/source_on_hold/DELIVERY_ORIGINALS.zip');group(d,'hybrid_exact/source_on_hold','HANDOFF.json')
p=B/'runtime_hia/hybrid_jump_ndu_exact_peer_v1';group(p,'hybrid_exact/peer','REVIEW_ZH.md FINDINGS.json PEER_MANIFEST.json')
d=p.with_name(p.name+'_delivery');archive(d/'COMPLETE_PEER.zip','hybrid_exact/peer/COMPLETE_PEER.zip');group(d,'hybrid_exact/peer','HANDOFF.json')

group(B/'root_publication_v58_checkpoint50','publication/checkpoint50','ROOT_PUBLICATION_COMPLETE.json REF_AFTER.original.json COMMIT_AFTER.original.json')
group(R,'publication','REF_BEFORE.original.json PARENT_COMMIT.original.json')
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'SOURCE_METADATA_ADMISSION.json',{'schema':'ndu.cp51.complete-source-metadata.v1','manifests':manifests,'archive_count':len(archives),'uniform_hybrid_and_finite_fuel_qvi_peer':'CONDITIONAL_MATHEMATICAL_ADMISSION','encoder_homomorphism_peer':'NO_MUST_FIX_WITHIN_STATED_CONTRACT','real_signal_eight_control_cases_and_independent_saved_actual_closed':True,'support_set_producer_actual':'COMPLETED_ORIGINALS_RETAINED','support_set_old_collection_actual':'FAILED_FINITE_NAMESPACE_FILE_COUNT_PROVIDER_LOCKS_PRESERVED','support_set_independent_saved_actual':None,'transport_successor_source':'AUTHOR_FROZEN_PENDING_ROOT_FULL_REVIEW','hybrid_exact_efb491':'HOLD_HJ_B01_HJ_B02','continuous_time_control_verification':'IN_PROGRESS','full_latest_repository_semantic_audit_claimed':False,'whole_multimodal_model_training_complete':False,'continuous_twenty_hour_duration_claimed':False})
add(R/'SOURCE_METADATA_ADMISSION.json','publication/SOURCE_METADATA_ADMISSION.json')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu.cp51.complete-archive-coverage.v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries);assert all(e['bytes']<=8<<20 for e in entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu.cp51.create-only-checkpoint-plan.v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'old_files_modified':0,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'archives':len(archives),'manifests':len(manifests),'unique_blobs':len({e['git_blob_sha1'] for e in entries})},sort_keys=True))
