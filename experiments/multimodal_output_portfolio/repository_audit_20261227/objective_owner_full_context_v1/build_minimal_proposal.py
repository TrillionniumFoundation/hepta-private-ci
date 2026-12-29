"""Construct a source-only proposal from the exact restored candidate.

This script performs byte identity and patch checks only. It never imports,
compiles, tests, or runs candidate Rust, and never reads or updates Git refs.
"""
from pathlib import Path
import difflib
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
PREFIX = Path('codex-rs/hepta-agentd/src')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    assert path.read_bytes() == raw


def json_create(path, value):
    create(path, (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode())


candidate = ROOT / 'candidate' / PREFIX / 'state.rs'
original = candidate.read_bytes()
assert hashlib.sha256(original).hexdigest() == '9980595aac1ced8a7227235c4dc201e1eb25e944e1c1b777c36b17d2fdd3568a'
text = original.decode()
start_marker = '                let context_now_ms = now_ms.max(crate::authbus_ingress::now_ms()?);\n'
end_marker = '                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {\n'
assert text.count(start_marker) == 1
start = text.index(start_marker)
end = text.index(end_marker, start)
old = text[start:end]
assert old.endswith('                    .map_err(run_error)?;\n')
assert old.count('let run_receipt = runs') == 1
inner = old.replace('let run_receipt = runs', 'runs', 1)
inner = inner[:-len('                    .map_err(run_error)?;\n')] + '                    .map_err(run_error)\n'
inner = inner.replace(start_marker, start_marker + '                cleanup_now_ms = context_now_ms;\n', 1)
indented = ''.join('    ' + line if line.strip() else line for line in inner.splitlines(keepends=True))
replacement = '''                // Keep the real post-start clock and all attachment checks.
                // Only a fresh insertion may be compensated under this same lock.
                let mut cleanup_now_ms = now_ms;
                let context_result: Result<RunReceipt, AgentdError> = (|| {
''' + indented + '''                })();
                let run_receipt = match context_result {
                    Ok(receipt) => receipt,
                    Err(source) => {
                        if !admitted.idempotent {
                            // A failed new attachment is still revision 1. The
                            // only post-mutation failure would be 1 + 1 overflow.
                            // If the clock read failed, use the last real reading
                            // solely to cancel; never use it to grant admission.
                            let (disposition, cancelled) = runs
                                .cancel_run(
                                    cleanup_now_ms,
                                    &admitted.run_id,
                                    admitted.revision,
                                    "canonical_context_admission_failed",
                                )
                                .map_err(|cleanup| {
                                    AgentdError::Protocol(format!(
                                        "canonical context admission failed: {source:?}; new-run cancellation failed: {cleanup:?}; start receipt: {admitted:?}"
                                    ))
                                })?;
                            let removed = runs
                                .remove_closed_run(&admitted.run_id, cancelled.revision)
                                .map_err(|cleanup| {
                                    AgentdError::Protocol(format!(
                                        "canonical context admission failed: {source:?}; new-run removal failed: {cleanup:?}; cancellation receipt: {cancelled:?}; start receipt: {admitted:?}"
                                    ))
                                })?;
                            // This diagnostic is not a durable receipt store.
                            // The original primary error and policy receipt keep
                            // their existing return path when cleanup succeeds.
                            tracing::warn!(
                                start_receipt = ?admitted,
                                cancellation_disposition = ?disposition,
                                cancellation_receipt = ?cancelled,
                                removal_receipt = ?removed,
                                "unpublished canonical run insertion compensated"
                            );
                        }
                        return Err(source);
                    }
                };
'''
proposed = (text[:start] + replacement + text[end:]).encode()
destination = ROOT / 'proposed_minimal' / PREFIX / 'state.rs'
create(destination, proposed)
patch = ''.join(difflib.unified_diff(text.splitlines(keepends=True), proposed.decode().splitlines(keepends=True),
                                   fromfile='a/' + str(PREFIX / 'state.rs'),
                                   tofile='b/' + str(PREFIX / 'state.rs')))
create(ROOT / 'MINIMAL_NEW_RUN_CLEANUP.patch', patch.encode())

# These checks establish exact edit scope, not Rust compilation or behavior.
new_text = proposed.decode()
checks = [
    {'name': 'unchanged_prefix_before_original_post_start_clock', 'passed': proposed[:start] == original[:start]},
    {'name': 'unchanged_success_and_finalizer_suffix', 'passed': new_text.endswith(text[end:])},
    {'name': 'original_second_clock_expression_retained_once', 'passed': new_text.count(start_marker.strip()) == 1},
    {'name': 'original_context_body_retained_except_result_binding_and_clock_capture',
     'passed': indented.replace('    ', '', 1) != '' and inner.replace('                cleanup_now_ms = context_now_ms;\n', '', 1).replace('                runs\n', '                let run_receipt = runs\n', 1).replace('                    .map_err(run_error)\n', '                    .map_err(run_error)?;\n', 1) == old},
    {'name': 'cleanup_guard_is_only_non_idempotent_start', 'passed': 'if !admitted.idempotent {' in replacement},
    {'name': 'existing_cancel_api_and_expected_revision', 'passed': '.cancel_run(' in replacement and 'admitted.revision,' in replacement},
    {'name': 'existing_remove_api_uses_returned_cancel_revision', 'passed': '.remove_closed_run(&admitted.run_id, cancelled.revision)' in replacement},
    {'name': 'cleanup_success_preserves_original_primary_error', 'passed': 'return Err(source);' in replacement},
    {'name': 'no_await_or_spawn_in_added_locked_region', 'passed': '.await' not in replacement and 'spawn' not in replacement},
    {'name': 'original_candidate_unchanged', 'passed': candidate.read_bytes() == original},
]
assert all(x['passed'] for x in checks)
json_create(ROOT / 'PROPOSED_SOURCE_MANIFEST.json', {
    'schema': 'ndu.objective.new-run-cleanup-source-only.v1',
    'base_commit': '9f1ae4287ce04762858634d5551618aa94c6cfb4',
    'candidate_patch_sha256': '3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c',
    'original': {'path': str(candidate.relative_to(ROOT)), **identity(original)},
    'proposed': {'path': str(destination.relative_to(ROOT)), **identity(proposed)},
    'patch': {'path': 'MINIMAL_NEW_RUN_CLEANUP.patch', **identity(patch.encode())},
    'checks': checks,
    'rust_compilation': 0, 'rust_tests': 0, 'candidate_execution': 0, 'git_ref_writes': 0,
    'scope': 'Only the new canonical run insertion when the second clock or attach_context fails; not a general admission transaction.',
    'remaining': ['post-attach policy-binding failure', 'preexisting idempotent run', 'compatibility prepare_and_admit', 'whole-preparation budget'],
    'receipt_limit': 'tracing warning is a best-effort diagnostic; no new durable cleanup-receipt contract is claimed.',
})
print(json.dumps({'passed': True, 'source_only_checks': len(checks), 'proposal': identity(proposed),
                  'patch': identity(patch.encode()), 'rust_execution': 0}, sort_keys=True))
