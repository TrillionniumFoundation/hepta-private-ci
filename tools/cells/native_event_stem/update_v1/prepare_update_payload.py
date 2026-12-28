"""Package the exact measured native update and its independent qualification."""
import argparse,base64,gzip,hashlib,json
from pathlib import Path
from payload_bootstrap import BOOTSTRAP

def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    p=argparse.ArgumentParser()
    for name in ('stage','upstream','output'):p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args();qualified=args.stage/'runs/qualify_0001';build=args.stage/'runs/build_0002'
    observed=json.loads((qualified/'manifest.json').read_text())
    if not json.loads((qualified/'summary.json').read_text())['ok']:raise ValueError('source attempt did not qualify')
    receipt=(build/'receipt.json').read_bytes();record=json.loads(receipt);files={}
    for directory,mapping in (('forward/update_v1',observed['sources']),
        ('forward/eligibility_v1',record['credit_sources']),('forward',record['forward_sources'])):
        for name,expected in mapping.items():
            data=(args.stage/directory/name).read_bytes()
            if sha(data)!=expected:raise ValueError('measured source changed '+name)
            files[directory+'/'+name]=data
    for name,expected in observed['protocols'].items():
        data=(args.stage/'protocol'/name).read_bytes()
        if sha(data)!=expected:raise ValueError('measured protocol changed '+name)
        files['protocol/'+name]=data
    for path in ('tools/hcsn/direct_stem_20261227/program.py','tools/hcsn/direct_stem_20261227/upstream/config.py',
                 'tools/hcsn/direct_stem_20261227/upstream/model.py','tools/hcsn/foundation_20261227/artifacts.py'):
        files['upstream/'+path]=(args.upstream/path).read_bytes()
    binary=(build/'event_update.so').read_bytes()
    if sha(binary)!=record['artifact_sha256']:raise ValueError('native image identity mismatch')
    files.update({'event_update.so':binary,'receipt.json':receipt,
        'expected_interval_manifest.json':(qualified/'INTERVAL_REQUEST_MANIFEST.json').read_bytes()})
    raw=json.dumps({k:base64.b64encode(v).decode() for k,v in sorted(files.items())},
                   sort_keys=True,separators=(',',':')).encode()
    packed=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    source=BOOTSTRAP.replace('__BUNDLE__',repr(packed)).replace('__EXPECTED__',repr(sha(raw)))
    if len(source.encode())>262144:raise ValueError('official source byte ceiling exceeded')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x') as f:f.write(source)
    manifest={'schema':'hepta.native-matrix-update-portable-payload.v1','profile':observed['profile'],
        'payload_sha256':sha(source.encode()),'payload_bytes':len(source.encode()),'bundle_sha256':sha(raw),
        'native_artifact_sha256':record['artifact_sha256'],'qualified_operator_attempt':'qualify_0001',
        'execution_status':'not_executed_by_packaging','required_runtime':'Linux x86_64 Python3 plus NumPy; no download or Torch required',
        'default_workspace':'native_update_f8053_run','default_artifact':'native_update_f8053_result.json',
        'launcher_argv_compatibility':'strict single duplicate self path, already validated in credit transport v2',
        'exact_pair_manifest_sha256':sha(files['expected_interval_manifest.json']),
        'files':{k:{'bytes':len(v),'sha256':sha(v)} for k,v in files.items()}}
    args.output.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:manifest[k] for k in ('profile','payload_sha256','payload_bytes','native_artifact_sha256','exact_pair_manifest_sha256')}))
if __name__=='__main__':main()
