"""Read-only source checks for the frozen v4 lock-admission candidate.

This program does not compile, execute, format, or modify Rust sources.
Its output is evidence for source review, not a Rust test result.
"""

import datetime
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path('/workspace/scratch/222d543d0b06')
CORE = ROOT / 'provider-budget-v4'
CANDIDATE = ROOT / 'provider-budget-v4-lock'
VALIDATION = ROOT / 'provider-budget-v4-validation'
OUTPUT = ROOT / 'lock-peer-review'
PREFIX = Path('codex-rs/hepta-agentd/src')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_remove(text, addition):
    assert text.count(addition) == 1
    return text.replace(addition, '', 1)


identity_path = VALIDATION / 'SOURCE_IDENTITY_V4_LOCK.json'
identity_raw = identity_path.read_bytes()
identity = json.loads(identity_raw)
checks = []
for relative, expected in identity['files'].items():
    raw = (CANDIDATE / relative).read_bytes()
    entry = {
        'path': relative, 'bytes': len(raw), 'sha256': sha(raw),
        'matches_declared_identity': len(raw) == expected['bytes'] and sha(raw) == expected['sha256'],
    }
    assert entry['matches_declared_identity']
    checks.append(entry)

core_state = (CORE / PREFIX / 'state.rs').read_text()
candidate_state = (CANDIDATE / PREFIX / 'state.rs').read_text()
admission = (CANDIDATE / PREFIX / 'state_canonical_admission.rs').read_text()
start = '        let policy_now = self.require_current_run_start(record)?;'
core_start = core_state.index(start)
new_start = admission.index(start)
core_body = core_state[core_start:core_state.index('\n    }\n', core_start)]
candidate_body = admission[new_start:admission.index('\n    }\n', new_start)]
observer = '                #[cfg(test)]\n                test_support::observe_wait(self, &prepared, authenticated_intuition.as_ref());\n'
assert candidate_body.count(observer) == 1
assert checked_remove(candidate_body, observer) == core_body
assert len(core_body.encode()) == 5517
assert sha(core_body.encode()) == 'b91b76815c6efd8e837b9f4b27caa97508ab8bafeb201ce593d6fe7bfe702e35'

reconstructed = candidate_state
for addition in [
    '#[path = "state_canonical_admission.rs"]\nmod canonical_admission;\n\n#[cfg(test)]\npub(crate) use canonical_admission::test_support as canonical_admission_test_support;\n\n',
    '    #[cfg(test)]\n    canonical_admission_wait: Mutex<Option<canonical_admission_test_support::WaitObserver>>,\n',
    '            #[cfg(test)]\n            canonical_admission_wait: Mutex::new(None),\n',
]:
    reconstructed = checked_remove(reconstructed, addition)
call = '''        self.admit_prepared_canonical_intelligence(
            record,
            intuition_product,
            intuition_request,
            episode_id,
            run_snapshot_digest,
            outcome,
        )'''
assert reconstructed.count(call) == 1
reconstructed = reconstructed.replace(call, core_body, 1)
assert reconstructed == core_state

core_product = (CORE / PREFIX / 'intelligence_product.rs').read_text()
candidate_product = (CANDIDATE / PREFIX / 'intelligence_product.rs').read_text()
exports = '#[cfg(test)]\npub(crate) use tests::PreparedPublishedFixture;\n#[cfg(test)]\npub(crate) use tests::prepare_published_fixture;\n\n'
assert checked_remove(candidate_product, exports) == core_product

core_fixture = (CORE / PREFIX / 'intelligence_product_tests.rs').read_text()
candidate_fixture = (CANDIDATE / PREFIX / 'intelligence_product_tests.rs').read_text()
fixture_start = '    let objective = admit_and_compile_objective_v1(&envelope, &profile, &objective_context)'
fixture_end = '\n}\n\n#[cfg(feature = "qualification-legacy-learning-write")]'
old_start = core_fixture.index(fixture_start)
new_start = candidate_fixture.index(fixture_start)
old_fixture_body = core_fixture[old_start:core_fixture.index(fixture_end, old_start)]
new_fixture_body = candidate_fixture[new_start:candidate_fixture.index(fixture_end, new_start)]
for new, old in [
    ('generation(body_generation)', 'generation(7)'),
    ('policy_generation: body_generation,', 'policy_generation: 7,'),
    ('generation: body_generation,', 'generation: 7,'),
    ('        authority_epoch,', '        authority_epoch: 11,'),
    ('decision_id: run_id.clone(),', 'decision_id: id("run:agentd-intelligence"),'),
    ('            run_id,', '            run_id: id("run:agentd-intelligence"),'),
]:
    assert new in new_fixture_body
    new_fixture_body = new_fixture_body.replace(new, old)
assert new_fixture_body == old_fixture_body

patch_path = VALIDATION / 'provider-budget-v4-lock-regression.patch'
patch_raw = patch_path.read_bytes()
assert sha(patch_raw) == identity['patch']['sha256']
assert len(patch_raw) == identity['patch']['bytes']
status = subprocess.check_output(['git', '-C', str(CANDIDATE), 'status', '--porcelain'], text=True)
assert status == ''
head = subprocess.check_output(['git', '-C', str(CANDIDATE), 'rev-parse', 'HEAD'], text=True).strip()

result = {
    'schema': 'hepta.cell.lock-peer-source-checks.v1',
    'checked_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'candidate_root': str(CANDIDATE),
    'synthetic_local_head': head,
    'identity': {'path': str(identity_path), 'bytes': len(identity_raw), 'sha256': sha(identity_raw)},
    'patch': {'path': str(patch_path), 'bytes': len(patch_raw), 'sha256': sha(patch_raw)},
    'files': checks,
    'production_body': {
        'bytes_excluding_terminal_newline': len(core_body.encode()), 'sha256': sha(core_body.encode()),
        'exact_after_removing_single_cfg_test_observation': True,
        'whole_state_reverse_transform_equals_core': True,
        'intelligence_product_only_adds_cfg_test_exports': True,
        'existing_fixture_body_exact_at_its_original_default_bindings': True,
    },
    'candidate_git_status_clean': True,
    'rust_commands_run': 0,
    'candidate_files_modified': 0,
    'network_calls': 0,
    'test_pass_claim': False,
}
OUTPUT.mkdir(exist_ok=True)
(OUTPUT / 'SOURCE_CHECKS.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'source_checks': str(OUTPUT / 'SOURCE_CHECKS.json'), 'all_source_checks_passed': True, 'rust_commands_run': 0}))
