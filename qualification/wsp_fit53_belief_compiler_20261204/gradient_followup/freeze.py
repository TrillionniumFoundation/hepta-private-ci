"""Create one self-contained private provider script and freeze all identities."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    assert not (ROOT/'SEAL.json').exists()
    source = (ROOT/'gradient_train.py').read_bytes()
    plan = (ROOT/'PLAN.md').read_bytes()
    inputs = (ROOT/'TRAINING_INPUT.npz').read_bytes()
    binding = json.loads((ROOT/'INPUT_BINDING.json').read_bytes())
    assert sha(inputs) == binding['input_sha256']
    encoded = base64.b64encode(inputs).decode()
    tail = """
if __name__ == '__main__':
    output = Path('/kaggle/working')
    output.mkdir(parents=True,exist_ok=True)
    identity = {
      'schema':'hepta.fit53-gradient-provider-identity.v1',
      'request_id':'fit53-b49-gradient-20261204-v1',
      'requested_provider':'kaggle', 'requested_accelerator':'cpu',
      'plan_sha256':PLAN_SHA, 'training_source_sha256':SOURCE_SHA,
      'input_sha256':INPUT_SHA,
      'kaggle_kernel_run_type':os.environ.get('KAGGLE_KERNEL_RUN_TYPE'),
      'python_executable':sys.executable,
    }
    (output/'EXECUTION_IDENTITY.json').write_text(json.dumps(identity,indent=2,sort_keys=True)+'\\n')
    try:
        run(ENCODED_INPUT, INPUT_SHA, PLAN_SHA, output)
    finally:
        files=[]
        for name in ['EXECUTION_IDENTITY.json','TRAINING_STARTED.json','result.json','gradient-head.f64le']:
            p=output/name
            if p.is_file():
                b=p.read_bytes()
                files.append({'path':name,'bytes':len(b),'sha256':sha(b)})
        manifest={'schema':'hepta-artifact-manifest-v1','request_id':'fit53-b49-gradient-20261204-v1','files':files}
        (output/'MANIFEST.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\\n')
"""
    prefix = ('\nPLAN_SHA = '+repr(sha(plan))+'\nSOURCE_SHA = '+repr(sha(source))+
              '\nINPUT_SHA = '+repr(sha(inputs))+'\nENCODED_INPUT = '+repr(encoded)+'\n')
    job = source.decode()+prefix+tail
    ast.parse(job)
    with (ROOT/'gradient_job.py').open('x') as f:
        f.write(job)
    names=['PLAN.md','gradient_train.py','prepare_input.py','freeze.py',
           'TRAINING_INPUT.npz','INPUT_BINDING.json','gradient_job.py']
    manifest={name:{'bytes':len((ROOT/name).read_bytes()),'sha256':sha((ROOT/name).read_bytes())} for name in names}
    seal={'schema':'hepta.fit53-b49-gradient-prospective-seal.v1',
        'frozen_unix_ns':time.time_ns(),'no_gradient_update_has_occurred':True,
        'provider_request_id':'fit53-b49-gradient-20261204-v1','files':manifest}
    with (ROOT/'SEAL.json').open('x') as f:
        f.write(json.dumps(seal,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'seal_sha256':sha((ROOT/'SEAL.json').read_bytes()),
                      'plan_sha256':sha(plan),'source_sha256':sha(source),
                      'job_sha256':sha(job.encode()),'job_bytes':len(job.encode()),
                      'input_sha256':sha(inputs)},sort_keys=True))

if __name__=='__main__':
    main()
