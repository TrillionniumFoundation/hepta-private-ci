"""Read-only source/manifest checks; never imports or executes branch code."""

import hashlib
import json
import posixpath
import re
import shutil
import tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspace/scratch/1d6dbe589671/continuation_20261220/branch_audit')
REFS = {
    'product': 'e20ab931d1ebe5c4facf218a1e08df998b90c58c',
    'rewrite': '0f3d844e0a8caa475af0a57076681a194d5a02e7',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def read(name):
    return (HERE / 'source' / name).read_text()


def cargo(name):
    return tomllib.loads(read(name))


def closure(features, start):
    seen, pending = set(), [start]
    while pending:
        item = pending.pop()
        if item in seen:
            continue
        seen.add(item)
        pending.extend(features.get(item, ()))
    return seen


def main():
    inputs = json.loads((HERE / 'FETCH_INDEX.json').read_text())['records']
    verified = []
    for item in inputs:
        data = (HERE / 'source' / item['snapshot']).read_bytes()
        assert git_blob(data) == item['git_blob'], item['snapshot']
        assert item['repository_ref'] == REFS[item['branch']]
        verified.append(dict(item, sha256=sha(data), bytes=len(data)))

    shared = ROOT / 'shared/consumer_manifest.py'
    body = shared.read_bytes()
    assert git_blob(body) == '797058a2a7fb143d909dae6c16be4f501b43e828'
    (HERE / 'source/shared').mkdir(exist_ok=True)
    (HERE / 'source/shared/consumer_manifest.py').write_bytes(body)
    verified.append({
        'snapshot': 'shared/consumer_manifest.py',
        'repository_path': 'hia/consumer_manifest.py',
        'repository_refs': REFS,
        'git_blob': git_blob(body), 'sha256': sha(body), 'bytes': len(body),
        'binding_scope': 'same blob in both parent-supplied HIA trees',
    })

    branch_results, manifest_sets = {}, {}
    for branch in REFS:
        tree_path = ROOT / ('HIA_' + branch.upper() + '_TREE.json')
        tree_bytes = tree_path.read_bytes()
        tree = json.loads(tree_bytes)
        assert tree['truncated'] is False
        assert len(tree['tree']) == (783 if branch == 'product' else 685)
        (HERE / 'input_trees').mkdir(exist_ok=True)
        shutil.copyfile(tree_path, HERE / 'input_trees' / tree_path.name)
        by_path = {row['path']: row for row in tree['tree']}
        roles = json.loads(read(branch + '/joint_module_roles.json'))
        toolchain = json.loads(read(branch + '/toolchain.json'))
        modules = {row['module']: row for row in roles['modules']}
        assert len(modules) == len(roles['modules'])
        assert set(modules) == set(toolchain['modules'])
        assert by_path['consumer_manifest.py']['sha'] == git_blob(body)
        selected = []
        for row in roles['modules']:
            relative = row['hia_source'].removeprefix('hia/')
            assert by_path[relative]['sha'] == row['source_git_blob'], row['module']
            path = HERE / 'source' / branch / relative
            if path.exists():
                kernel = path.read_bytes()
                assert sha(kernel) == row['source_sha256'], row['module']
                text = kernel.decode()
                functions = set(re.findall(r'^fn ([A-Za-z_0-9]+)\(', text, re.M))
                calls = set(re.findall(r'"function"\s*:\s*"([A-Za-z_0-9]+)"', text))
                assert calls <= functions, (row['module'], calls - functions)
                selected.append({
                    'module': row['module'], 'sha256': sha(kernel),
                    'declared_functions': len(functions),
                    'all_named_calls_resolve_inside_this_source': True,
                    'contains_integer_arithmetic': 'int.' in text,
                    'contains_buffer_stores': 'buffer.store.' in text,
                })
        manifest_sets[branch] = set(modules)
        branch_results[branch] = {
            'head': REFS[branch], 'hia_tree': tree['sha'],
            'tree_record_sha256': sha(tree_bytes),
            'tree_entries': len(tree['tree']),
            'tree_blob_entries': sum(r['type'] == 'blob' for r in tree['tree']),
            'pure_modules': len(modules),
            'module_role_counts': dict(Counter(r['role'] for r in roles['modules'])),
            'platform_components': [r['module'] for r in roles['platform_components']],
            'all_module_blob_declarations_match_tree': True,
            'historical_qualification_transferred': roles['historical_qualification_transferred'],
            'compiler_revision': toolchain['revision'],
            'bootstrap_sha256': toolchain['bootstrap_sha256'],
            'target': toolchain['target'],
            'buffer_capacity': toolchain['borrowed_buffer_capacity'],
            'selected_kernel_source_checks': selected,
        }

    bridge = cargo('product/codex-rs/utils/hia-native/Cargo.toml')
    neuron = cargo('product/codex-rs/hepta-neuron/Cargo.toml')
    agent = cargo('product/codex-rs/hepta-agentd/Cargo.toml')
    ndu = cargo('product/codex-rs/hepta-ndu/Cargo.toml')
    workspace = cargo('product/codex-rs/Cargo.toml')
    assert 'codex-hepta-neuron/hia-native' in closure(agent['features'], 'hia-native')
    assert posixpath.normpath('codex-rs/hepta-agentd/' + agent['dependencies']['codex-hepta-neuron']['path']) == 'codex-rs/hepta-neuron'
    assert neuron['dependencies']['codex-utils-hia-native']['optional'] is True
    assert posixpath.normpath('codex-rs/hepta-neuron/' + neuron['dependencies']['codex-utils-hia-native']['path']) == 'codex-rs/utils/hia-native'
    assert ndu['dependencies']['codex-utils-hia-native']['workspace'] is True
    assert ndu['dependencies']['codex-utils-hia-native']['optional'] is True
    assert workspace['workspace']['dependencies']['codex-utils-hia-native']['path'] == 'utils/hia-native'
    neuron_features = closure(neuron['features'], 'hia-native')
    expected = {'neuron-sparse', 'neuron-plasticity', 'neuron-temporal-credit', 'memory-cell-q12'}
    assert {'codex-utils-hia-native/' + feature for feature in expected} <= neuron_features
    assert 'dep:codex-utils-hia-native' in neuron_features
    for feature in expected:
        assert 'hia-native' in closure(bridge['features'], feature)

    lib = read('product/codex-rs/utils/hia-native/src/lib.rs')
    borrowed_cfg = re.search(r'#\[cfg\(any\((.*?)\)\)\]\s*mod borrowed;', lib, re.S).group(1)
    borrowed_features = set(re.findall(r'feature = "([^"]+)"', borrowed_cfg))
    isolated = closure(bridge['features'], 'neuron-temporal-credit')
    assert not (borrowed_features & isolated)
    assert 'use crate::borrowed;' in read('product/codex-rs/utils/hia-native/src/neuron_temporal_credit.rs')
    assert any(feature in borrowed_features for feature in expected)
    result = {
        'status': 'SOURCE_AUDIT_WITH_SCOPED_FEATURE_FINDING',
        'scope': 'Fixed-head selected source and manifest consistency; not current native-build or product qualification.',
        'native_calls': 0, 'training_or_confirmation_samples_generated': 0,
        'foreign_project_code_imported': False, 'branch_heads_modified': False,
        'verified_source_files': verified,
        'branches': branch_results,
        'product_only_modules': sorted(manifest_sets['product'] - manifest_sets['rewrite']),
        'rewrite_only_modules': sorted(manifest_sets['rewrite'] - manifest_sets['product']),
        'common_module_names': len(manifest_sets['product'] & manifest_sets['rewrite']),
        'selected_product_cargo_route_source_check': 'Agentd -> Neuron -> optional HIA bridge and NDU workspace bridge paths match the fixed manifests.',
        'feature_finding': {
            'module': 'neuron-temporal-credit',
            'isolated_bridge_feature_closure': sorted(isolated),
            'borrowed_cfg_enabled_by_isolated_closure': False,
            'rust_module_imports_borrowed': True,
            'neuron_hia_native_combination_enables_borrowed': True,
            'cargo_build_executed': False,
            'interpretation': 'Standalone bridge feature lacks the borrowed module cfg arm; the ordinary Neuron hia-native combination includes other features and is not shown broken by this finding.',
        },
    }
    (HERE / 'SOURCE_VERIFICATION.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({
        'status': result['status'], 'files': len(verified),
        'manifest_module_rows_checked': sum(r['pure_modules'] for r in branch_results.values()),
        'source_verification_sha256': sha((HERE / 'SOURCE_VERIFICATION.json').read_bytes()),
    }))


if __name__ == '__main__':
    main()
