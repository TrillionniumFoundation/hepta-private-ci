"""Read only original/proposed bytes; emit exact static diffs and identity metadata."""
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1/batch_06_modal_training_chain_9b849')
PINS = {
    'codex-rs/hepta-agentd/src/cognitive_ranker.rs': 'cd0a1860b11c33c152b3d59ad331c3bb311924fc',
    'codex-rs/hepta-agentd/src/cognitive_context.rs': '3fc00b99c1f4a63e35712b4307f782179c815471',
    'codex-rs/hepta-agentd/src/cognitive_ranker_tests.rs': 'c15d62fce8609e13f1784d52532b7ed41b43a3ae',
}
def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
diffs = []
rows = []
for path, pin in PINS.items():
    old = (ROOT/'source'/path).read_bytes()
    new = (ROOT/'PROPOSED'/path).read_bytes()
    assert blob(old) == pin
    assert old != new and new.endswith(b'\n')
    delta = ''.join(difflib.unified_diff(old.decode().splitlines(keepends=True), new.decode().splitlines(keepends=True), fromfile='a/'+path, tofile='b/'+path, n=5))
    diffs.append(delta)
    rows.append({'path': path, 'original_git_blob': pin, 'original_bytes': len(old), 'proposed_git_blob': blob(new), 'proposed_sha256': hashlib.sha256(new).hexdigest(), 'proposed_bytes': len(new), 'proposed_lines': len(new.splitlines()), 'status': 'static_proposal_only_not_compiled_or_tested'})
patch = ''.join(diffs)
(ROOT/'PROPOSED_METRIC_FIX.patch').write_text(patch, encoding='utf-8')
(ROOT/'PROPOSED_METRIC_FIX.json').write_text(json.dumps({
    'schema': 'hepta.audit.static-correctness-proposal.v1',
    'base_commit': '9b849ab60cb26677831b3fcac409317093e9585e',
    'finding': 'Policy-only context revalidation calls rank(empty), inflating rankings_applied and degrading the unsupported-abstention ratio.',
    'change': 'Use a dedicated private current-policy observation with unchanged generation and CURRENT-cache gates; preserve all rank work and state transitions.',
    'validation_proposed': ['Dedicated current-policy observation leaves ranking metrics unchanged and retains generation/current-view/reload fences.', 'Existing actual SQLite cognitive-context read increments rankings_applied exactly once.'],
    'files': rows, 'patch_git_blob': blob(patch.encode()), 'patch_bytes': len(patch.encode()),
    'rust_compiled': False, 'tests_executed': False, 'scientific_source_changed': False, 'git_ref_updated': False,
}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print(json.dumps({'files': rows, 'patch_git_blob': blob(patch.encode()), 'patch_bytes': len(patch.encode()), 'rust_compiled': False, 'tests_executed': False}, ensure_ascii=False))
