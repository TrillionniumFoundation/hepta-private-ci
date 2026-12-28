"""Package exact measured sources and native ELF without executing qualification."""
import argparse,base64,gzip,hashlib,json
from pathlib import Path
from payload_bootstrap import BOOTSTRAP

def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    p=argparse.ArgumentParser()
    for name in ('credit','upstream','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();build=a.credit/'runs/build_0001';qualified=a.credit/'runs/qualify_0001'
    receipt=(build/'receipt.json').read_bytes();record=json.loads(receipt)
    observed=json.loads((qualified/'manifest.json').read_text());files={}
    if not json.loads((qualified/'summary.json').read_text())['ok']:raise ValueError('selected attempt did not qualify')
    for folder,field in (('forward/eligibility_v1','credit_sources'),('forward','forward_sources')):
        for name,expected in observed[field].items():
            data=(a.credit/folder/name).read_bytes()
            if sha(data)!=expected:raise ValueError('measured source changed: '+name)
            files[folder+'/'+name]=data
    for name,expected in observed['protocols'].items():
        data=(a.credit/'protocol'/name).read_bytes()
        if sha(data)!=expected:raise ValueError('measured protocol changed: '+name)
        files['protocol/'+name]=data
    for path in ('tools/hcsn/direct_stem_20261227/program.py','tools/hcsn/direct_stem_20261227/upstream/config.py',
                 'tools/hcsn/direct_stem_20261227/upstream/model.py','tools/hcsn/foundation_20261227/artifacts.py'):
        files['upstream/'+path]=(a.upstream/path).read_bytes()
    binary=(build/'event_credit.so').read_bytes()
    if sha(binary)!=record['artifact_sha256']:raise ValueError('measured native artifact changed')
    files.update({'event_credit.so':binary,'receipt.json':receipt})
    raw=json.dumps({k:base64.b64encode(v).decode() for k,v in sorted(files.items())},
                   sort_keys=True,separators=(',',':')).encode()
    packed=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    source=BOOTSTRAP.replace('__BUNDLE__',repr(packed)).replace('__EXPECTED__',repr(sha(raw)))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x') as f:f.write(source)
    manifest={'schema':'hepta.native-temporal-credit-portable-payload.v1',
              'profile':observed['profile'],'payload_sha256':sha(source.encode()),'payload_bytes':len(source.encode()),
              'bundle_sha256':sha(raw),'native_artifact_sha256':record['artifact_sha256'],
              'qualified_operator_attempt':'qualify_0001','execution_status':'not_executed_by_packaging',
              'required_runtime':'Linux x86_64 Python3 plus NumPy; no network or Torch required',
              'default_artifact':'native_credit_f8053_result.json','default_workspace':'native_credit_f8053_run',
              'files':{k:{'bytes':len(v),'sha256':sha(v)} for k,v in files.items()}}
    a.output.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:manifest[k] for k in ('profile','payload_sha256','payload_bytes','native_artifact_sha256')}))
if __name__=='__main__':main()
