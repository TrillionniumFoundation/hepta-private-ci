"""Create one isolated source namespace, verify it, then execute the frozen runner."""
import ast
import hashlib
import importlib.metadata
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tarfile

sys.dont_write_bytecode = True
ASSET = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1')
ARCHIVE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-source-764dce2d-81f0.tar.gz')
DESTINATION = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2')
ARCHIVE_SHA = 'aadb2766d16bfd1ce854f1c4a1670b02a8483b56e9b46c593f75bc29c506b5f6'
PROTOCOL_SHA = 'c62ac9f4e46eb42f0e1392e3444fcaecb894e21341c26f2e0451b89d24f07b8f'

def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as handle:
        while block := handle.read(1048576):
            value.update(block)
    return value.hexdigest()

with ARCHIVE.open('rb') as handle:
    payload = handle.read(1048577)
assert len(payload) <= 1048576 and hashlib.sha256(payload).hexdigest() == ARCHIVE_SHA
with tarfile.open(fileobj=BytesIO(payload), mode='r:gz') as archive:
    members = archive.getmembers()
    assert len(members) == 3 and {m.name for m in members} == {'PROTOCOL.json', 'prefix_cursor.py', 'run_prefix.py'}
    assert all(m.isfile() for m in members) and sum(m.size for m in members) < 262144
    sources = {m.name: archive.extractfile(m).read() for m in members}
assert hashlib.sha256(sources['PROTOCOL.json']).hexdigest() == PROTOCOL_SHA
protocol = json.loads(sources['PROTOCOL.json'])
for name, expected in protocol['new_sources'].items():
    assert hashlib.sha256(sources[name]).hexdigest() == expected
    ast.parse(sources[name])
admission_path = ASSET / 'admission_prepared_v3/admission.json'
assert sha(admission_path) == protocol['original_admission_sha256']
admission = json.loads(admission_path.read_text())
versions = {name: importlib.metadata.version(name) for name in protocol['packages']}
assert versions == protocol['packages'] == admission['package_versions']
assert Path(sys.prefix).resolve() == (ASSET / 'venv').resolve()
assert sys.platform == 'linux' and admission['route'] == 'cpu_reference'
for name, expected in protocol['cached_sources'].items():
    assert sha(ASSET / name) == expected, name
original = Path(admission['scientific_output'])
assert {p.name for p in original.iterdir()} == set(protocol['original_files'])
for name, expected in protocol['original_files'].items():
    assert sha(original / name) == expected, name
assert sha(admission['paths']['muni_checkpoint']) == '067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523'
DESTINATION.mkdir(exist_ok=False)
source_directory = DESTINATION / 'sources'
source_directory.mkdir()
for name, data in sources.items():
    with (source_directory / name).open('xb') as handle:
        handle.write(data)
    assert sha(source_directory / name) == hashlib.sha256(data).hexdigest()
receipt = {'schema': 'ndu-shared-prefix-science-launch-v1', 'phase': 'source_and_environment_verified',
           'publication_commit': '764dce2d039e41249d0b403cb08f64d840a6a2de',
           'publication_tree': '634affd67ca09845cc0a7c068f77942e1c597d00',
           'archive_sha256': ARCHIVE_SHA, 'protocol_sha256': PROTOCOL_SHA,
           'independent_attempt': 'root-v2-after-original-future-launch-fence',
           'original_science_job': '1a2881ad637-774e-49db',
           'original_science_historical_outcome': 'unknown',
           'original_future_launch_fence_sha256': '67a4e00e2a3d46c3744b629a20987e7efedafa5e3f0cebc4ead2c1214cbf6c3e',
           'launcher_sha256': sys.argv[1], 'new_sources': protocol['new_sources'],
           'cached_sources_verified': len(protocol['cached_sources']),
           'original_files_verified': len(protocol['original_files']), 'package_versions': versions,
           'original_source_only_staging_job': '1a28812579b-774e-4968',
           'original_staging_status': 'launch_unknown; neither replayed nor required for this independent namespace'}
with (DESTINATION / 'SOURCE_BINDING.json').open('x') as handle:
    json.dump(receipt, handle, indent=2)
    handle.write('\n')
print(json.dumps(receipt), flush=True)
python = str(ASSET / 'venv/bin/python')
os.execv(python, [python, '-B', str(source_directory / 'run_prefix.py'),
                 '--asset-root', str(ASSET), '--output', str(DESTINATION / 'results')])
