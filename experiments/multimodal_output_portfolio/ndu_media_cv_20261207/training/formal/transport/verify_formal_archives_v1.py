"""Read every byte of eight existing archives; no model or optimizer execution."""
from pathlib import Path, PurePosixPath
import collections
import hashlib
import json
import tarfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/sampled-media-cv-training-v1')
SOURCE = 'd78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09'
QUAL = '32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f'
ASSIGNMENT = '52e08f562afe9a8bb6b65b7d50906f480eeb75ec93bddceaa561a47641337ca9'
PROTOCOL = '5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4'

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def write(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')

def main():
    assert sha(ROOT / 'FORMAL_ASSIGNMENT.json') == ASSIGNMENT
    assignment = json.loads((ROOT / 'FORMAL_ASSIGNMENT.json').read_bytes())
    out = ROOT / 'formal-independent-retention-v1'
    out.mkdir(exist_ok=False)
    reports, shards = [], []
    try:
        for index, row in enumerate(assignment['runs']):
            ret = json.loads((ROOT / 'TRAIN' / f'run-{index:02d}.RETENTION.json').read_bytes())
            archive = ROOT / 'TRAIN' / f'run-{index:02d}.tar.gz'
            assert str(archive) == ret['archive'] and archive.stat().st_size == ret['archive_bytes']
            assert sha(archive) == ret['archive_sha256']
            assert ret['scientific_success'] is True and ret['source_sha256'] == SOURCE and ret['qualification_sha256'] == QUAL
            assert ret['index'] == index and ret['run_id'] == row['run_id']
            actual, docs = {}, {}
            with tarfile.open(archive, 'r:gz') as tf:
                for member in tf:
                    if member.isdir():
                        continue
                    p = PurePosixPath(member.name)
                    assert member.isfile() and not p.is_absolute() and '..' not in p.parts and member.name not in actual
                    stream = tf.extractfile(member)
                    h, size, chunks = hashlib.sha256(), 0, []
                    is_json = member.name.endswith('.json')
                    for block in iter(lambda: stream.read(1048576), b''):
                        h.update(block)
                        size += len(block)
                        if is_json:
                            chunks.append(block)
                    assert size == member.size
                    actual[member.name] = {'bytes': size, 'sha256': h.hexdigest()}
                    if is_json:
                        docs[member.name] = json.loads(b''.join(chunks))
            inventory = docs['run/ALL_FILES.json']['files']
            expected = {'run/' + r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in inventory}
            observed = {k: v for k, v in actual.items() if k.startswith('run/') and k != 'run/ALL_FILES.json'}
            assert len(expected) == len(inventory) == ret['inventoried_files'] and expected == observed
            assert set(actual) == set(expected) | {'run/ALL_FILES.json', 'claim/CLAIM.json', 'claim/ADMISSION.json'}
            claim = docs['claim/CLAIM.json']
            assert claim['canonical']['run'] == row
            assert claim['canonical']['assignment_sha256'] == ASSIGNMENT
            assert claim['canonical']['source_sha256'] == SOURCE and claim['canonical']['qualification_sha256'] == QUAL
            digest = hashlib.sha256(json.dumps(claim['canonical'], sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
            assert digest == claim['canonical_sha256'] == docs['claim/ADMISSION.json']['canonical_sha256']
            result = docs['run/scientific_result/RESULTS.json']
            assert actual['run/scientific_result/RESULTS.json']['sha256'] == ret['scientific_result_sha256']
            assert result['status'] == 'complete_assigned_shard' and result['role'] == 'TRAIN'
            assert result['assigned_run_ids'] == [row['run_id']] and result['completed_runs'] == 1
            assert result['source_sha256'] == SOURCE and result['protocol_sha256'] == PROTOCOL and result['runtime'] == assignment['runtime']
            assert result['runs'][0]['completed_updates'] == 32 and result['runs'][0]['returned_requests'] == 160
            assert result['runs'][0]['frozen_critics_unchanged'] is True
            requests = media = traces = 0
            for name, value in docs.items():
                if not name.endswith('/TRAJECTORY.json'):
                    continue
                parent = name.rsplit('/', 1)[0]
                assert value['failure'] is None and set(value['artifact_sha256']) == {'text', 'image', 'audio', 'video'}
                outputs = {k: v for k, v in actual.items() if k.startswith(parent + '/outputs/') and '/' not in k[len(parent + '/outputs/'):]}
                assert len(outputs) == 4
                assert collections.Counter(x['sha256'] for x in outputs.values()) == collections.Counter(value['artifact_sha256'].values())
                assert docs[parent + '/AUDIT_CLOSE.json']['trajectory_sha256'] == actual[name]['sha256']
                for trace in value['core_trace_files']:
                    assert trace['path'] == f"CORE-{trace['action_index']:03d}.pt"
                    assert actual[parent + '/' + trace['path']]['sha256'] == trace['sha256']
                    traces += 1
                requests += 1
                media += 4
            assert requests == 160 and media == 640
            path = ROOT / 'TRAIN' / f'run-{index:02d}' / 'scientific_result'
            for name in ['RESULTS.json', 'PLAN.json', row['run_id'] + '/RESULTS.json']:
                assert sha(path / name) == actual['run/scientific_result/' + name]['sha256']
            shards.append({'root': str(path), 'results_sha256': sha(path / 'RESULTS.json'), 'plan_sha256': sha(path / 'PLAN.json')})
            reports.append({'index': index, 'run_id': row['run_id'], 'archive': str(archive), 'archive_bytes': ret['archive_bytes'], 'archive_sha256': ret['archive_sha256'], 'regular_files': len(actual), 'uncompressed_bytes': sum(x['bytes'] for x in actual.values()), 'inventory_entries': len(inventory), 'requests': requests, 'media_hashes_verified': media, 'core_trace_hashes_verified': traces, 'canonical_sha256': digest, 'scientific_result_sha256': ret['scientific_result_sha256']})
            write(out / f'run-{index:02d}-ARCHIVE_FILES.json', actual)
        assert len(reports) == 8 and sum(r['requests'] for r in reports) == 1280
        collection = {'schema': 'hepta.sampled-media-cv-training-shard-collection.v5', 'source_sha256': SOURCE, 'protocol_sha256': PROTOCOL, 'qualification_sha256': QUAL, 'shards': shards}
        write(out / 'TRAINING_COLLECTION.json', collection)
        report = {'schema': 'hepta.media-cv-training-independent-full-formal-retention.v1', 'success': True, 'source_sha256': SOURCE, 'protocol_sha256': PROTOCOL, 'qualification_sha256': QUAL, 'assignment_sha256': ASSIGNMENT, 'training_collection_sha256': sha(out / 'TRAINING_COLLECTION.json'), 'runs': reports, 'complete_runs': 8, 'updates': 256, 'actual_requests': 1280, 'actual_media_files': 5120, 'new_scientific_requests': 0, 'new_optimizer_updates': 0, 'all_archive_file_bytes_read': True, 'all_archives_downloaded_locally': False, 'registry_strict_checkpoint_restore_pending': True}
        write(out / 'VERIFIED.json', report)
        meta = out / 'formal-metadata.tar.xz'
        with tarfile.open(meta, 'x:xz', preset=6) as tf:
            for name in ['VERIFIED.json', 'TRAINING_COLLECTION.json']:
                tf.add(out / name, arcname=name)
            tf.add(ROOT / 'FORMAL_ASSIGNMENT.json', arcname='FORMAL_ASSIGNMENT.json')
            for index, row in enumerate(assignment['runs']):
                folder = ROOT / 'TRAIN' / f'run-{index:02d}'
                for name in ['ENVELOPE.json', 'scientific_result/RESULTS.json', 'scientific_result/PLAN.json', 'scientific_result/' + row['run_id'] + '/RESULTS.json']:
                    tf.add(folder / name, arcname=f'run-{index:02d}/' + name)
        print(json.dumps({'verification': report, 'metadata_archive': str(meta), 'metadata_bytes': meta.stat().st_size, 'metadata_sha256': sha(meta)}))
    except BaseException as exc:
        write(out / 'FAILED.json', {'error_type': type(exc).__name__, 'message': str(exc), 'completed_archive_reviews': reports, 'new_scientific_requests': 0})
        raise

if __name__ == '__main__':
    main()
