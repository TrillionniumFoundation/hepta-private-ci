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
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v60/checkpoint52/'
PARENT = '896dcab14b6c99da71739cded51e54c96954778a'
TREE = '3e678c42861f4e9de730d23f73491221110623ad'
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
    rows = next(value[k] for k in ('files','records','payload_files','members') if k in value)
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
assert not any(x['path']=='continuation_actual_29c216_v60' for x in t['tree'])
root_tree=fetched(R/'PARENT_TREE_0.original.json')
agent=next(x for x in root_tree['tree'] if x['path']=='AGENTS.md')
agentraw=(B/'root_publication_v56_checkpoint48/AGENTS.original.md').read_bytes()
assert git_blob(agentraw)==agent['sha']=='faa57cc0db48123e1011f1eb47692cd3bbbcfc3a'
add(B/'root_publication_v56_checkpoint48/AGENTS.original.md','publication/AGENTS.original.md')

p=B/'root_probability_dual_active_set_transport_execution_v1'
archive(pack(p,'PROBABILITY_ACTIVE_SET_COMPLETE_ACTUAL.zip'),'probability_active_set/actual/COMPLETE_ORIGINALS.zip')
group(p,'probability_active_set/actual','ROOT_PROBABILITY_ACTIVE_SET_ACTUAL_CLOSURE.json REPORT_ZH.md VERIFY_PRODUCER_TRANSPORT.py VERIFY_READER_TRANSPORT.py ROOT_METADATA_ATTEMPT1_FAILURE.json')

p=B/'ndu_theory/hybrid_jump_ndu_exact_v1r1';declared(p)
group(p,'hybrid_jump/source','SOURCE_MANIFEST.json PROOF_ZH.md README_ZH.md RESOURCE_AND_LIFECYCLE_ZH.md REVISION_ZH.md REVISION_FAULT_CONTRACT.json')
d=p.with_name(p.name+'_delivery');archive(d/'DELIVERY_ORIGINALS.zip','hybrid_jump/source/DELIVERY_ORIGINALS.zip');group(d,'hybrid_jump/source','HANDOFF.json')
p=B/'repo_audit/hybrid_jump_ndu_exact_v1r1_peer_v1';declared(p,'PEER_MANIFEST.json')
archive(p/'COMPLETE_PEER.zip','hybrid_jump/peer/COMPLETE_PEER.zip');group(p,'hybrid_jump/peer','REVIEW_ZH.md FINDINGS.json PEER_MANIFEST.json HANDOFF.json')
p=B/'root_hybrid_jump_exact_execution_v1r1'
archive(pack(p,'HYBRID_JUMP_COMPLETE_ACTUAL.zip'),'hybrid_jump/actual/COMPLETE_ORIGINALS.zip')
group(p,'hybrid_jump/actual','ROOT_HYBRID_JUMP_ACTUAL_CLOSURE.json REPORT_ZH.md SOURCE_REVIEW.before_install.json VERIFY_PRODUCER_METADATA.py VERIFY_SAVED_METADATA.py')

p=B/'runtime_hia/finite_fuel_robust_ctmc_verification_v1';declared(p)
group(p,'ctmc_verification/theory','SOURCE_MANIFEST.json THEORY_ZH.md ADDITIONAL_CONDITIONS_ZH.md STRATEGY_AND_PAYOFF_CONTRACT.json')
d=p.with_name(p.name+'_delivery');archive(d/'SOURCE_ORIGINALS.zip','ctmc_verification/theory/SOURCE_ORIGINALS.zip');group(d,'ctmc_verification/theory','HANDOFF.json COMPLETE_READBACK.json')
p=B/'ndu_theory/uniform_hybrid_ndu_ctmc_verification_peer_v1';declared(p)
group(p,'ctmc_verification/peer','SOURCE_MANIFEST.json REVIEW_ZH.md FINDINGS.json')
d=p.with_name(p.name+'_delivery');archive(d/'SOURCE_ORIGINALS.zip','ctmc_verification/peer/SOURCE_ORIGINALS.zip');group(d,'ctmc_verification/peer','HANDOFF.json COMPLETE_READBACK.json')

p=B/'ndu_root/probability_ndu_law_stability_v1r1';declared(p)
group(p,'law_stability/theory','SOURCE_MANIFEST.json THEORY_ZH.md REVISION_ZH.md REVISION.patch REVISION_READSET.json BIBLIOGRAPHY.json')
d=p.with_name(p.name+'_delivery');archive(d/'SOURCE_ORIGINALS.zip','law_stability/theory/SOURCE_ORIGINALS.zip');group(d,'law_stability/theory','HANDOFF.json')
p=B/'ndu_theory/probability_ndu_law_stability_peer_v1';declared(p)
group(p,'law_stability/original_hold_peer','REVIEW_ZH.md FINDINGS.json COUNTEREXAMPLE.json SOURCE_MANIFEST.json')
d=p.with_name(p.name+'_delivery');archive(d/'SOURCE_ORIGINALS.zip','law_stability/original_hold_peer/SOURCE_ORIGINALS.zip');group(d,'law_stability/original_hold_peer','HANDOFF.json')
p=B/'ndu_theory/probability_ndu_law_stability_v1r1_peer';declared(p)
group(p,'law_stability/revision_peer','SOURCE_MANIFEST.json CLOSURE_ZH.md FINAL_BINDING.json PEER_V1_TYPO_ERRATUM_ZH.md V1_TO_V1R1_EXACT.patch')
d=p.with_name(p.name+'_delivery');archive(d/'SOURCE_ORIGINALS.zip','law_stability/revision_peer/SOURCE_ORIGINALS.zip');group(d,'law_stability/revision_peer','HANDOFF.json COMPLETE_READBACK.json')

p=B/'repo_audit/latest_ndu_architecture_v1';declared(p)
archive(p/'COMPLETE_AUDIT.zip','latest_main_audit/COMPLETE_AUDIT.zip')
group(p,'latest_main_audit','REVIEW_ZH.md SOURCE_MANIFEST.json HANDOFF.json FULL_TREE_SUMMARY.json COVERAGE_SUMMARY.json SEMANTIC_READSET.json SNAPSHOT_TO_CANONICAL_MAIN.json PRIOR_TRAINING_SCOPE_EXTRACT.json THREE_ACTUAL_SCOPE_EXTRACT.json')
p=B/'runtime_hia/canonical_ndu_owner_bridge_peer_v1';declared(p,'PEER_MANIFEST.json')
group(p,'canonical_owner_source_peer','PEER_MANIFEST.json REVIEW_ZH.md FINDINGS.json RUNTIME_PREREQUISITES.json')
d=p.with_name(p.name+'_delivery');archive(d/'COMPLETE_PEER.zip','canonical_owner_source_peer/COMPLETE_PEER.zip');group(d,'canonical_owner_source_peer','HANDOFF.json COMPLETE_READBACK.json')

group(B/'root_publication_v59_checkpoint51','publication/checkpoint51','ROOT_PUBLICATION_COMPLETE.json REF_AFTER.original.json COMMIT_AFTER.original.json')
group(R,'publication','REF_BEFORE.original.json PARENT_COMMIT.original.json')
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'SOURCE_METADATA_ADMISSION.json',{
    'schema':'ndu.cp52.complete-source-metadata.v1','manifests':manifests,'archive_count':len(archives),
    'root_full_theory_and_independent_peer_read':{'ctmc_verification':True,'law_stability_revision':True},
    'ctmc_verification':'CONDITIONAL_MATHEMATICAL_ADMISSION',
    'law_stability_original_v1':'HOLD_LS_B01_PRESERVED',
    'law_stability_v1r1':'LS_B01_CLOSED_CONDITIONAL_MATHEMATICAL_ADMISSION',
    'probability_active_set_producer_independent_reader_and_complete_retention':'CLOSED_FIXED_SCOPE',
    'old_active_set_collector':'FAILED_ORIGINALS_PRESERVED',
    'root_metadata_type_comparison_attempt1':'FAILED_ORIGINAL_SCRIPT_AND_FAILURE_PRESERVED_CORRECTED_WITHOUT_SCIENTIFIC_RERUN',
    'hybrid_c8ece_producer_and_independent_saved_actual':'CLOSED_FIXED_16_CASE_64_FINITE_16_LIMIT_SCOPE',
    'hybrid_efb491':'HOLD_HJ_B01_HJ_B02_PRESERVED',
    'latest_main_fixed_commit':'8f76f94205906ce70aeb6d8c558cb5b1524d609b',
    'canonical_227_source_peer':'ADMIT_STATIC_SOURCE_CLOSURE_ONLY',
    'new_canonical_wrapper_actual':None,'stable_law_gradient_new_actual':None,
    'full_latest_repository_semantic_audit_claimed':False,'whole_multimodal_model_training_complete':False,
    'continuous_twenty_hour_duration_claimed':False})
add(R/'SOURCE_METADATA_ADMISSION.json','publication/SOURCE_METADATA_ADMISSION.json')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu.cp52.complete-archive-coverage.v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries);assert all(e['bytes']<=8<<20 for e in entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu.cp52.create-only-checkpoint-plan.v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'old_files_modified':0,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'archives':len(archives),'manifests':len(manifests),'unique_blobs':len({e['git_blob_sha1'] for e in entries})},sort_keys=True))
