"""Read-only byte/metadata audit. Does not import, parse, or execute Rust.

This checks the delivered proposal against its frozen source copies and original
dependency bodies. Semantic conclusions are separately documented in REVIEW_ZH.md.
No Git process, patch application, candidate call, or network operation is used.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import tarfile
from pathlib import Path, PurePosixPath

SOURCE = Path('/workspace/scratch/29c21622cfa1/runtime_hia_objective_full_context_v1')
OUT = Path(__file__).resolve().parent
STATE = 'codex-rs/hepta-agentd/src/state.rs'


def identity(path: Path) -> dict:
    data = path.read_bytes()
    return {
        'path': str(path), 'bytes': len(data),
        'sha256': hashlib.sha256(data).hexdigest(),
        'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest(),
    }


def relative_path(name: str) -> Path:
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts:
        raise ValueError('unexpected nonlocal member path')
    return SOURCE.joinpath(*p.parts)


def write_new(name: str, value: object) -> None:
    data = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()
    with (OUT / name).open('xb') as f:
        f.write(data)
        f.flush()


def main() -> None:
    checks: list[dict] = []
    before: dict[str, dict] = {}

    def check(label: str, ok: bool, **evidence: object) -> None:
        checks.append({'label': label, 'passed': bool(ok), **evidence})

    delivery_path = SOURCE / 'DELIVERY_MANIFEST.json'
    delivery = json.loads(delivery_path.read_bytes())
    check('delivery_manifest_expected_schema', delivery['schema'] == 'ndu.objective.full-context-delivery.v1', actual=delivery['schema'])
    seen: set[str] = set()
    total = 0
    for entry in delivery['files']:
        name = entry['path']
        p = relative_path(name)
        got = identity(p)
        before[name] = got
        total += got['bytes']
        check('delivery_member', name not in seen and got['bytes'] == entry['bytes'] and got['sha256'] == entry['sha256'], relative_path=name, actual=got, expected=entry)
        seen.add(name)
    check('delivery_complete_count_and_bytes', len(seen) == delivery['count'] == 73 and total == delivery['total_bytes'] == 1041594, count=len(seen), total_bytes=total)

    archive_path = SOURCE / 'originals/candidate-source-3bbfb27ed261.tar.gz'
    tar_members = []
    with tarfile.open(archive_path, 'r:gz') as t:
        for member in t.getmembers():
            if not member.isfile() or member.size > 1000000:
                raise ValueError('unexpected candidate archive member')
            name = member.name
            local = relative_path('candidate/' + name)
            body = t.extractfile(member).read()
            local_body = local.read_bytes()
            tar_members.append(name)
            check('candidate_equals_archived_bytes', body == local_body and len(body) == member.size, relative_path=name, bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
    actual_candidate_names = sorted(str(p.relative_to(SOURCE / 'candidate')) for p in (SOURCE / 'candidate').rglob('*') if p.is_file())
    check('candidate_archive_full_member_set', sorted(tar_members) == actual_candidate_names and len(tar_members) == 17 and len(set(tar_members)) == 17, members=actual_candidate_names)

    baseline = json.loads((SOURCE / 'originals/PINNED_BASELINE_BLOBS.json').read_bytes())
    check('baseline_commit', baseline['base_commit'] == '9f1ae4287ce04762858634d5551618aa94c6cfb4')
    for row in baseline['files']:
        got = identity(relative_path('baseline_reverse/' + row['path']))
        check('fixed_baseline_body', got['bytes'] == row['bytes'] and got['sha256'] == row['sha256'] and got['git_blob_sha1'] == row['git_blob_sha'], relative_path=row['path'], actual=got)
    check('baseline_member_count', len(baseline['files']) == 10)

    dependencies = json.loads((SOURCE / 'DEPENDENCY_ADMISSION.complete.json').read_bytes())
    for row in dependencies['indexes']:
        got = identity(Path(row['path']))
        check('original_dependency_index', all(got[k] == row[k] for k in ('bytes', 'sha256', 'git_blob_sha1')), actual=got)
    for row in dependencies['members']:
        got = identity(relative_path(row['path']))
        original = Path(row['source_path']).read_bytes()
        check('fixed_dependency_complete_bytes', all(got[k] == row[k] for k in ('bytes', 'sha256', 'git_blob_sha1')) and relative_path(row['path']).read_bytes() == original, actual=got, source_path=row['source_path'])
    check('dependency_member_count', len(dependencies['members']) == 6)

    proposal = json.loads((SOURCE / 'PROPOSED_SOURCE_MANIFEST.json').read_bytes())
    for kind in ('original', 'proposed', 'patch'):
        row = proposal[kind]
        got = identity(relative_path(row['path']))
        check('proposal_manifest_member', all(got[k] == row[k] for k in ('bytes', 'sha256', 'git_blob_sha1')), kind=kind, actual=got)
    original = relative_path('candidate/' + STATE).read_text()
    proposed = relative_path('proposed_minimal/' + STATE).read_text()
    diff = ''.join(difflib.unified_diff(original.splitlines(keepends=True), proposed.splitlines(keepends=True), fromfile='a/' + STATE, tofile='b/' + STATE))
    check('exact_candidate_to_proposed_diff', diff.encode() == (SOURCE / 'MINIMAL_NEW_RUN_CLEANUP.patch').read_bytes())
    start = '                let context_now_ms = now_ms.max(crate::authbus_ingress::now_ms()?);\n'
    replacement = '                // Keep the real post-start clock and all attachment checks.\n'
    end = '                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {\n'
    a = original.index(start)
    b = proposed.index(replacement)
    a_end = original.index(end, a)
    b_end = proposed.index(end, b)
    check('unchanged_prefix_and_success_finalizer_suffix', original[:a] == proposed[:b] and original[a_end:] == proposed[b_end:])
    edited = proposed[b:b_end]
    check('one_locked_synchronous_edit', '.await' not in edited and 'spawn(' not in edited and 'self.runs.lock' not in edited and 'self.runtime.lock' not in edited, annotation='Textual edit-scope check, not a concurrency or Rust compilation test.')
    check('cleanup_guard_and_revisions', 'if !admitted.idempotent {' in edited and '&admitted.run_id,\n                                    admitted.revision,' in edited and '.remove_closed_run(&admitted.run_id, cancelled.revision)' in edited)
    check('primary_error_return_and_cleanup_diagnostic', 'return Err(source);' in edited and edited.count('{source:?}') == 2 and 'source: Box' not in edited, annotation='Cleanup error preserves primary only as diagnostic text; typed primary recovery not asserted.')

    after_changed = []
    for name, old in before.items():
        if identity(relative_path(name)) != old:
            after_changed.append(name)
    check('all_delivery_members_unchanged_after_read', not after_changed, changed=after_changed)
    result = {
        'schema': 'ndu.objective.cleanup-independent-byte-review.v1',
        'scope': 'One read-only stdlib identity/difference audit, not independent Rust experiments.',
        'source_root': str(SOURCE),
        'source_delivery_manifest': identity(delivery_path),
        'passed': all(c['passed'] for c in checks),
        'check_count': len(checks),
        'delivery_files': 73, 'candidate_archived_files': 17,
        'baseline_files': 10, 'fixed_dependencies': 6,
        'checks': checks,
        'candidate_imports_or_calls': 0, 'rust_compilation_or_tests': 0,
        'git_commands_or_writes': 0, 'remote_calls': 0,
    }
    write_new('IDENTITY_CHECKS.json', result)
    print(json.dumps({'passed': result['passed'], 'metadata_checks': len(checks), 'report': identity(OUT / 'IDENTITY_CHECKS.json')}, ensure_ascii=False))
    if not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
