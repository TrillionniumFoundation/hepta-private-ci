"""Assemble a pinned public-only increment, without rerunning any experiment."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
PREFIX = 'qualification/wsp_research_continuation_20261220_v93_6016'
CURRENT = 'qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
BASE = '9d7ca3f8ad8ba3cb2064d35fa703a7a394c52c22'
TREE = '07e702f7cf909f835edb689d05bc59a2848fbc1c'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    selection = json.loads((HERE / 'PUBLICATION_SELECTION.private.json').read_text())
    assert selection['reviewer'] == 'root'
    assert selection['public_repository'] is True
    assert selection['base_commit'] == BASE
    assert selection['private_originals_excluded'] is True
    assert len(selection['files']) < 235
    entries = []
    out = HERE / 'publication_tree'
    out.mkdir(exist_ok=False)

    def add(source, target, expected):
        source = Path(source)
        assert source.is_file() and not source.is_symlink(), source
        raw = source.read_bytes()
        assert (len(raw), digest(raw)) == (expected['bytes'], expected['sha256']), source
        assert not Path(target).is_absolute() and '..' not in Path(target).parts
        assert target == CURRENT or target.startswith(PREFIX + '/')
        assert target not in {e['path'] for e in entries}
        dest = out / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as stream:
            stream.write(raw)
        entries.append({'path': target, 'source': str(source), 'bytes': len(raw),
                        'sha256': digest(raw),
                        'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()})

    for item in selection['files']:
        add(item['source'], item['path'], item)
    manifest = {
        'schema': 'hepta-wsp-publication-v93', 'base_commit': BASE, 'base_tree': TREE,
        'public_repository': True, 'private_original_archives_published': False,
        'file_count_excluding_this_manifest': len(entries),
        'bytes_excluding_this_manifest': sum(e['bytes'] for e in entries),
        'files': [{k: v for k, v in e.items() if k != 'source'}
                  for e in sorted(entries, key=lambda e: e['path'])],
        'scientific_rerun_by_assembly': False,
        'format_receipt_added_after_actual_command': True,
    }
    path = HERE / 'PUBLICATION_MANIFEST.json'
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    add(path, PREFIX + '/PUBLICATION_MANIFEST.json', {'bytes': len(raw), 'sha256': digest(raw)})
    assert sum(e['bytes'] for e in entries) < 15000000
    (HERE / 'PUBLICATION_MAP.private.json').write_text(json.dumps(entries, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'files': len(entries), 'bytes': sum(e['bytes'] for e in entries),
                      'manifest_sha256': digest(raw), 'scientific_calls': 0}))


if __name__ == '__main__':
    main()
