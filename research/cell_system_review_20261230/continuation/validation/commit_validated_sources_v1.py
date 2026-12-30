"""Create dependency-ordered review commits from the exact finalized source set."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / 'research/cell_system_review_20261230/continuation/validation/evidence'
EXPECTED_BASE = '4c77ede5f70bc23f1ac4ccc052e1a6bff88fc6c0'


def git(*args, data=None):
    return subprocess.check_output(['git', *args], cwd=ROOT, input=data)


def paths(package, names):
    return [f'codex-rs/hepta-{package}/src/{name}' for name in names]


def stage_view(path, excluded):
    text = (ROOT / path).read_text()
    selected = ''.join(line for line in text.splitlines(keepends=True)
                       if not any(line.startswith(prefix) for prefix in excluded))
    blob = git('hash-object', '-w', '--stdin', data=selected.encode()).decode().strip()
    git('update-index', '--add', '--cacheinfo', f'100644,{blob},{path}')


assert git('rev-parse', 'HEAD').decode().strip() == EXPECTED_BASE
assert subprocess.run(['git', 'diff', '--cached', '--quiet'], cwd=ROOT).returncode == 0
finalized = json.loads((EVIDENCE / 'FINALIZE_RESULT_V3.json').read_text())
assert finalized['exit_code'] == 0 and finalized['baseline_unchanged']
assert not finalized['additional_changed_paths'], 'review additional lint changes first'
for name, row in finalized['post_format_sources'].items():
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == row['sha256'], name
agentd_lib = 'codex-rs/hepta-agentd/src/lib.rs'
successor_lines = ['mod terminal_head_successor;', 'pub use terminal_head_successor::']
groups = [
    ('Add bounded Q56 renewal dynamics to the typed Cell kernel',
     paths('neuron', ['lib.rs', 'hcsn_renewal.rs', 'hcsn_renewal_math.rs', 'hcsn_renewal_tests.rs']), None),
    ('Verify renewal checkpoints across independent process recovery',
     paths('neuron', ['cell_temporal_journal_tests.rs', 'cell_hcsn_journal_tests.rs', 'cell_hcsn_process_tests.rs']), None),
    ('Fit terminal bias updates only to observed action outcomes',
     paths('bellman-operator', ['owner_terminal.rs']) + paths('intelligence', ['lib.rs', 'observed_action_bias.rs', 'observed_action_bias_tests.rs']), None),
    ('Decode canonical Cell compatibility bundles with bounded strict parsing',
     paths('learning-artifacts', ['lib.rs', 'cell_bundle.rs', 'cell_bundle_codec.rs', 'cell_bundle_codec_tests.rs']), None),
    ('Connect metered terminal-head proposals to original Cell fences',
     ['codex-rs/hepta-agentd/BUILD.bazel'] + paths('agentd', ['terminal_head_binding.rs', 'terminal_head_meter.rs',
         'terminal_head_meter_tests.rs', 'terminal_head_update.rs', 'terminal_head_update_test_support.rs', 'terminal_head_update_tests.rs']),
     ['pub mod terminal_head_publication;', *successor_lines]),
    ('Publish and revalidate learned heads through the existing artifact owner',
     paths('agentd', ['terminal_head_publication.rs', 'terminal_head_publication_test_support.rs', 'terminal_head_publication_tests.rs']),
     successor_lines),
    ('Compose single-head successors from one exact artifact cohort',
     paths('agentd', ['terminal_head_source_profiles.rs', 'terminal_head_successor.rs', 'terminal_head_successor_test_support.rs',
         'terminal_head_successor_tests.rs', 'terminal_head_successor_publication_tests.rs']), []),
]
receipt = {'schema': 'hepta.cell.validated-source-commits.v1', 'base': EXPECTED_BASE,
           'validation_result_sha256': finalized['validation_result_sha256'], 'commits': []}
for message, names, excludes in groups:
    git('add', '--', *names)
    if excludes is not None:
        stage_view(agentd_lib, excludes)
    git('diff', '--cached', '--check')
    git('commit', '-m', message)
    commit = git('rev-parse', 'HEAD').decode().strip()
    changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', commit).decode().splitlines()
    assert set(changed) <= set(names) | ({agentd_lib} if excludes is not None else set())
    receipt['commits'].append({'sha': commit, 'message': message, 'paths': changed})
    (EVIDENCE / 'SOURCE_COMMITS_V1.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'commit': commit, 'message': message, 'files': len(changed)}), flush=True)
assert subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', *finalized['post_format_sources']], cwd=ROOT).returncode == 0
receipt['head'] = git('rev-parse', 'HEAD').decode().strip()
receipt['tree'] = git('rev-parse', 'HEAD^{tree}').decode().strip()
(EVIDENCE / 'SOURCE_COMMITS_V1.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'head': receipt['head'], 'tree': receipt['tree'], 'commits': len(receipt['commits'])}), flush=True)
