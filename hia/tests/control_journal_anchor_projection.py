"""Restore the complete original store using reviewed source-edit inverses."""
import hashlib
import json
from prompt_portfolio_selection_repo import checked_row, track


def admit(root, fixture, report):
    manifest_path = fixture / 'manifest.json'
    track(report, manifest_path)
    manifest = json.loads(manifest_path.read_bytes())
    relative = 'codex-rs/hepta-control-plane/src/planner_journal_store.rs'
    original = checked_row(root, manifest['files'][relative], report).read_bytes()
    current = root / relative
    track(report, current)
    raw = current.read_bytes()
    projection_path = fixture / 'store-default-projection.json'
    track(report, projection_path)
    projection = json.loads(projection_path.read_bytes())
    assert projection['schema'] == 'codex.hia.control-journal-anchor-default-projection.v1'
    assert projection['source_path'] == relative
    assert hashlib.sha256(raw).hexdigest() == projection['current_sha256']
    assert hashlib.sha256(original).hexdigest() == projection['original_sha256']
    lines = raw.decode().splitlines(keepends=True)
    restored = []
    cursor = 0
    for edit in projection['edits']:
        start, end = edit['current_start'], edit['current_end']
        assert cursor <= start <= end <= len(lines)
        assert ''.join(lines[start:end]) == edit['current_text']
        restored.extend(lines[cursor:start])
        restored.append(edit['original_text'])
        cursor = end
    restored.extend(lines[cursor:])
    assert ''.join(restored).encode() == original
    tests_path = 'codex-rs/hepta-control-plane/src/planner_journal_store_tests.rs'
    tests = root / tests_path
    track(report, tests)
    assert tests.read_bytes() == checked_row(root, manifest['files'][tests_path], report).read_bytes()
    report['anchor_complete_default_projection_equal'] = True
    report['anchor_complete_original_store_tests_unchanged'] = True
