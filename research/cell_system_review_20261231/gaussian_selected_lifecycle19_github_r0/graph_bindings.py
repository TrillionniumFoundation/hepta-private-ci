"""Retain actual Cargo graph evidence without treating workspace metadata as an enabled graph."""
from pathlib import Path
import re
import source_guard as guard

MIB = 1024**2
FORBIDDEN_FEATURES = {
    'hia-native', 'gaussian-pairwise-native', 'gaussian-pairwise-forecast-native',
    'gaussian-pairwise-worker', 'gaussian-prior-migration-native',
    'gaussian-prior-migration-worker', 'trusted-inprocess-eval',
}


def roots(work, plan, metadata):
    result = {}
    for wanted in plan['library_packages']:
        rows = [row for row in metadata['packages'] if row['name'] == wanted['package_name']
                and Path(row['manifest_path']) == work / wanted['manifest_relative']]
        guard.require(len(rows) == 1 and rows[0]['source'] is None, 'one actual local root package')
        result[wanted['package_name']] = rows[0]
    guard.require(len(result) == 2, 'two explicit library roots')
    return result


def bind_graph(work, plan, evidence):
    raw = guard.read(evidence / 'metadata.stdout', 32 * MIB)
    metadata = guard.strict_json(raw)
    guard.require(Path(metadata['workspace_root']) == work / 'codex-rs', 'same complete metadata workspace')
    packages = metadata['packages']
    ids = {row['id'] for row in packages}
    guard.require(len(ids) == len(packages), 'unique actual metadata packages')
    selected = roots(work, plan, metadata)
    raw_tree = guard.read(evidence / 'dependency_tree.stdout', 32 * MIB)
    tree = raw_tree.decode()
    guard.require(tree and all(row['name'] + ' v' in tree for row in selected.values()),
                  'both requested roots in original dependency tree')
    guard.require(not re.search(r'\bcodex-utils-hia-native v', tree), 'no HIA native dependency in selected tree')
    # Keep original depth/section/deduplication text. The workspace-wide metadata
    # resolver is not falsely relabelled as the selected normal/dev feature graph.
    observed_feature_lines = []
    for line in tree.splitlines():
        if '|' not in line:
            continue
        package, features = line.rsplit('|', 1)
        features = features.removesuffix(' (*)').strip()
        tokens = set(filter(None, features.split(',')))
        guard.require(not tokens & FORBIDDEN_FEATURES, 'no native or trusted Eval escape feature')
        observed_feature_lines.append({'package_depth_text': package, 'features': sorted(tokens)})
    guard.require(observed_feature_lines, 'actual package-feature tree rows retained')
    value = {'schema': 'hepta.selected-lifecycle.actual-cargo-graph.r0',
             'metadata_sha256': guard.sha(raw), 'metadata_bytes': len(raw),
             'workspace_package_count': len(packages),
             'workspace_local_packages': [
                 {'id': p['id'], 'name': p['name'], 'manifest_path': p['manifest_path']}
                 for p in packages if p['source'] is None],
             'selected_root_packages': selected,
             'dependency_tree_sha256': guard.sha(raw_tree), 'dependency_tree_bytes': len(raw_tree),
             'observed_tree_feature_lines': observed_feature_lines,
             'workspace_metadata_is_not_selected_enabled_graph': True,
             'tree_includes_normal_build_and_dev_edges': True,
             'no_default_features_applies_to_requested_roots_not_all_transitive_packages': True,
             'nextest_listing_does_not_report_compiler_feature_sets': True,
             'tests_executed_by_this_observation': 0}
    guard.save(evidence / 'ACTUAL_CARGO_GRAPH.json', value)
    return value


def bind_libraries(work, target, plan, evidence, pin_file):
    raw = guard.read(evidence / 'build_library.stdout', 32 * MIB)
    records = [guard.strict_json(line.encode()) for line in raw.decode().splitlines() if line]
    guard.require(records and records[-1].get('reason') == 'build-finished'
                  and records[-1].get('success') is True, 'ordinary Cargo build completion')
    metadata = guard.strict_json(guard.read(evidence / 'metadata.stdout', 32 * MIB))
    selected = roots(work, plan, metadata)
    known = {p['id']: p for p in metadata['packages']}
    artifacts = [r for r in records if r.get('reason') == 'compiler-artifact']
    graph, bindings, products = [], [], []
    for row in artifacts:
        guard.require(row['package_id'] in known, 'actual build package in complete locked metadata')
        package = known[row['package_id']]
        features = row['features']
        guard.require(isinstance(features, list) and all(isinstance(f, str) for f in features),
                      'actual compiler feature list')
        guard.require(package['name'] != 'codex-utils-hia-native'
                      and not set(features) & FORBIDDEN_FEATURES, 'forbidden HIA or trusted Eval build feature')
        graph.append({'package_id': row['package_id'], 'package_name': package['name'],
                      'target': row['target'], 'features': features, 'profile': row['profile'],
                      'fresh': row['fresh'], 'filenames': row['filenames']})
    for wanted in plan['library_packages']:
        package = selected[wanted['package_name']]
        rows = [r for r in artifacts if r['package_id'] == package['id']
                and r['target']['name'] == wanted['target_name'] and 'lib' in r['target']['kind']
                and Path(r['target']['src_path']) == work / wanted['source_relative']
                and r['profile']['test'] is False]
        guard.require(len(rows) == 1, 'one ordinary same-source library build per requested package')
        row_products = []
        for name in rows[0]['filenames']:
            path = Path(name)
            guard.require(path.resolve(strict=True).is_relative_to(target), 'library product in private target')
            row_products.append(pin_file(path, 2 * 1024**3))
        guard.require(row_products, 'ordinary library product identities')
        products.extend(row_products)
        bindings.append({'package_name': wanted['package_name'], 'record': rows[0], 'products': row_products})
    guard.save(evidence / 'LIBRARY_ARTIFACT_BINDING.json', {
        'roots': bindings, 'all_actual_compiler_artifacts': graph,
        'normal_library_stage_not_test_execution': True,
        'metadata_workspace_features_not_substituted_for_build_features': True})
    return products
