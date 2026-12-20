"""Portable fixed-head source audit. Default: read only; never runs branch code."""

import argparse
import hashlib
import json
import posixpath
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REFS = {
    'product': 'e20ab931d1ebe5c4facf218a1e08df998b90c58c',
    'rewrite': '0f3d844e0a8caa475af0a57076681a194d5a02e7',
}


TREE_IDS = {
    'product': 'b32a8b32c6565f1c635be993eef948a70ac5fc18',
    'rewrite': 'affb1e0c530c4478bc7f7679027a11168aaf23fb',
}
INDEX_SHA = 'd5fc410cd71d15228a92d6e2ca308d3126d13c0db5a781b35ae4f5b211b4c367'
REFERENCE_SHA = 'e977fe9857340e98f6b3a9aa5911844ebcc6928d58295dd554ca36cc25b68a84'


def validate_tree(tree, expected):
    """Recompute every Git tree object, independent of JSON formatting or URLs."""
    assert tree['truncated'] is False and tree['sha'] == expected
    rows = tree['tree']
    by_path = {r['path']: r for r in rows}
    assert len(by_path) == len(rows)
    children = {'': []}
    for row in rows:
        path = row['path']
        assert path and not path.startswith('/') and all(p not in ('', '.', '..') for p in path.split('/'))
        assert re.fullmatch(r'[0-9a-f]{40}', row['sha'])
        if row['type'] == 'tree':
            assert row['mode'] == '040000'
            children[path] = []
        else:
            assert row['type'] == 'blob' and row['mode'] in ('100644', '100755', '120000')
    for row in rows:
        parent, _, name = row['path'].rpartition('/')
        assert parent in children
        children[parent].append((name, row))
    for parent, entries in children.items():
        entries.sort(key=lambda item: (item[0] + ('/' if item[1]['type'] == 'tree' else '')).encode())
        body = b''.join((r['mode'].lstrip('0') + ' ' + name).encode() + b'\0' + bytes.fromhex(r['sha']) for name, r in entries)
        actual = hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()
        assert actual == (expected if not parent else by_path[parent]['sha']), parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def closure(features, start):
    seen, pending = set(), [start]
    while pending:
        item = pending.pop()
        if item in seen:
            continue
        seen.add(item)
        pending.extend(features.get(item, ()))
    return seen


def audit(source_root, tree_root, index):
    def read(name):
        return (source_root / name).read_text()

    def cargo(name):
        return tomllib.loads(read(name))

    inputs = index['records']
    verified = []
    for item in inputs:
        data = (source_root / item['snapshot']).read_bytes()
        assert git_blob(data) == item['git_blob'], item['snapshot']
        assert item['repository_ref'] == REFS[item['branch']]
        verified.append(dict(item, sha256=sha(data), bytes=len(data)))

    shared = source_root / 'shared/consumer_manifest.py'
    body = shared.read_bytes()
    assert git_blob(body) == '797058a2a7fb143d909dae6c16be4f501b43e828'
    verified.append({
        'snapshot': 'shared/consumer_manifest.py',
        'repository_path': 'hia/consumer_manifest.py',
        'repository_refs': REFS,
        'git_blob': git_blob(body), 'sha256': sha(body), 'bytes': len(body),
        'binding_scope': 'same blob in both parent-supplied HIA trees',
    })

    branch_results, manifest_sets = {}, {}
    for branch in REFS:
        tree_path = tree_root / ('HIA_' + branch.upper() + '_TREE.json')
        tree_bytes = tree_path.read_bytes()
        tree = json.loads(tree_bytes)
        validate_tree(tree, TREE_IDS[branch])
        assert len(tree['tree']) == (783 if branch == 'product' else 685)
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
            path = source_root / branch / relative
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
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True, help='Contains product/, rewrite/, and shared/ retained sources')
    parser.add_argument('--tree-root', type=Path, required=True, help='Contains both HIA_*_TREE.json inventories')
    parser.add_argument('--index-file', type=Path, default=HERE / 'FETCH_INDEX.json')
    parser.add_argument('--reference-report', type=Path, default=HERE / 'SOURCE_VERIFICATION.json')
    parser.add_argument('--output-dir', type=Path, help='Optional NEW directory; omission performs no file writes')
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error('Run without -O: this historical-check-compatible verifier requires assertions')
    source_root, tree_root = args.source_root.resolve(), args.tree_root.resolve()
    index_bytes = args.index_file.read_bytes()
    reference_bytes = args.reference_report.read_bytes()
    assert sha(index_bytes) == INDEX_SHA, 'fixed FETCH_INDEX bytes differ'
    assert sha(reference_bytes) == REFERENCE_SHA, 'historical reference bytes differ'
    result = audit(source_root, tree_root, json.loads(index_bytes))
    expected = json.loads(reference_bytes)
    normalized = json.loads(json.dumps(result))
    transport_matches = {}
    for branch in REFS:
        transport_matches[branch] = result['branches'][branch]['tree_record_sha256'] == expected['branches'][branch]['tree_record_sha256']
        normalized['branches'][branch]['tree_record_sha256'] = expected['branches'][branch]['tree_record_sha256']
    assert normalized == expected, 'semantic result differs from the historical audit'
    run = {
        'schema': 'hia-portable-branch-verification-v1', 'status': 'PASS',
        'historical_semantic_result_equal': True,
        'tree_json_bytes_equal_to_historical_capture': transport_matches,
        'git_tree_objects_recomputed': True,
        'verified_source_files': len(result['verified_source_files']),
        'manifest_rows_checked': sum(r['pure_modules'] for r in result['branches'].values()),
        'source_root': str(source_root), 'tree_root': str(tree_root),
        'index_sha256': sha(index_bytes), 'reference_sha256': sha(reference_bytes),
        'native_calls': 0, 'new_data': False, 'input_files_written': False,
        'script_sha256': sha(Path(__file__).read_bytes()), 'output_dir': None,
    }
    if args.output_dir is not None:
        output = args.output_dir.resolve()
        protected = [source_root, tree_root, HERE, args.index_file.resolve(), args.reference_report.resolve()]
        assert not any(output == p or output.is_relative_to(p) or p.is_relative_to(output) for p in protected), 'output overlaps retained inputs or script directory'
        output.mkdir(parents=True, exist_ok=False)
        run['output_dir'] = str(output)
        data = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode()
        (output / 'PORTABLE_SOURCE_VERIFICATION.json').write_bytes(data)
        run['result_sha256'] = sha(data)
        (output / 'PORTABLE_RUN.json').write_text(json.dumps(run, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(run, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
