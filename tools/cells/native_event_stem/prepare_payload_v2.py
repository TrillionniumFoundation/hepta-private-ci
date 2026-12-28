"""Package the exact v2 qualified sources, receipt and native ELF."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
from prepare_payload import BOOTSTRAP


def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--evidence',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    src=Path(__file__).parent;root=args.evidence
    receipt=(root/'rog_evidence/build_0004_v2/receipt.json').read_bytes()
    build=json.loads(receipt);files={}
    for name,expected in build['source_files'].items():
        value=(src/name).read_bytes()
        if hashlib.sha256(value).hexdigest()!=expected:raise ValueError('qualified source changed: '+name)
        files['src/'+name]=value
    for path in ('tools/hcsn/direct_stem_20261227/program.py','tools/hcsn/direct_stem_20261227/upstream/config.py','tools/hcsn/direct_stem_20261227/upstream/model.py','tools/hcsn/foundation_20261227/artifacts.py'):
        files['upstream/'+path]=(args.repo/path).read_bytes()
    binary=(root/'native_artifact/event_stem_q40_v2.so').read_bytes()
    if hashlib.sha256(binary).hexdigest()!=build['artifact_sha256']:raise ValueError('artifact changed')
    files.update({'event_stem_q40.so':binary,'receipt.json':receipt})
    for name in ('NUMERICAL_PROTOCOL_V2.md','INDEPENDENT_REVIEW_V2.md'):files[name]=(root/name).read_bytes()
    raw=json.dumps({k:base64.b64encode(v).decode() for k,v in sorted(files.items())},sort_keys=True,separators=(',',':')).encode()
    packed=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    code=BOOTSTRAP.replace('__BUNDLE__',repr(packed)).replace('__EXPECTED__',repr(hashlib.sha256(raw).hexdigest()))
    with args.output.open('x') as f:f.write(code)
    manifest={'schema':'hepta.full-event-stem-cloud-payload.v2','profile':build['experiment_profile'],'payload_sha256':hashlib.sha256(code.encode()).hexdigest(),'bundle_sha256':hashlib.sha256(raw).hexdigest(),'payload_bytes':len(code.encode()),'files':{k:{'bytes':len(v),'sha256':hashlib.sha256(v).hexdigest()} for k,v in files.items()},'execution_status':'not_executed_by_packaging'}
    args.output.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:manifest[k] for k in ('profile','payload_sha256','payload_bytes','execution_status')}))


if __name__=='__main__':main()
