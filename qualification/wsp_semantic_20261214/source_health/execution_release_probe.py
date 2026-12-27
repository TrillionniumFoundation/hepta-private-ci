"""Read only selected deployed binary/manifest identities; execute no binaries."""
import hashlib
import json
from pathlib import Path
import stat
import time

ROOT = Path('/home/alex/.local/share/heptatrader/releases/12b68ec-fx100k-gateway')
MANIFEST_SHA = '6f70823eab97befc03f34f87e51498634754e504d54afebea2da6b357ee85beb'
SELECT = ('bin/hepta-ib-executiond', 'bin/hepta-tool-gatewayd')


def fingerprint(path, limit):
    s = path.stat()
    assert stat.S_ISREG(s.st_mode) and s.st_size <= limit
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''):
            h.update(chunk)
    after = path.stat()
    assert (s.st_size, s.st_mtime_ns, s.st_ino) == (after.st_size, after.st_mtime_ns, after.st_ino)
    return {'bytes': s.st_size, 'sha256': h.hexdigest(), 'mode': oct(s.st_mode & 0o777)}


def main():
    current = Path('/home/alex/.local/share/heptatrader/current')
    assert current.resolve(strict=True) == ROOT
    info = fingerprint(ROOT/'manifest.json', 65536)
    assert info['sha256'] == MANIFEST_SHA
    m = json.loads((ROOT/'manifest.json').read_text())
    indexed = {v['path']: v for v in m['files']}
    rows = []
    for name in SELECT:
        value = fingerprint(ROOT/name, 16*1024**2)
        expected = indexed[name]
        rows.append({'path': name, 'actual': value,
                     'manifest_sha256': expected['sha256'], 'manifest_bytes': expected['size'],
                     'matches_manifest': value['sha256'] == expected['sha256'] and value['bytes'] == expected['size']})
    print(json.dumps({'schema': 'hepta.wsp.execution-release-readonly.v1', 'at_ms': int(time.time()*1000),
                      'manifest_sha256': info['sha256'], 'manifest_bytes': info['bytes'],
                      'manifest_declared_source_sha': m['source_sha'],
                      'release_directory_label': ROOT.name, 'selected_binaries': rows,
                      'source_commit_from_directory_name_is_not_provenance': True,
                      'read_only': True, 'network_requests': 0, 'binary_executions': 0,
                      'production_writes': 0, 'credential_reads': 0}, indent=2), flush=True)


if __name__ == '__main__':
    main()
