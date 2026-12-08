"""Re-enumerate the pinned full Git tree and verify retained audit sources."""

import argparse
import collections
import datetime
import hashlib
import json
import pathlib
import subprocess
import tomllib

COMMIT = '494689d10dde0883f9140b9ed6c42f1c97833fac'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=pathlib.Path, required=True,
                        help='Git checkout containing the pinned main objects')
    parser.add_argument('--prior', type=pathlib.Path,
                        help='Optional inherited audit directory with main_inventory.json and main_src/')
    parser.add_argument('--output', type=pathlib.Path, required=True,
                        help='A new directory for the independent inventory result')
    args = parser.parse_args()
    repository = args.repository.resolve()
    prior = args.prior.resolve() if args.prior else None
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)

    def git(*values):
        return subprocess.check_output(['git', '-C', str(repository), *values])

    raw = git('ls-tree', '-r', '--long', '-z', COMMIT)
    entries = []
    for row in raw.split(b'\0'):
        if not row:
            continue
        metadata, path = row.split(b'\t', 1)
        mode, kind, sha, size = metadata.decode().split()
        entries.append({'path': path.decode(), 'mode': mode, 'type': kind,
                        'sha': sha, 'size': int(size) if size != '-' else None})
    exact_inventory_match = None
    inherited_sha = None
    source_checks = []
    if prior is not None:
        inherited = (prior / 'main_inventory.json').read_bytes()
        old = json.loads(inherited)
        exact_inventory_match = old['commit'] == COMMIT and old['files'] == entries
        inherited_sha = hashlib.sha256(inherited).hexdigest()
        assert exact_inventory_match, 'Inherited tree inventory differs from current pinned tree'
        by_path = {entry['path']: entry for entry in entries}
        for path in sorted((prior / 'main_src').rglob('*')):
            if not path.is_file():
                continue
            relative = str(path.relative_to(prior / 'main_src'))
            data = path.read_bytes()
            blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            entry = by_path.get(relative)
            source_checks.append({'path': relative, 'bytes': len(data), 'blob_sha1': blob,
                                  'matches_pinned_tree': entry is not None and entry['sha'] == blob})
        assert all(row['matches_pinned_tree'] for row in source_checks)
    manifests = [entry for entry in entries if pathlib.PurePosixPath(entry['path']).name == 'Cargo.toml']
    batch = subprocess.run(['git', '-C', str(repository), 'cat-file', '--batch'],
                           input=''.join(row['sha'] + '\n' for row in manifests).encode(),
                           check=True, capture_output=True).stdout
    packages = []
    position = 0
    for entry in manifests:
        boundary = batch.index(b'\n', position)
        header = batch[position:boundary].decode().split()
        assert header[0] == entry['sha'] and header[1] == 'blob'
        size = int(header[2])
        content = batch[boundary + 1:boundary + 1 + size]
        position = boundary + size + 2
        document = tomllib.loads(content.decode())
        package = document.get('package')
        packages.append({'path': entry['path'], 'blob_sha1': entry['sha'],
                         'package': package.get('name') if package else None,
                         'workspace_manifest': 'workspace' in document,
                         'has_default_features': 'default' in document.get('features', {})})
    assert position == len(batch)
    summary = {
        'schema': 'hcsn.pinned-full-tree-audit.v1',
        'observed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'commit': COMMIT,
        'tree': git('rev-parse', COMMIT + '^{tree}').decode().strip(),
        'git_tree_raw_sha256': hashlib.sha256(raw).hexdigest(),
        'inherited_inventory_sha256': inherited_sha,
        'inherited_inventory_matches_exact_current_tree': exact_inventory_match,
        'file_count': len(entries),
        'tracked_bytes': sum(entry['size'] or 0 for entry in entries),
        'extensions': dict(collections.Counter(pathlib.PurePosixPath(e['path']).suffix for e in entries)),
        'top_level': dict(collections.Counter(e['path'].split('/')[0] for e in entries)),
        'cargo_manifests': len(packages),
        'cargo_packages': sum(p['package'] is not None for p in packages),
        'hepta_packages': sum('hepta' in (p['package'] or '') for p in packages),
        'retained_semantic_source_files_checked': len(source_checks),
        'retained_source_mismatches': sum(not p['matches_pinned_tree'] for p in source_checks),
        'scope': 'Complete pinned-tree inventory and retained-source identity; semantic depth is explicitly listed in the report, not every line of the repository.',
        'historical_branches_exhaustively_audited': False,
    }
    for name, data in [('inventory_summary.json', summary), ('source_identity_checks.json', source_checks),
                       ('cargo_packages.json', packages)]:
        (output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
