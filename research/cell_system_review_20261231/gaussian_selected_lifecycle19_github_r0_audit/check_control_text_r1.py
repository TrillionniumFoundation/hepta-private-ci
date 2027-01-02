"""Static text, AST, identity and shell-syntax checks; never import or run candidate/control code."""
import ast
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tomllib
import yaml

ROOT = Path(__file__).resolve().parent
CAP = ROOT / 'capsule'
OLD = ROOT / 'original_selection20'
checks = []


def check(value, label):
    checks.append(label)
    if not value:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def functions(text):
    lines = text.splitlines(True)
    return {n.name: ''.join(lines[n.lineno - 1:n.end_lineno])
            for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    (ROOT / name).write_bytes(raw)


plan = json.loads((CAP / 'PROTOCOL.json').read_text())
source = json.loads((CAP / 'SOURCE_CAPSULE.json').read_text())
manifest = json.loads((CAP / 'DELIVERY_MANIFEST.json').read_text())
prior = json.loads(Path('/tmp/hepta-a77714-gaussian-selected-lifecycle-r1/frozen_r1/PROSPECTIVE_NINETEEN_SOURCE_R1.json').read_text())
raw_prior_tests = json.loads(Path('/tmp/hepta-a77714-gaussian-selected-lifecycle-r1/frozen_r1/EXACT_SEVENTEEN_AUTHORED_TESTS_R1.json').read_text())
old_plan = json.loads((OLD / 'PROTOCOL.json').read_text())
check(plan['fixed_source_commit'] == '4ef693bc37ca94730c9626cc913f6c5f910d0e20', 'fixed actual R70')
check(plan['fixed_root_tree'] == '08d234ac86c313f14be117a427052af5ea646658', 'fixed root tree')
check(plan['fixed_codex_tree'] == '022fe35662772b313c134d01af571769340aa054', 'fixed Neuron dependency tree')
check(plan['source_capsule_sha256'] == sha((CAP / 'SOURCE_CAPSULE.json').read_bytes()), 'complete source capsule binding')
check(source['files'] == sorted(prior['files'], key=lambda r: r['path']), 'all nineteen exact R1 contents retained')
check('parent_directory' not in source['binding'], 'public source has no private authoring path')
check(len(source['before_files']) == 8 and len(source['absent_paths']) == 11, 'eight full parents and eleven absent paths')
check(len(plan['source_mutations']['allowed']) == 14 and len(plan['immutable_context_paths']) == 5,
      'fourteen mutable and five immutable installed paths')
for row in source['files'] + source['before_files']:
    data = row['content'].encode()
    check(len(data) == row['bytes'] and sha(data) == row['sha256'] and blob(data) == row['git_blob'],
          'exact complete source: ' + row['path'])
for row in manifest['files']:
    data = (CAP / row['name']).read_bytes()
    check(len(data) == row['bytes'] and sha(data) == row['sha256'] and blob(data) == row['git_blob'],
          'exact control manifest: ' + row['name'])
check({r['name'] for r in manifest['files']} | {'DELIVERY_MANIFEST.json'} == {p.name for p in CAP.iterdir()},
      'complete eleven-file control namespace')
for path in CAP.glob('*.py'):
    tree = ast.parse(path.read_text(), filename=path.name)
    check(not any(isinstance(n, ast.ImportFrom) and n.module == '__future__' for n in ast.walk(tree)),
          'Python AST and no future import: ' + path.name)

same, changed = {}, {}
for name in ['prepare_ci.py', 'launch_ci.py', 'qualify_ci.py', 'source_guard.py']:
    old_text, new_text = (OLD / name).read_text(), (CAP / name).read_text()
    a, b = functions(old_text), functions(new_text)
    same[name] = sorted(k for k in a.keys() & b.keys() if a[k] == b[k])
    changed[name] = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    (ROOT / (name + '.delta.patch')).write_text(''.join(difflib.unified_diff(
        old_text.splitlines(True), new_text.splitlines(True), fromfile='original/' + name, tofile='candidate/' + name)))
for name in ['observer_alarm', 'process_stat', 'group_snapshot', 'exited_without_reap',
             'signal_original_group', 'reap_only_after_observed_empty', 'cleanup_original', 'run']:
    check(name in same['qualify_ci.py'], 'original held-leader supervisor unchanged: ' + name)
for name in ['collect_tests', 'summary_matches', 'previous_junit_identity', 'verify_tools', 'file_digest',
             'pin_file', 'verify_products', 'tree_budget', 'execute', 'run_mutation', 'source_check']:
    check(name in same['qualify_ci.py'], 'original result/identity logic unchanged: ' + name)
check(changed['source_guard.py'] == ['prepare'], 'all original eleven source guard helpers unchanged')
check(same['launch_ci.py'] == ['bind_command_path'], 'original installed-tool PATH function unchanged')

tests = plan['required_tests']
check(tests == json.loads((CAP / 'EXPECTED_TESTS.json').read_text()), 'single exact test identity source')
check(len(tests) == len({(r['binary_id'], r['name']) for r in tests}) == 37, 'thirty-seven unique identities')
check(Counter(r['binary_id'] for r in tests) == {'codex-hepta-agentd': 17, 'codex-hepta-intelligence-eval': 20},
      'two exact library counts')
check([r for r in tests if r['binary_id'] == 'codex-hepta-intelligence-eval'] == old_plan['required_tests'],
      'all twenty actual original upstream identities unchanged')
check([r['name'] for r in tests if r['binary_id'] == 'codex-hepta-agentd'] ==
      raw_prior_tests['new_public_entry_lifecycle'] + raw_prior_tests['unchanged_structural'],
      'all seventeen frozen authored identities unchanged')
by_path = {row['path']: row['content'] for row in source['files']}
for group, filename in [('lifecycle_tests', 'gaussian_selected_input_lifecycle_tests.rs'),
                        ('tests', 'gaussian_selected_input_tests.rs')]:
    text = by_path['codex-rs/hepta-agentd/src/' + filename]
    names = ['gaussian_selected_input::' + group + '::' + name for name in re.findall(r'(?m)^fn (selected_\w+)\(', text)]
    check(set(names) == {r['name'] for r in tests if r['name'].startswith('gaussian_selected_input::' + group + '::')},
          'actual source test functions: ' + group)
    check('#[cfg(test)]\n#[path = "' + filename + '"]\nmod ' + group + ';' in
          by_path['codex-rs/hepta-agentd/src/gaussian_selected_input.rs'], 'real private test registration: ' + group)
expression = ' | '.join('test(=' + row['name'] + ')' for row in tests)
check(len(plan['commands']) == len(plan['command_order']) == 14 and set(plan['commands']) == set(plan['command_order']),
      'fourteen exact command names')
for label in ['build_library', 'list_selected', 'scoped_fix', 'scoped_clippy', 'selected_tests']:
    argv = plan['commands'][label]['argv']
    check([argv[i + 1] for i, v in enumerate(argv) if v == '-p'] == ['codex-hepta-agentd', 'codex-hepta-intelligence-eval'],
          'same explicit package roots: ' + label)
    check(all(x in argv for x in ['--locked', '--offline', '--no-default-features']), 'same compile feature contract: ' + label)
    check('--all-features' not in argv and '--features' not in argv, 'no added profile: ' + label)
    if '-E' in argv:
        check(argv[argv.index('-E') + 1] == expression, 'full exact expression: ' + label)
check('--no-deps' not in plan['commands']['metadata']['argv'], 'full metadata preserved')
test_args = plan['commands']['selected_tests']['argv']
check(test_args[:2] == ['just', 'test'] and test_args[test_args.index('--retries') + 1] == '0'
      and test_args[test_args.index('--test-threads') + 1] == '2', 'official just, retry zero, two threads')
check(plan['commands']['selected_tests']['timeout_seconds'] == 900, 'explicit bounded lifecycle test phase')

workflow_text = (CAP / 'gaussian-selected-lifecycle19-gate-r0.yml').read_text()
workflow = yaml.safe_load(workflow_text)
job = workflow['jobs']['fixed-source']
check(job['runs-on'] == 'ubuntu-24.04' and job['timeout-minutes'] == 240, 'original runner and total budget')
check('GAUSSIAN-SELECTED-LIFECYCLE19-R0-ONCE' in job['if'] and 'github.run_attempt == 1' in job['if'],
      'unique push marker and first attempt only')
check(not workflow['concurrency']['cancel-in-progress'], 'no cancellation by later push')
steps = job['steps']
check([s['with']['ref'] for s in steps if s['name'] == 'Checkout complete fixed production baseline'] ==
      [plan['fixed_source_commit']], 'workflow exact R70 checkout')
check(sum('Prepare original checksum-bound V8 artifacts' == s['name'] for s in steps) == 1,
      'exact official V8 prepare step')
shell_checks = []
for i, step in enumerate(steps):
    if 'run' not in step:
        continue
    code = step['run']
    # Syntax only; no execution of any shell body, Python candidate, tool or scientific code.
    result = subprocess.run(['bash', '-n'], input=code, text=True, capture_output=True, check=False)
    shell_checks.append({'index': i, 'name': step['name'], 'returncode': result.returncode,
                         'stderr': result.stderr, 'sha256': sha(code.encode())})
    check(result.returncode == 0, 'shell syntax only: ' + step['name'])
for name in ['RUSTY_V8_ARCHIVE', 'RUSTY_V8_SRC_BINDING_PATH']:
    check(name in (CAP / 'launch_ci.py').read_text(), 'explicit original systemd environment: ' + name)
check("guard.save(evidence / 'V8_INPUT_BINDING.json', v8_bindings.bind(env))" in (CAP / 'launch_ci.py').read_text(),
      'V8 input pin before original service launch')
check((CAP / 'qualify_ci.py').read_text().count('v8_bindings.verify(ROOT.parent, ENV)') == 3,
      'V8 entry/before-test/final verification')

tree_rows = json.loads((ROOT / 'R70_FULL_TREE_ENTRIES.json').read_text())
tree = {row['path']: row for row in tree_rows}
package_report = {}
for name in ['hepta-agentd', 'hepta-intelligence-eval', 'hepta-neuron', 'hepta-learning-artifacts', 'hepta-learning-ledger']:
    relative = 'codex-rs/' + name + '/Cargo.toml'
    raw = (ROOT / 'fixed_base' / relative).read_bytes()
    check(blob(raw) == tree[relative]['sha'], 'actual R70 manifest identity: ' + name)
    doc = tomllib.loads(raw.decode())
    package_report[name] = {'git_blob': tree[relative]['sha'], 'sha256': sha(raw),
        'features': doc.get('features', {}), 'dependencies': doc.get('dependencies', {}),
        'dev_dependencies': doc.get('dev-dependencies', {}), 'build_dependencies': doc.get('build-dependencies', {}),
        'target_specific': doc.get('target', {}), 'not_actual_resolved_feature_graph': True}
for name in ['AGENTS.md', 'justfile', 'defs.bzl', 'codex-rs/Cargo.toml']:
    raw = (ROOT / 'fixed_base' / name).read_bytes()
    check(blob(raw) == tree[name]['sha'], 'actual R70 rule/config identity: ' + name)
model = tree['codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/model.bin']
check(model['sha'] == 'ee654f4d0ab071fda1925f762a987d242ba570b2' and model['size'] == 1712,
      'original full Gaussian fixture identity')
agentd_build = by_path['codex-rs/hepta-agentd/BUILD.bazel']
neuron_build = by_path['codex-rs/hepta-neuron/BUILD.bazel']
check('//codex-rs/hepta-neuron:fixtures/gaussian_pairwise_v1/model.bin' in agentd_build,
      'actual Agentd fixture compile_data label')
check('fixtures/gaussian_pairwise_v1/model.bin' in neuron_build and '//codex-rs/hepta-agentd:__pkg__' in neuron_build,
      'explicit original Neuron export only to Agentd')
check('unit_test_compile_data_extra = ["//codex-rs/state:sqlite-test-fixture-source"] + _SELECTED_STARTUP_FIXTURE_SOURCES' in agentd_build,
      'ordinary Agentd unit test data route')
for name in ['native_capture_ranker_evaluation_owner.rs', 'native_same_domain_rank_loop_wire.rs']:
    check('tests/support/' + name in agentd_build, 'original support compile_data: ' + name)
save('PACKAGE_AND_BAZEL_AUDIT_R0.json', {'static_direct_package_interfaces': package_report,
    'full_model_fixture': model, 'runtime_metadata_and_tree_still_required': True,
    'actual_Bazel_builds': 0, 'candidate_imports_or_Rust': 0})
save('ORIGINAL_FUNCTION_COMPARISON_R0.json', {'unchanged_full_function_text': same,
    'changed_full_function_text': changed, 'no_algorithm_equivalence_inferred_for_changed_functions': True})
patch = ''.join((ROOT / (name + '.delta.patch')).read_text() for name in
                ['prepare_ci.py', 'launch_ci.py', 'qualify_ci.py', 'source_guard.py'])
for name in ['graph_bindings.py', 'v8_bindings.py']:
    patch += ''.join(difflib.unified_diff([], (CAP / name).read_text().splitlines(True),
                                        fromfile='/dev/null', tofile='candidate/' + name))
(ROOT / 'SELECTION20_TO_LIFECYCLE_CONTROL_R0.patch').write_text(patch)
save('CONTROL_TEXT_CHECKS_R1.json', {'schema': 'hepta.selected-lifecycle.control-text-checks.r1',
    'status': 'passed', 'check_count': len(checks), 'checks': checks, 'shell_syntax_only': shell_checks,
    'control_manifest_sha256': sha((CAP / 'DELIVERY_MANIFEST.json').read_bytes()),
    'protocol_sha256': sha((CAP / 'PROTOCOL.json').read_bytes()),
    'source_capsule_sha256': sha((CAP / 'SOURCE_CAPSULE.json').read_bytes()),
    'checker_sha256': sha(Path(__file__).read_bytes()),
    'candidate_imports': 0, 'control_dispatches': 0, 'Rust_Cargo_formatter_tests_native': 0,
    'qualification_claim': 'text/AST/hash/command wiring only'})
print(json.dumps({'status': 'passed', 'text_checks': len(checks), 'shell_syntax_checks': len(shell_checks),
                  'unchanged_functions': same, 'changed_functions': changed,
                  'candidate_execution': 0, 'Rust_tests_native': 0}, sort_keys=True))
