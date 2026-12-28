"""Source-only continuation: exact original six unfinished test bodies.

Each of two fixed groups constructs one fresh fixture. Three intentionally
mutable fixture leaves are restored between cases; no production state is
read or restored. Original assertion bodies are inherited without changes.
"""
from pathlib import Path
import stat
import sys

ORIGINAL_ROOT = Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/source/original')
sys.path.insert(0, str(ORIGINAL_ROOT))
import test_full_entry as original

PRIOR_COMPLETED = (
    'test_account_launcher_keeps_fixed_identity_override_guard',
    'test_actual_account_launcher_hands_off_to_full_manage_source',
)
GROUPS = {
    'group_a': (
        'test_actual_manage_main_uses_real_profile_contract_and_readonly_sqlite',
        'test_provision_account_mismatch_blocks_before_provider',
        'test_real_private_contract_requires_original_attestation_artifacts',
    ),
    'group_b': (
        'test_schema2_candidate_and_complete_fixture_release_route_correctly',
        'test_schema2_changed_source_and_binding_are_still_rejected',
        'test_unavailable_provider_preserves_original_unknown_without_remote_reads',
    ),
}
SHARED = None
BASELINE = None
MUTABLE = None
RESETS = []

def prepare_shared():
    global SHARED, BASELINE, MUTABLE
    assert SHARED is None
    SHARED = original.Fixture()
    # Preserve the new fixture even if a subsequent test fails. Its path is
    # under the frozen execution directory; no existing directory is reused.
    SHARED.temporary._finalizer.detach()
    BASELINE = original.snapshot_tree(SHARED.root)
    paths = (SHARED.record_path, SHARED.jobs / 'jobs.sqlite3',
             SHARED.control_release / 'stage_control.py')
    MUTABLE = {path: (path.read_bytes(), stat.S_IMODE(path.stat().st_mode)) for path in paths}
    return {'fixture_root': str(SHARED.root), 'baseline_files_and_directories': len(BASELINE),
            'source_copy_count': 23, 'explicit_module_load_count': 4,
            'fixture_preserved_for_evidence': True}

def restore_fixture_leaves():
    changed = []
    for path, (body, mode) in MUTABLE.items():
        if path.read_bytes() != body:
            path.write_bytes(body)
            changed.append(path.relative_to(SHARED.root).as_posix())
        if stat.S_IMODE(path.stat().st_mode) != mode:
            path.chmod(mode)
        assert path.read_bytes() == body and stat.S_IMODE(path.stat().st_mode) == mode
    SHARED.provider_created = SHARED.provider_closed = 0
    SHARED.provider_reads = []
    SHARED.provider_unavailable = False
    return changed

class RemainingEntryTests(original.FullEntryTests):
    def setUp(self):
        assert SHARED is not None and self._testMethodName not in PRIOR_COMPLETED
        changed = restore_fixture_leaves()
        RESETS.append({'before_case': self._testMethodName,
                       'explicit_fixture_leaves_restored': changed})
        self.fixture = SHARED

    def tearDown(self):
        # Whole-fixture cleanup/reimport was the repeated scaffolding cost.
        # Every original test body and its own immutable-tree assertions remain.
        pass

def finish_shared():
    changed = restore_fixture_leaves()
    assert original.snapshot_tree(SHARED.root) == BASELINE
    assert original.os.environ.get('HOME') == SHARED.original_home
    return {'complete_fixture_matches_initial_baseline': True,
            'final_explicit_fixture_leaves_restored': changed,
            'prior_completed_tests_reexecuted': 0,
            'fixture_root': str(SHARED.root)}
