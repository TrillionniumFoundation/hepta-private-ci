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
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v57/checkpoint49/'
PARENT = 'c46baf813787dffbcb0f98b4891de38baa1efd24'
TREE = '515e7bb6315c2210216340dbd130964ced5e41d9'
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
assert not any(x['path']=='continuation_actual_29c216_v57' for x in t['tree'])
root_tree=fetched(R/'PARENT_TREE_0.original.json')
agent=next(x for x in root_tree['tree'] if x['path']=='AGENTS.md')
agentraw=(B/'root_publication_v56_checkpoint48/AGENTS.original.md').read_bytes()
assert git_blob(agentraw)==agent['sha']=='faa57cc0db48123e1011f1eb47692cd3bbbcfc3a'
add(B/'root_publication_v56_checkpoint48/AGENTS.original.md','publication/AGENTS.original.md')

actual(B/'root_bellman_finite_execution_v1','bellman/actual','BELLMAN_ACTUAL_FULL.zip')
actual(B/'root_finite_probability_dual_host_execution_v1','probability_dual/actual','DUAL_ACTUAL_FULL.zip')
p=B/'repo_audit/finite_probability_dual_host_v1/source_package';declared(p)
d=p.parent/'_delivery'
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):archive(d/n,'probability_dual/source/'+n)
group(d,'probability_dual/source','HANDOFF.json FINAL_HANDOFF.json ROOT_EXECUTION_ZH.md')
p=B/'runtime_hia/finite_probability_dual_host_peer_v1'
group(p,'probability_dual/peer','REVIEW_ZH.md FINDINGS.json HANDOFF.json')
archive(p/'COMPLETE_REVIEW.zip','probability_dual/peer/COMPLETE_REVIEW.zip')

p=B/'runtime_hia/fresh_result_wire_host_v1r1/source_package';declared(p)
d=B/'runtime_hia/fresh_result_wire_host_v1r1_delivery'
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):archive(d/n,'wire/source/'+n)
group(d,'wire/source','HANDOFF.json FINAL_HANDOFF.json B90A_TO_V1R1_COMPLETE.patch CHANGE_MAP.json')
p=B/'repo_audit/fresh_result_wire_host_v1r1_peer_v1'
group(p,'wire/peer','REVIEW_ZH.md FINDINGS.json PEER_MANIFEST.json')
archive(p.with_name(p.name+'_delivery')/'COMPLETE_PEER.zip','wire/peer/COMPLETE_PEER.zip')
actual(B/'root_fresh_wire_host_execution_v1r1','wire/actual','WIRE_ACTUAL_FULL.zip')
actual(B/'root_fresh_wire_host_execution_v1','wire/preserved_b90a_install_only','WIRE_B90A_INSTALL_ONLY.zip')

p=B/'ndu_root/probability_dual_active_set_v2'
archive(pack(p,'SUPPORT_THEORY_FULL.zip'),'support_set/theory/COMPLETE_SOURCE.zip')
group(p,'support_set/theory','THEORY_ZH.md STOP_SCOPE_CORRECTION.patch')
p=B/'ndu_theory/probability_dual_active_set_v2_peer_v1';declared(p)
group(p,'support_set/theory/peer','REVIEW_ZH.md SOURCE_MANIFEST.json READSET_FINAL.json')
d=p.with_name(p.name+'_delivery')
archive(d/'PEER_ORIGINALS.zip','support_set/theory/peer/PEER_ORIGINALS.zip')
group(d,'support_set/theory/peer','HANDOFF.json')
for suffix in ('v2','v2r1'):
    p=B/('repo_audit/probability_dual_active_set_producer_'+suffix);declared(p)
    d=p.with_name(p.name+'_delivery')
    for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):archive(d/n,'support_set/producer_'+suffix+'/'+n)
    group(d,'support_set/producer_'+suffix,'HANDOFF.json FINAL_HANDOFF.json')
    group(p,'support_set/producer_'+suffix,'SOURCE_MANIFEST.json README_ZH.md')
p=B/'repo_audit/probability_dual_active_set_producer_v2r1_delivery'
group(p,'support_set/producer_v2r1','BB509_TO_V2R1_COMPLETE.patch PARENT_DELTA_COMPLETE.json REVISION_ZH.md')
add(B/'root_active_set_producer_source_review_v2/FINDINGS.json','support_set/root_review/FINDINGS.json')

p=B/'ndu_theory/finite_phi_linear_actor_realizability_v1';declared(p)
group(p,'encoder/source','THEORY_ZH.md SOURCE_MANIFEST.json')
d=p.with_name(p.name+'_delivery')
for n in ('SOURCE_ORIGINALS.zip','COMPLETE_DELIVERY.zip'):archive(d/n,'encoder/source/'+n)
group(d,'encoder/source','HANDOFF.json')
add(B/'root_actor_realizability_source_review_v1/FINDINGS.json','encoder/root_review/FINDINGS.json')

p=B/'root_dynamic_share_execution_v1/terminal_observation'
archive(pack(p,'DS_FAILURE_FULL.zip'),'dynamic_failure/COMPLETE_OBSERVATION.zip')
group(p,'dynamic_failure','ROOT_FAILURE_OBSERVATION.json FAILED_PREFIX.original.json STDOUT_READONLY.original.json')
p=B/'root_dynamic_share_execution_v1/producer'
group(p,'dynamic_failure','STATUS17.original.json LOGS05.original.json')

group(B/'root_publication_v56_checkpoint48','publication/checkpoint48','ROOT_PUBLICATION_COMPLETE.json REF_AFTER.original.json COMMIT_READBACK.original.json')
group(R,'publication','REF_BEFORE.original.json PARENT_COMMIT.original.json')
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'SOURCE_METADATA_ADMISSION.json',{'schema':'ndu.cp49.complete-source-metadata.v1','manifests':manifests,'archive_count':len(archives),'finite_bellman_actual_closed':True,'finite_dual_actual_closed':True,'finite_wire_actual_closed':True,'support_set_v2r1_actual':None,'encoder_actual':None,'dynamic_original_state':'FAILED_124','full_repository_semantic_audit_claimed':False})
add(R/'SOURCE_METADATA_ADMISSION.json','publication/SOURCE_METADATA_ADMISSION.json')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu.cp49.complete-archive-coverage.v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json')
add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
assert all(e['bytes']<=8<<20 for e in entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu.cp49.create-only-checkpoint-plan.v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'old_files_modified':0,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'archives':len(archives),'manifests':len(manifests),'unique_blobs':len({e['git_blob_sha1'] for e in entries})},sort_keys=True))
