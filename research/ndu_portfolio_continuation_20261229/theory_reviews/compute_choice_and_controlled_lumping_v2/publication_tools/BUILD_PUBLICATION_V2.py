import hashlib
import difflib
import json
import os
from pathlib import Path
import subprocess
import sys


def identity(data):
    return {
        'bytes': len(data),
        'sha256': hashlib.sha256(data).hexdigest(),
        'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest(),
    }


def inspect_json(value, path):
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in {'launch_nonce', 'lease_key', 'access_token', 'refresh_token', 'password', 'session_key'} and item:
                raise ValueError(f'Private credential field in {path}: {key}')
            inspect_json(item, path)
    elif isinstance(value, list):
        for item in value:
            inspect_json(item, path)


def main(config):
    os.environ['GIT_NO_LAZY_FETCH'] = '1'
    os.environ['GIT_TERMINAL_PROMPT'] = '0'
    root = Path(config['preparation_directory'])
    root.mkdir(exist_ok=False)
    snapshot = root / 'snapshot'
    snapshot.mkdir()
    originals = root / 'generated_originals'
    originals.mkdir()
    repo = Path(config['publication_checkout'])
    base = config['approved_base']
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo).decode().strip() == base
    assert not subprocess.check_output(['git', 'status', '--porcelain=v1', '--untracked-files=all'], cwd=repo)
    before = []
    for item in config.get('additional_identity_sources', []):
        source = Path(item['path'])
        observed = identity(source.read_bytes())
        assert observed['bytes'] == item['bytes'] and observed['sha256'] == item['sha256'], source
        before.append({'path': str(source), **observed})
    rows = []
    for item in config.get('generated_diffs', []):
        old = Path(item['old_source']).read_bytes()
        new = Path(item['new_source']).read_bytes()
        assert hashlib.sha256(old).hexdigest() == item['old_sha256']
        assert hashlib.sha256(new).hexdigest() == item['new_sha256']
        diff = ''.join(difflib.unified_diff(
            old.decode().splitlines(keepends=True),
            new.decode().splitlines(keepends=True),
            fromfile=item['old_label'], tofile=item['new_label']))
        assert diff
        config['generated'].append({
            'relative_path': item['relative_path'],
            'text': diff, 'group': item['group'],
        })
    all_entries = list(config['entries'])
    for item in config['generated']:
        original = originals / item['relative_path']
        original.parent.mkdir(parents=True, exist_ok=True)
        data = item['text'].encode('utf-8')
        with original.open('xb') as stream:
            stream.write(data)
        all_entries.append({
            'source_path': str(original), 'relative_path': item['relative_path'],
            'group': item['group'], **identity(data), 'generated_for_publication': True,
        })
    destinations = [item['relative_path'] for item in all_entries]
    assert len(set(destinations)) == len(destinations)
    for item in all_entries:
        source = Path(item['source_path'])
        rel = Path(item['relative_path'])
        assert not rel.is_absolute() and '..' not in rel.parts
        assert rel.parts[:2] == ('research', 'ndu_portfolio_continuation_20261229')
        assert rel.suffix in {'.md', '.json', '.py', '.patch', '.hepta'}
        assert source.is_file() and not source.is_symlink()
        data = source.read_bytes()
        observed = identity(data)
        assert observed['bytes'] == item['bytes'] and observed['sha256'] == item['sha256'], source
        text = data.decode('utf-8')
        if rel.suffix == '.json':
            inspect_json(json.loads(text), source)
        probe = subprocess.run(['git', 'cat-file', '-e', f'{base}:{rel.as_posix()}'], cwd=repo, capture_output=True)
        assert probe.returncode != 0 and not (repo / rel).exists(), rel
        destination = snapshot / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('xb') as stream:
            stream.write(data)
        assert destination.read_bytes() == data
        lines = len(text.splitlines())
        counted = lines if item.get('count_source_lines') or rel.suffix != '.json' else 0
        rows.append({
            'relative_path': rel.as_posix(), 'source_path': str(destination),
            'original_path': str(source), **observed, 'group': item['group'],
            'publication_precondition': {'kind': 'absent'},
            'physical_lines': lines, 'counted_handwritten_lines': counted,
            'line_classification': 'conservatively counted full authored source/document/patch lines' if counted else 'immutable issued JSON metadata/result/review artifact copy',
            'generated_for_publication': item.get('generated_for_publication', False),
        })
        before.append({'path': str(source), **observed})
    groups = []
    for group in config['groups']:
        selected = [row for row in rows if row['group'] == group['group']]
        assert selected, group
        count = sum(row['counted_handwritten_lines'] for row in selected)
        assert count <= 500, (group['group'], count)
        groups.append({'name': group['group'], 'message': group['message'], 'file_count': len(selected), 'handwritten_lines': count})
    assert set(row['group'] for row in rows) == set(group['name'] for group in groups)
    manifest = {
        'schema': 'hepta.publication-manifest.v1', 'status': 'FROZEN_PUBLICATION_SNAPSHOT',
        'source_directory': str(snapshot), 'destination_directory': '',
        'approved_base': base, 'manifest_self_group': config['manifest_self_group'],
        'files': rows, 'groups': groups,
        'file_count_excluding_manifest': len(rows), 'total_bytes_excluding_manifest': sum(row['bytes'] for row in rows),
        'science_execution': False, 'training_updates_during_preparation': 0, 'git_mutations_during_preparation': False,
        'scope': config['scope'],
        'excluded': config.get('excluded', ['private inputs', 'weights', 'media', 'unapproved new qualification results']),
        'line_accounting': 'All Markdown, Python, assembly and patch lines plus explicitly authored source JSON count toward the 500-line logical group cap. Issued JSON metadata, original measurements and review copies are mechanical.',
    }
    manifest_path = snapshot / config['manifest_name']
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    manifest_identity = identity(manifest_path.read_bytes())
    for prior in before:
        assert identity(Path(prior['path']).read_bytes()) == {key: prior[key] for key in ('bytes', 'sha256', 'git_blob_sha1')}
    assert len([path for path in snapshot.rglob('*') if path.is_file()]) == len(rows) + 1
    publication = {
        'name': config['publication_name'], 'source_directory': str(snapshot),
        'approved_base': base, 'manifest_sha256': manifest_identity['sha256'],
        'manifest_name': config['manifest_name'], 'destination_directory': '',
        'groups': config['groups'], 'file_count': len(rows) + 1,
        'allow_existing_directory': True,
    }
    (root / 'PUBLISHER_CONFIG_V1.json').write_text(json.dumps(publication, ensure_ascii=False, indent=2) + '\n')
    receipt = {
        'schema': 'hepta.reviewed-source-publication-preparation.v1', 'passed': True,
        'manifest': {'path': str(manifest_path), **manifest_identity}, 'file_count': len(rows) + 1,
        'groups': groups, 'all_original_bytes_unchanged': True,
        'all_destinations_absent_at_base': True, 'science_calls': 0, 'git_mutations': 0,
        'originals': before,
    }
    (root / 'PREPARE_RECEIPT_V1.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: value for key, value in receipt.items() if key != 'originals'}, ensure_ascii=False))


if __name__ == '__main__':
    main(json.load(sys.stdin))
