"""Verify immutable members, then the portable exact mathematical certificate."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def main():
    manifest_raw = (ROOT/'MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)
    expected = {p['path']: p for p in manifest['files']}
    actual = {str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file()
              and '__pycache__' not in p.parts}
    assert actual == set(expected) | {'MANIFEST.json'}, 'complete publication inventory'
    for name, pin in expected.items():
        p = ROOT/name
        assert not p.is_symlink() and not Path(name).is_absolute() and '..' not in Path(name).parts
        raw = p.read_bytes()
        assert len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], name
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == pin['git_blob_sha1'], name
        assert len(raw) <= 512000, name
    originals = json.loads((ROOT/'retained/MANIFEST.json').read_bytes())
    assert len(originals['members']) == 85
    for item in originals['members']:
        raw = (ROOT/'retained'/item['path']).read_bytes()
        assert len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256']
    plan = json.loads((ROOT/'PORTABLE_PLAN.json').read_bytes())
    assert expected['portable_curve_check.py']['sha256'] == plan['source']['sha256']
    with tempfile.TemporaryDirectory(prefix='cost-relu-portable-') as name:
        output = Path(name)/'RESULT.json'
        completed = subprocess.run([
            sys.executable, '-I', '-B', str(ROOT/'portable_curve_check.py'),
            '--source', str(ROOT/'retained/producer'), '--output', str(output),
            '--plan-sha256', plan['producer_plan_sha256'],
            '--checker-sha256', plan['source']['sha256'],
        ], capture_output=True, timeout=170)
        assert completed.returncode == 0, completed.stderr.decode(errors='replace')
        result = json.loads(output.read_bytes())
        assert result['status'] == 'PASS' and result['successor_states'] == 62
        assert result['original_full_graph_revalidated'] is False
        assert result['old_finite_certificate_revalidated'] is False
        assert result['new_original_model_forwards'] == 0 and result['new_policy_optimization'] is False
        assert (ROOT/'MANIFEST.json').read_bytes() == manifest_raw
        print(json.dumps({'status':'PASS','published_files':len(expected),
            'original_members':85,'portable_mathematical_checks':result['checks'],
            'verified_affine_cells':result['verified_affine_cells'],
            'original_full_provenance_repeated':False,'new_model_calls':0},sort_keys=True))


if __name__ == '__main__':
    main()
