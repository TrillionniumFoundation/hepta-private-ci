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
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v56/checkpoint48/'
PARENT = '2aee63ef0bc30fb1dadddec36104a3dfe9d7c5e1'
TREE = '12d000a45f63078c5447b42e855bbe7a6959f5f2'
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


assert fetched(R / 'REF_BEFORE.original.json')['object']['sha'] == PARENT
assert fetched(R / 'PARENT_COMMIT.original.json')['tree']['sha'] == TREE
for i in range(3):
    tree = fetched(R / ('PARENT_TREE_%d.original.json' % i))
    assert not tree['truncated']
assert not any(x['path'] == 'continuation_actual_29c216_v56' for x in tree['tree'])

p = B / 'ndu_theory/hard_codec_prospective_drift_v1'
declared(p)
group(p, 'hard_codec/prospective', 'THEORY_ZH.md SOURCE_MANIFEST.json')
archive(p.with_name(p.name + '_delivery') / 'SOURCE_ORIGINALS.zip', 'hard_codec/prospective/SOURCE_ORIGINALS.zip')
p = B / 'runtime_hia/hard_codec_prospective_drift_peer_v1'
group(p, 'hard_codec/prospective/peer', 'REVIEW_ZH.md HANDOFF.json')
archive(p / 'COMPLETE_PEER.zip', 'hard_codec/prospective/peer/COMPLETE_PEER.zip')
p = B / 'ndu_theory/hard_codec_finite_arithmetic_v1/source_package'
declared(p)
d = B / 'ndu_theory/hard_codec_finite_arithmetic_v1_delivery'
for name in ('SOURCE_ORIGINALS.zip', 'DELIVERY_ORIGINALS.zip'):
    archive(d / name, 'hard_codec/original_colab/' + name)
group(d, 'hard_codec/original_colab', 'HANDOFF.json')
p = B / 'runtime_hia/hard_codec_finite_arithmetic_peer_v1'
group(p, 'hard_codec/original_colab/peer', 'REVIEW_ZH.md HANDOFF.json DECISION.json')
archive(p / 'COMPLETE_PEER.zip', 'hard_codec/original_colab/peer/COMPLETE_PEER.zip')
p = B / 'runtime_hia/hard_codec_finite_arithmetic_host_v1/source_package'
declared(p)
d = B / 'runtime_hia/hard_codec_finite_arithmetic_host_v1_delivery'
for name in ('SOURCE_ORIGINALS.zip', 'DELIVERY_ORIGINALS.zip'):
    archive(d / name, 'hard_codec/host/' + name)
group(d, 'hard_codec/host', 'HANDOFF.json RESOURCE_PROOF_ZH.md INDEPENDENCE_AND_DELTA_ZH.md')
for name in ('RUN_HOST.py', 'source/hc_common.py', 'saved/READ_HOST_SAVED.py',
             'saved/hcr_input.py', 'saved/hcr_archive.py', 'saved/hcr_lifecycle.py',
             'controls/MAKE_SAVED_INPUT.py'):
    add(p / name, 'hard_codec/host/source_package/' + name)
actual(B / 'root_hard_codec_finite_host_execution_v1', 'hard_codec/host/actual', 'CODEC_HOST_ACTUAL.zip')
actual(B / 'root_hard_codec_finite_execution_v1', 'cloud_originals', 'COLAB_CODEC_ORIGINALS.zip')

p = B / 'ndu_root/bellman_gap_and_encoder_sufficiency_v1'
declared(p)
group(p, 'bellman/theory', 'THEORY_ZH.md SOURCE_MANIFEST.json')
archive(pack(p, 'BELLMAN_THEORY_FULL.zip'), 'bellman/theory/COMPLETE_SOURCE.zip')
p = B / 'repo_audit/bellman_gap_and_encoder_sufficiency_peer_v1'
group(p, 'bellman/theory/peer', 'REVIEW_ZH.md FINDINGS.json HANDOFF.json')
archive(pack(p, 'BELLMAN_THEORY_PEER.zip'), 'bellman/theory/peer/COMPLETE_PEER.zip')
p = B / 'ndu_theory/bellman_gap_finite_solver_peer_v1'
group(p, 'bellman/draft01_peer', 'REVIEW_ZH.md FINDINGS.json SOURCE_MANIFEST.json')
d = p.with_name(p.name + '_delivery')
group(d, 'bellman/draft01_peer', 'HANDOFF.json')
archive(d / 'COMPLETE_PEER.zip', 'bellman/draft01_peer/COMPLETE_PEER.zip')
p = B / 'ndu_root/bellman_gap_finite_solver_v1r1'
declared(p)
group(p, 'bellman/finite_v1r1', 'README_ZH.md SOURCE_MANIFEST.json REVISION_ZH.md RESOURCE_CONTRACT.json')
for name in ('RUN_FINITE.py', 'READ_SAVED.py', 'source/finite_control.py', 'source/finite_cases.py',
             'source/finite_runtime.py', 'source/finite_io.py', 'saved/reference_enumeration.py',
             'saved/verify_control.py', 'saved/saved_registry.py'):
    add(p / name, 'bellman/finite_v1r1/source_package/' + name)
d = p.with_name(p.name + '_delivery')
for name in ('SOURCE_ORIGINALS.zip', 'COMPLETE_DELIVERY.zip'):
    archive(d / name, 'bellman/finite_v1r1/' + name)
group(d, 'bellman/finite_v1r1', 'FINAL_HANDOFF.json PARENT_DELTA_COMPLETE.json DRAFT01_TO_V1R1.patch')
p = B / 'ndu_theory/bellman_gap_finite_solver_v1r1_peer'
group(p, 'bellman/finite_v1r1/peer', 'REVIEW_ZH.md SOURCE_MANIFEST.json')
archive(p.with_name(p.name + '_delivery') / 'COMPLETE_PEER.zip', 'bellman/finite_v1r1/peer/COMPLETE_PEER.zip')
actual(B / 'root_bellman_finite_execution_v1', 'bellman/finite_v1r1/execution_snapshot', 'BELLMAN_EXECUTION_SNAPSHOT.zip')

p = B / 'ndu_theory/finite_probability_robust_dual_v1'
declared(p)
d = p.with_name(p.name + '_delivery')
archive(d / 'SOURCE_ORIGINALS.zip', 'probability_dual/parent25de/SOURCE_ORIGINALS.zip')
group(d, 'probability_dual/parent25de', 'HANDOFF.json')
p = B / 'ndu_root/finite_probability_robust_dual_v1r1'
declared(p)
group(p, 'probability_dual/v1r1', 'THEORY_ZH.md SOURCE_MANIFEST.json ROOT_CORRECTION_ZH.md ROOT_TAU_CORRECTION.patch ROOT_REVISION_METADATA.json FIXED_INPUTS.json SOURCE_INTERFACE_ZH.md FUTURE_EXPERIMENT_CONTRACT.json')
for name in ('source/dual_reference.py', 'saved/dual_saved.py', 'saved/dual_suite.py'):
    add(p / name, 'probability_dual/v1r1/' + name)
archive(p / 'SOURCE_ORIGINALS.zip', 'probability_dual/v1r1/SOURCE_ORIGINALS.zip')
p = B / 'ndu_theory/finite_probability_robust_dual_v1r1_peer'
group(p, 'probability_dual/v1r1/peer', 'REVIEW_ZH.md SOURCE_MANIFEST.json')
archive(p.with_name(p.name + '_delivery') / 'COMPLETE_PEER.zip', 'probability_dual/v1r1/peer/COMPLETE_PEER.zip')

p = B / 'repo_audit/ndu_root_exposure_fresh_gradient_v1r1/source_package'
declared(p)
d = p.parent / '_delivery'
for name in ('SOURCE_ORIGINALS.zip', 'COMPLETE_DELIVERY.zip'):
    archive(d / name, 'fresh_gradient_v1r1/' + name)
group(d, 'fresh_gradient_v1r1', 'SOURCE_MANIFEST.json FINAL_HANDOFF.json V1R1_WIRE_REPAIR_ZH.md PARENT_DELTA_COMPLETE.json V1R1_REPAIR_CONTRACT.json')
p = B / 'runtime_hia/ndu_root_exposure_fresh_gradient_v1r1_peer_v1'
group(p, 'fresh_gradient_v1r1/peer', 'REVIEW_ZH.md DECISION.json HANDOFF.json')
archive(p / 'COMPLETE_PEER.zip', 'fresh_gradient_v1r1/peer/COMPLETE_PEER.zip')
p = B / 'repo_audit/ndu_fresh_result_wire_qualification_v1/source_package'
declared(p)
d = p.parent / '_delivery'
for name in ('SOURCE_ORIGINALS.zip', 'COMPLETE_DELIVERY.zip'):
    archive(d / name, 'wire_qualification/source/' + name)
group(d, 'wire_qualification/source', 'HANDOFF.json')
p = B / 'runtime_hia/fresh_result_wire_qualification_peer_v1'
group(p, 'wire_qualification/peer', 'REVIEW_ZH.md FINDINGS.json SOURCE_MANIFEST.json')
archive(p.with_name(p.name + '_delivery') / 'COMPLETE_PEER.zip', 'wire_qualification/peer/COMPLETE_PEER.zip')
p = B / 'repo_audit/ndu_retention_pack_barrier_v1'
group(p, 'retention_study', 'STATIC_AUDIT_ZH.md PACK_BARRIER_DESIGN_ZH.md MANIFEST.json QUANTITATIVE_RECORD.json')
archive(p / '_delivery/COMPLETE_STUDY.zip', 'retention_study/COMPLETE_STUDY.zip')

p = B / 'root_dynamic_share_execution_v1/producer'
group(p, 'dynamic_status_snapshot', 'STATUS12.original.json STATUS13.original.json STATUS14.original.json STATUS15.original.json')
group(B / 'root_publication_v55_checkpoint47', 'publication/parent_checkpoint47', 'ROOT_PUBLICATION_COMPLETE.json REF_AFTER.original.json COMMIT_READBACK.original.json')
group(R, 'publication', 'REF_BEFORE.original.json PARENT_COMMIT.original.json ROOT_AGENTS.original.json AGENTS.original.md')
add(R / 'REPORT_ZH.md', 'REPORT_ZH.md')
write(R / 'SOURCE_METADATA_ADMISSION.json', {'schema': 'ndu.cp48.complete-source-metadata.v1',
      'manifests': manifests, 'archive_count': len(archives), 'codec_host_actual_closed': True,
      'other_source_only_status_not_changed': True, 'full_repository_semantic_audit_claimed': False})
add(R / 'SOURCE_METADATA_ADMISSION.json', 'publication/SOURCE_METADATA_ADMISSION.json')
write(R / 'ARCHIVE_COVERAGE.json', {'schema': 'ndu.cp48.complete-archive-coverage.v1', 'archives': archives})
add(R / 'ARCHIVE_COVERAGE.json', 'publication/ARCHIVE_COVERAGE.json')
add(Path(__file__), 'publication/prepare_publication.py')
assert len({r['path'] for r in entries}) == len(entries)
assert all(e['bytes'] <= 8 << 20 for e in entries)
write(R / 'UPLOAD_PLAN.json', {'schema': 'ndu.cp48.create-only-checkpoint-plan.v1',
      'repository': 'TrillionniumFoundation/hepta-private-ci',
      'branch': 'research/ndu-output-control-20261225-29c216', 'parent': PARENT, 'base_tree': TREE,
      'prefix': PREFIX, 'force_push': False, 'old_files_modified': 0, 'entries': entries})
print(json.dumps({'entries': len(entries), 'bytes': sum(e['bytes'] for e in entries),
      'archives': len(archives), 'source_manifests': len(manifests),
      'unique_blobs': len({e['git_blob_sha1'] for e in entries})}, sort_keys=True))
