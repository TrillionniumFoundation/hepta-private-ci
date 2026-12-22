from pathlib import Path, PurePosixPath
import hashlib
import json
import tarfile

R = Path('/private/tmp/hepta-ridge-descendant-combination-d01ae8c518bc')
P = R / 'readout-descendant-c345-v1'
OUT = Path('/private/tmp/hepta-c345-root-check-d01ae8c518bc-v2')


def need(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


manifest_raw = (P / 'MANIFEST.json').read_bytes()
need(sha(manifest_raw) == '5a989a1e211808d80d140f0be00cd6685669928bb416a2e0cf00dcfbc896e8a1', 'manifest identity')
manifest = json.loads(manifest_raw)
items = manifest['files']
need(len(items) == 437, 'manifest count')
expected = {'MANIFEST.json': {'bytes': len(manifest_raw), 'sha256': sha(manifest_raw)}}
for item in items:
    name = item['path']
    p = PurePosixPath(name)
    need(not p.is_absolute() and '..' not in p.parts and name not in expected, 'unsafe/duplicate path')
    expected[name] = item
archive = R / 'HEPTA_READOUT_DESCENDANT_C345_20261221.tar.gz'
raw = archive.read_bytes()
need(len(raw) == 10388928 and sha(raw) == '581db983d3be1f4af657e60a64ae13b6007494372c6a58b7825f8e27ba8872ee', 'archive identity')
checked = []
with tarfile.open(archive, 'r:gz') as tar:
    for member in tar.getmembers():
        p = PurePosixPath(member.name)
        need(not p.is_absolute() and '..' not in p.parts and p.parts[0] == P.name, 'unsafe tar path')
        if member.isdir():
            continue
        need(member.isfile() and not member.issym() and not member.islnk(), 'unexpected nonregular member')
        name = '/'.join(p.parts[1:])
        need(name in expected and name not in {x['path'] for x in checked}, 'unexpected/duplicate member')
        data = tar.extractfile(member).read()
        disk = P / name
        need(disk.is_file() and not disk.is_symlink() and disk.read_bytes() == data, 'archive/disk bytes differ')
        need(len(data) == expected[name]['bytes'] and sha(data) == expected[name]['sha256'], 'manifest/member identity')
        checked.append({'path': name, 'bytes': len(data), 'sha256': sha(data)})
need(len(checked) == 438 and {x['path'] for x in checked} == set(expected), 'complete archive membership')
source_check = json.loads((OUT / 'ROOT_INSTALLATION_CHECK.json').read_bytes())
need(source_check['codex_tree'] == '57dd37d2332a8b84b07bc8e54da2ff95d7887ecc', 'independent source qualification missing')
report = {'schema': 'hepta.c345.root-archive-check.v1', 'archive_sha256': sha(raw),
    'archive_bytes': len(raw), 'regular_members': len(checked), 'manifest_sha256': sha(manifest_raw),
    'exact_archive_to_disk_bytes': True, 'complete_membership': True,
    'source_check_sha256': sha((OUT / 'ROOT_INSTALLATION_CHECK.json').read_bytes()),
    'checker_sha256': sha(Path(__file__).read_bytes()), 'new_functional_runs': 0, 'files': checked}
(OUT / 'ROOT_ARCHIVE_CHECK.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({key: value for key, value in report.items() if key != 'files'}, indent=2))
print(json.dumps({'package_roots': sorted({PurePosixPath(name).parts[0] for name in expected}),
                  'archive_check_sha256': sha((OUT / 'ROOT_ARCHIVE_CHECK.json').read_bytes())}))
