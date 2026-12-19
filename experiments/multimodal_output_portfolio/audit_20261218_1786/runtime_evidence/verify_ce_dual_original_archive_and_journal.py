"""Verify and materialize an already collected original archive. No scientific module is imported."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import traceback
import zipfile

ROOT = Path("/Users/qianqi/HeptaRuntimeTasks/neuron-control-candidate-1786-20261218-v1/runtime_agent_receipts")
ARCHIVE = ROOT / 'CE_DUAL_EDIT_DELIVERY.zip'
DEST = ROOT / 'ce_dual_edit_attempt1'
EXPECTED_SHA = 'd76dcbd2ce8d698a7e69885b18bfc5fedf62869aab53336f440842dd5f639f0a'
EXPECTED_SOURCE = {
    'science/compare.py': 'd045d4be2519a727ad5d3a23357ecb179d11f0e8c8466c097d3f5e28a2c5612b',
    'science/reference.py': '629bfdc69e5975f4194d61cd4adc87045dfdec19452ce4187c9c21b535bd5031',
    'science/PROTOCOL.md': 'b22ce2e1ec33d71b9f705f4f5b5d3bd9fc5de5ae119b5c7575377db8469caa9b',
    'science/SOURCE_MANIFEST.json': '63188fa52fbb76f7dd0d55cf9a8836316686250476eaa9272dc98ccc4650cd16',
    'science/PREPARATION.json': '8ddd9c82d8fcee078ed687b298ea901af0eeff6f960f16b3ee127dc90b1e26cb',
    'BUNDLE.original.py': '43bb8cd2b0cce7b2a2c6f026d249434b4e931069dd5161b528ff74bb034adf67',
}
def digest(data):
    return hashlib.sha256(data).hexdigest()
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
def identity(row):
    return (row['case'], row['repeat'], row['method'])
def publish(name, value):
    target = ROOT / name
    temporary = ROOT / (name + '.tmp')
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    with temporary.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, target)
    temporary.unlink()
    return {'path': str(target), 'bytes': len(raw), 'sha256': digest(raw)}

report = {
    'schema': 'hepta.ce-dual-original-archive-and-journal-verification.v1',
    'provider_request_id': 'ndu-ce-dual-edit-1786-v1-attempt1',
    'science_commit': 'cbbf94e6bba3c47519a57044092e7d4fee0e388a',
    'archive': str(ARCHIVE),
    'archive_sha256': EXPECTED_SHA,
    'science_rerun': False,
    'science_module_imported': False,
    'prior_partial_semantic_verifier_sha256': 'ede2c45ee6f5e72ee3de08a2a3848dbe919dcfe581a6083350ee5e9579a58685',
    'prior_partial_verification_sha256': '0e6614d954f510af0776990ab7113a305e62b19cfbc9a5c0d15dde5394fee08f',
    'scope': 'Complete archive transport/member integrity plus original attempt-journal binding; supplements the retained earlier semantic verifier without rerunning scientific calculations.',
}
try:
    raw = ARCHIVE.read_bytes()
    assert len(raw) == 1140803 and digest(raw) == EXPECTED_SHA
    with zipfile.ZipFile(ARCHIVE) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        assert len(names) == len(set(names)) == 21
        for item in infos:
            path = PurePosixPath(item.filename)
            assert not path.is_absolute() and '..' not in path.parts and not item.is_dir()
            assert not stat.S_ISLNK(item.external_attr >> 16)
        assert archive.testzip() is None
        data = {name: archive.read(name) for name in names}
    manifest = json.loads(data['ARTIFACT_MANIFEST.json'])
    assert manifest['manifest_excludes_itself'] is True
    assert set(manifest['files']) == set(names) - {'ARTIFACT_MANIFEST.json'}
    for name, item in manifest['files'].items():
        assert len(data[name]) == item['bytes'], name
        assert digest(data[name]) == item['sha256'], name
    for name, expected in EXPECTED_SOURCE.items():
        assert digest(data[name]) == expected, name
    results = json.loads(data['science/results_v1/results.json'])
    journal_raw = data['science/results_v1/attempts.jsonl']
    assert len(journal_raw) == 2866213
    assert digest(journal_raw) == '80db70e366583d307ac82dc99ddd1b53009ad28d865ec7e929c452ed793f01d3'
    assert journal_raw.endswith(b'\n')
    journal = [json.loads(line) for line in journal_raw.splitlines()]
    fits, starts = results['fits'], results['attempt_starts']
    assert len(journal) == 528 and len(fits) == len(starts) == 264
    assert results['planned_fits'] == results['attempted_fits'] == results['completed_fits'] == 264
    assert results['abort'] is None
    assert results['all_fits_attempted'] is True and results['all_fits_completed'] is True
    assert results['all_attempts_validated'] is True
    seen = set()
    record_fields = set()
    final_only_fields = set()
    for index, fit in enumerate(fits):
        started, finished = journal[2 * index:2 * index + 2]
        assert set(started) == {'case', 'event', 'method', 'repeat'}
        assert started['event'] == 'started'
        assert set(finished) == {'event', 'record'} and finished['event'] == 'finished'
        record = finished['record']
        key = identity(fit)
        assert identity(started) == identity(starts[index]) == identity(record) == key
        assert key not in seen
        seen.add(key)
        assert set(record) <= set(fit), key
        assert canonical(record) == canonical({key: fit[key] for key in record}), identity(fit)
        assert record['status'] == 'converged' and record['error'] is None
        record_fields.update(record)
        final_only_fields.update(set(fit) - set(record))
    assert len(seen) == 264
    report.update(
        verified=True,
        complete_archive_sha256_verified=True,
        zip_crc_verified_members=21,
        artifact_manifest_verified_files=20,
        frozen_scientific_source_files_verified=5,
        bundle_sha256_verified=True,
        attempt_journal_sha256=digest(journal_raw),
        attempt_journal_bytes=len(journal_raw),
        attempt_journal_records=len(journal),
        started_finished_pairs=264,
        unique_attempt_identities=len(seen),
        every_original_finished_record_matches_final_result=True,
        journal_order_matches_final_result_order=True,
        journal_record_fields=sorted(record_fields),
        final_result_only_fields=sorted(final_only_fields),
        all_original_statuses_converged=True,
        trace_rows=sum(len(fit['trace']) for fit in fits),
        cases=sorted({key[0] for key in seen}),
        methods=sorted({key[2] for key in seen}),
        members={name: {'bytes':len(value),'sha256':digest(value)} for name,value in data.items()},
    )
    DEST.mkdir(exist_ok=False)
    for name, value in data.items():
        path = DEST / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        assert path.read_bytes() == value
    report['materialized_directory'] = str(DEST)
    report['materialized_members_byte_verified'] = len(data)
    report['verifier_source_sha256'] = digest(Path(__file__).read_bytes())
    publication = publish('CE_DUAL_EDIT_COMPLETE_ARCHIVE_AND_JOURNAL_VERIFICATION.json', report)
    print(json.dumps({'verification': publication, 'verified': True, 'members': 21, 'journal_records': 528, 'matched_fits': 264, 'trace_rows': report['trace_rows']}))
except Exception:
    failure = dict(report, verified=False, error=traceback.format_exc())
    print(json.dumps({'verification_failure': publish('CE_DUAL_EDIT_COMPLETE_ARCHIVE_VERIFICATION_FAILURE.json', failure)}))
    raise
