"""Package the qualified native ELF and exact source into a standalone runner.

This is transport only. Running the generated payload requires an explicit
resource-evidence JSON; the payload never invents a cloud allocation receipt.
"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path


BOOTSTRAP = '''"""Reproduce the complete bounded Q40 smoke profile on a real CPU allocation."""
import argparse,base64,gzip,hashlib,json,os,platform,subprocess,sys
from pathlib import Path
BUNDLE = __BUNDLE__
EXPECTED = __EXPECTED__
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--resource-evidence',type=Path,required=True)
    args=parser.parse_args()
    if platform.system()!='Linux' or platform.machine()!='x86_64':
        raise RuntimeError('selected native profile requires Linux x86_64')
    evidence=args.resource_evidence.read_bytes()
    json.loads(evidence)
    raw=gzip.decompress(base64.b64decode(BUNDLE))
    if hashlib.sha256(raw).hexdigest()!=EXPECTED:raise RuntimeError('bundle digest mismatch')
    root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    for name,value in json.loads(raw).items():
        relative=Path(name)
        if relative.is_absolute() or '..' in relative.parts:raise RuntimeError('unsafe bundle path')
        path=root/relative;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(base64.b64decode(value))
    (root/'resource_evidence.json').write_bytes(evidence)
    env=dict(os.environ);env['PYTHONPATH']=str(root/'upstream')
    command=[sys.executable,str(root/'src/qualify.py'),'--artifact',str(root/'event_stem_q40.so'),
             '--receipt',str(root/'receipt.json'),'--output',str(root/'qualification'),
             '--resource-evidence',str(root/'resource_evidence.json')]
    return subprocess.run(command,env=env,check=False).returncode
if __name__=='__main__':raise SystemExit(main())
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--evidence',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    src=Path(__file__).parent
    files={}
    for name in ('profile.py','reference.py','qualify.py','assembly.py','primitives.py','array_ops.py','validation.py','generate_hia.py','build_native.py'):
        files['src/'+name]=(src/name).read_bytes()
    for path in ('tools/hcsn/direct_stem_20261227/program.py','tools/hcsn/direct_stem_20261227/upstream/config.py','tools/hcsn/direct_stem_20261227/upstream/model.py','tools/hcsn/foundation_20261227/artifacts.py'):
        files['upstream/'+path]=(args.repo/path).read_bytes()
    files['event_stem_q40.so']=(args.evidence/'native_artifact/event_stem_q40.so').read_bytes()
    files['receipt.json']=(args.evidence/'rog_evidence/build_0003/receipt.json').read_bytes()
    files['NUMERICAL_PROTOCOL.md']=(args.evidence/'NUMERICAL_PROTOCOL.md').read_bytes()
    files['INDEPENDENT_REVIEW.md']=(args.evidence/'INDEPENDENT_REVIEW.md').read_bytes()
    raw=json.dumps({k:base64.b64encode(v).decode() for k,v in sorted(files.items())},sort_keys=True,separators=(',',':')).encode()
    packed=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    code=BOOTSTRAP.replace('__BUNDLE__',repr(packed)).replace('__EXPECTED__',repr(hashlib.sha256(raw).hexdigest()))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x') as f:f.write(code)
    manifest={'schema':'hepta.full-event-stem-cloud-payload.v1','payload_sha256':hashlib.sha256(code.encode()).hexdigest(),'bundle_sha256':hashlib.sha256(raw).hexdigest(),'payload_bytes':len(code.encode()),'files':{k:{'bytes':len(v),'sha256':hashlib.sha256(v).hexdigest()} for k,v in files.items()},'execution_status':'not_executed_by_packaging','required_runtime':'Linux x86_64 Python 3 plus NumPy; no Torch required for this integer/F64 oracle'}
    args.output.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:manifest[k] for k in ('payload_sha256','payload_bytes','execution_status')}))


if __name__=='__main__':main()
