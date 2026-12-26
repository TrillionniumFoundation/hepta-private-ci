"""Freeze/read-only source report and package prior evidence; no science calls."""
from pathlib import Path
import hashlib
import json
import time
import zipfile

ROOT = Path(__file__).resolve().parent

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def write(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    return pin(raw)

def main():
    cpu = time.process_time()
    wall = time.monotonic()
    records = json.loads((ROOT / 'RETRIEVAL_RECORDS.json').read_text())
    assert len(records['files']) == 32
    for row in records['files']:
        raw = (ROOT / 'source' / row['path']).read_bytes()
        assert pin(raw) == {k: row[k] for k in ('bytes', 'sha256')}
        assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['git_blob_sha']
    prior = json.loads((ROOT / 'LOCAL_EVIDENCE_PINS.json').read_text())
    for row in prior['files']:
        assert pin((ROOT / row['file']).read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')}
    files = {}
    for path in sorted(ROOT.rglob('*')):
        if path.is_file() and path.suffix in {'.py', '.md', '.json', '.rs'}:
            files[str(path.relative_to(ROOT))] = pin(path.read_bytes())
    freeze = {'schema': 'hepta-module-repairability-source-report-freeze-v1', 'current_source_commit': records['commit'], 'files': files,
              'scope': 'Read-only source mapping and conditional next-study theory. No new numerical/model study was executed.',
              'actual_scientific_counts': {k: 0 for k in ['worlds', 'model_forward', 'gradient_steps', 'DP', 'native', 'solver', 'parameter_candidates']}}
    freeze_pin = write(ROOT / 'SOURCE_AND_REPORT_FREEZE.json', freeze)
    archive = ROOT / 'Hepta_Module_Repairability_Current_Source_20261225_7b12.private.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted([*files, 'SOURCE_AND_REPORT_FREEZE.json']):
            info = zipfile.ZipInfo(name, (2026, 12, 25, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED; info.external_attr = 0o100600 << 16
            z.writestr(info, (ROOT / name).read_bytes())
    with zipfile.ZipFile(archive) as z:
        assert set(z.namelist()) == {*files, 'SOURCE_AND_REPORT_FREEZE.json'}
        for name, expected in files.items():
            assert pin(z.read(name)) == expected
        assert pin(z.read('SOURCE_AND_REPORT_FREEZE.json')) == freeze_pin
    receipt = {'schema': 'hepta-source-report-packaging-v1', 'source_files_verified': 32, 'prior_records_verified': len(prior['files']),
               'source_report_freeze': freeze_pin, 'archive': {'file': archive.name, **pin(archive.read_bytes())},
               'packaging_CPU_seconds': time.process_time() - cpu, 'packaging_wall_seconds': time.monotonic() - wall,
               'new_model_DP_solver_native_gradient_worlds': [0] * 6}
    write(ROOT / 'PACKAGING_RECEIPT.json', receipt)
    public = []
    for path in sorted(ROOT.rglob('*')):
        if not path.is_file() or path.suffix not in {'.py', '.md', '.json'} or 'source' in path.relative_to(ROOT).parts:
            continue
        rel = str(path.relative_to(ROOT))
        public.append({'source': str(path), 'file': rel, 'destination': 'research/wsp_weight_space_20261225_7b12/neuron/module_repairability_v1/' + rel, **pin(path.read_bytes())})
    manifest = {'schema': 'hepta-publication-allowlist-v1', 'file_count': len(public), 'total_bytes': sum(x['bytes'] for x in public),
                'files': public, 'scope': 'Code/source report, frozen current-main retrieval pins and prior aggregate evidence; no private model/world/weight payload.',
                'complete_source_snapshot': receipt['archive']}
    manifest_pin = write(ROOT / 'PUBLICATION_MANIFEST.json', manifest)
    print(json.dumps({'archive': receipt['archive'], 'manifest': manifest_pin, 'public_files': len(public), 'public_bytes': manifest['total_bytes']}, sort_keys=True))

if __name__ == '__main__':
    main()
