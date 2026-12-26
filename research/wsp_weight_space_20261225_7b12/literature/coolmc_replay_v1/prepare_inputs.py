"""Prepare verified external COOL-MC inputs; never downloads or vendors weights."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def upstream(args):
    source, destination = args.checkout.resolve(), args.output.resolve()
    manifest_bytes = args.pins.read_bytes()
    manifest = json.loads(manifest_bytes)
    assert manifest['commit'] == '4788369830edb55a2bed65ca9126dab53d3b4139'
    verified = []
    for item in manifest['files']:
        relative = Path(item['path'])
        assert not relative.is_absolute() and '..' not in relative.parts
        data = (source / relative).read_bytes()
        assert len(data) == item['bytes'] and sha(data) == item['sha256'], item['path']
        assert hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == item['git_blob']
        verified.append((relative, data))
    destination.mkdir(parents=True, exist_ok=False)
    for relative, data in verified:
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (destination / 'SOURCE_MANIFEST.json').write_bytes(manifest_bytes)
    print(json.dumps({'files': len(verified), 'bytes': sum(len(x[1]) for x in verified),
                      'input_manifest_sha256': sha(manifest_bytes), 'network_calls': 0}))


def precision(args):
    import numpy as np
    destination = args.output.resolve()
    manifest = json.loads(args.pins.read_bytes())
    prism_items = [x for x in manifest['files'] if x['path'].endswith('/frozen_lake.prism')]
    assert len(prism_items) == 1
    item = prism_items[0]
    prism = (args.checkout / item['path']).read_bytes()
    assert len(prism) == item['bytes'] and sha(prism) == item['sha256']
    archive_bytes = args.archive.read_bytes()
    rows = []
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        assert archive.testzip() is None
        result_bytes = archive.read('RESULT.json')
        result = json.loads(result_bytes)
        assert result['completed'] and result['upstream_commit'] == manifest['commit']
        for run in result['run_results']:
            if run['environment'] != 'frozen_lake':
                continue
            for stage in run['stages']:
                payload = archive.read('action_records/' + stage['label'] + '.npz')
                with np.load(io.BytesIO(payload), allow_pickle=False) as data:
                    raw, selected = data['raw'], data['selected_rows']
                    assert raw.shape == selected.shape == (17,)
                    assert sha(raw.tobytes()) == stage['raw_action_sha256']
                    row = {key: stage[key] for key in ['label', 'q', 'raw_action_sha256',
                           'state_words_sha256', 'parameter_words_sha256']}
                    row.update(author_export_result=stage.get('author_export_result'),
                               raw=raw.tolist(), selected_rows=selected.tolist(),
                               action_npz_sha256=sha(payload))
                    rows.append(row)
    assert len(rows) == 18 and len({row['raw_action_sha256'] for row in rows}) == 5
    destination.mkdir(parents=True, exist_ok=False)
    (destination / 'frozen_lake.prism').write_bytes(prism)
    dump(destination / 'stage_inputs.json', {'parent_result_sha256': sha(result_bytes),
         'parent_archive_sha256': sha(archive_bytes), 'rows': rows})
    files = []
    for name in ['frozen_lake.prism', 'stage_inputs.json']:
        data = (destination / name).read_bytes()
        files.append({'path': name, 'bytes': len(data), 'sha256': sha(data)})
    dump(destination / 'INPUT_MANIFEST.json', {'files': files})
    print(json.dumps({'stages': len(rows), 'input_manifest_sha256': sha((destination / 'INPUT_MANIFEST.json').read_bytes()),
                      'network_forwards': 0, 'source': 'retained replay artifact or separately identified new replay'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pins', type=Path, default=Path(__file__).with_name('UPSTREAM_SOURCE_PINS.json'))
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ['upstream', 'precision']:
        command = sub.add_parser(name)
        command.add_argument('--checkout', required=True, type=Path)
        command.add_argument('--output', required=True, type=Path)
        if name == 'precision':
            command.add_argument('--archive', required=True, type=Path)
    args = parser.parse_args()
    {'upstream': upstream, 'precision': precision}[args.command](args)
