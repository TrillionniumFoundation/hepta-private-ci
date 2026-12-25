"""Replay the frozen v2 static qualification in a new, exclusive output directory.

Input location may differ; the pinned original compressed AND raw model digests
remain mandatory. Existing reports and source files are never overwritten.
"""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, shutil, sys

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--e6', type=Path, required=True, help='Authorized original e6.json.gz; exact pinned bytes required')
    ap.add_argument('--output', type=Path, required=True, help='New directory; must not exist')
    args = ap.parse_args()
    src = Path(__file__).resolve().parent
    v1, v2 = src/'wsp_stdlib_v1', src/'wsp_stdlib_v2'
    freeze = json.loads((v2/'QUALIFICATION_FREEZE.json').read_text())
    assert digest(args.e6) == freeze['E6_gzip_sha256'], 'E6 compressed input identity'
    for name, sha in freeze['local_inputs'].items():
        assert digest(v2/name) == sha, 'frozen source mismatch: ' + name
    pins = json.loads((v2/'SOURCE_PINS.json').read_text())
    for row in pins['files']:
        assert digest(v1/'vendor'/row['path']) == row['sha256']
    args.output.mkdir(parents=False, exist_ok=False)
    out2 = args.output/'wsp_stdlib_v2';out2.mkdir()
    for name in [*freeze['local_inputs'], 'QUALIFICATION_FREEZE.json']:
        shutil.copyfile(v2/name,out2/name)
    for row in pins['files']:
        dst=args.output/'wsp_stdlib_v1/vendor'/row['path'];dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(v1/'vendor'/row['path'],dst)
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ[name]='1'
    (args.output/'REPRODUCTION_INVOCATION.json').write_text(json.dumps({
        'launcher_sha256':digest(Path(__file__)), 'E6_path':str(args.e6.resolve()),
        'E6_gzip_sha256':freeze['E6_gzip_sha256'],
        'qualification_freeze_sha256':digest(v2/'QUALIFICATION_FREEZE.json'),
        'original_frozen_source_modified':False,'override':'Only the local input path; both original model digests remain checked.'},sort_keys=True,indent=2)+'\n')
    sys.path.insert(0,str(out2))
    spec=importlib.util.spec_from_file_location('hepta_wsp_qualification_reproduction',out2/'qualify.py')
    program=importlib.util.module_from_spec(spec);spec.loader.exec_module(program)
    program.E6=args.e6.resolve()
    program.main()

if __name__=='__main__':main()
