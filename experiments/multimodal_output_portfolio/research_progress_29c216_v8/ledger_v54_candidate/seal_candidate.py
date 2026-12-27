"""Read-only metadata verification and create-only handoff in this directory."""
from pathlib import Path
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
CANONICAL = Path('/workspace/scratch/29c21622cfa1/repo_audit_research_blockers_v54_candidate_v1')
SHARED = Path('/workspace/scratch/29c21622cfa1/hepta-private-ci/experiments/multimodal_output_portfolio/RESEARCH_BLOCKERS_20261225.json')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def obj(name):
    return json.loads((ROOT / name).read_bytes())


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert (ROOT / name).read_bytes() == raw
    return pin(raw)


def main():
    original = (ROOT / 'ORIGINAL_V53.json').read_bytes()
    assert SHARED.read_bytes() == original
    assert pin(original) == {'bytes': 159479, 'sha256': 'a8e2e7aec12a7de74a1022590d966579a5ac4b279588eecb4647f21d59078073'}
    base, new = json.loads(original), obj('RESEARCH_BLOCKERS_20261225.v54.candidate.json')
    delta = obj('CHANGESET.json')
    assert len(base['items']) == 43 and len(new['items']) == 44
    assert len({x['id'] for x in new['items']}) == 44
    assert set(base) == set(new)
    amended = {x['id'] for x in delta['updated_items']}
    assert len(amended) == 12
    for old, row in zip(base['items'], new['items'][:43], strict=True):
        assert old['id'] == row['id']
        if old['id'] in amended:
            assert row['observed'].startswith(old['observed'] + '\nPost-v53 explicit update')
            assert row['evidence'][:len(old['evidence'])] == old['evidence']
            assert set(row) == set(old)
            for k in set(old) - {'status', 'observed', 'evidence'}:
                assert old[k] == row[k]
        else:
            assert old == row
    for k in ('base_main', 'latest_main_integrated', 'ci_observation', 'ci_observation_at_utc',
              'ci_observation_head', 'duration_reporting', 'scheduled_continuation_tasks_created',
              'twenty_hours_continuous_research_claimed'):
        assert base[k] == new[k]
    assert new['observed_at_utc'] is None and new['recorded_at_utc'] is None
    assert new['all_original_blockers_closed'] is False
    evidence = obj('EVIDENCE_PINS.json')['files']
    assert len(evidence) == 20
    for item in evidence.values():
        raw = (ROOT / item['snapshot']).read_bytes()
        assert pin(raw) == {k: item[k] for k in ('bytes', 'sha256')}
        assert Path(item['source_path']).read_bytes() == raw
    process = obj('BUILDER_PROCESS.json')
    assert process['exit_code'] == 0 and process['timed_out'] is False
    assert process['elapsed_seconds'] <= 55
    assert (ROOT / 'BUILDER_STDERR.original.txt').read_bytes() == b''
    assert len((ROOT / 'BUILDER_STDOUT.original.txt').read_bytes()) == process['stdout_bytes']
    validation = {
        'schema': 'repo-audit.ledger-v54-sealing.v1', 'status': 'PASS_METADATA_ONLY',
        'base_unchanged': pin(original), 'old_items_preserved': 43,
        'old_items_unchanged': 31, 'old_items_append_only_observation_evidence': 12,
        'candidate_items': 44, 'candidate_item_ids_unique': True,
        'evidence_snapshots_original_byte_equal': 20, 'top_level_key_set_unchanged': True,
        'shared_ledger_not_written': True, 'old_exit_and_other_item_fields_unchanged': True,
        'historic_CI_and_merge_fields_preserved_not_new_observations': True,
        'utc_headers_pending_root_finalization': True,
        'scientific_calls': 0, 'candidate_imports': 0, 'H_calls': 0, 'Git_operations': 0,
        'semantic_scope': '12 updated historical items and one added Poisson item; source metadata and prior independent reviews only',
    }
    save('VALIDATION.json', validation)
    files = []
    for path in sorted(ROOT.rglob('*')):
        if path.is_file():
            rel = path.relative_to(ROOT).as_posix()
            assert rel not in ('INDEX.json', 'HANDOFF.json')
            files.append({'path': rel, **pin(path.read_bytes())})
    index_pin = save('INDEX.json', {'schema': 'repo-audit.ledger-candidate-index.v1', 'files': files})
    handoff = {
        'schema': 'repo-audit.ledger-v54-handoff.v1',
        'status': 'LOCAL_REVIEW_CANDIDATE_NOT_PUBLISHED',
        'canonical_root': str(CANONICAL), 'physical_root': str(ROOT),
        'candidate': {'path': str(CANONICAL / 'RESEARCH_BLOCKERS_20261225.v54.candidate.json'),
                      **pin((ROOT / 'RESEARCH_BLOCKERS_20261225.v54.candidate.json').read_bytes())},
        'base': {'path': str(SHARED), **pin(original)},
        'index': {'path': str(CANONICAL / 'INDEX.json'), **index_pin, 'members': len(files)},
        'review': {'path': str(CANONICAL / 'README_ZH.md'), **pin((ROOT / 'README_ZH.md').read_bytes())},
        'old_items': 43, 'new_items': 44, 'updated_old_items': 12, 'unchanged_old_items': 31,
        'public_saved_evidence_snapshots': 20,
        'shared_tracker_changed': False, 'new_scientific_or_H_Git_calls': 0,
        'root_actions_required': ['Review and choose final v54 semantics',
                                 'Fill true final observed/recorded UTC and publication source in a separate final version',
                                 'Retain original v53/history and current source candidate',
                                 'Persist outside shm using root publication process'],
    }
    handoff_pin = save('HANDOFF.json', handoff)
    for path in ROOT.rglob('*'):
        if path.is_file():
            path.chmod(0o444)
    print(json.dumps({'status': 'SEALED_CANDIDATE', 'HANDOFF': handoff_pin,
                      'INDEX': index_pin, 'members': len(files)}, sort_keys=True))


if __name__ == '__main__':
    main()
