"""Execute the unchanged sealed numeric function on the authorized cloud CPU."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import time

ROOT=Path(__file__).resolve().parent
def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    start=time.perf_counter()
    seal=json.loads((ROOT/'SEAL.json').read_bytes())
    amendment=json.loads((ROOT/'EXECUTION_AMENDMENT_SEAL.json').read_bytes())
    for name,meta in {**seal['files'],**amendment['files']}.items():
        b=(ROOT/name).read_bytes()
        assert len(b)==meta['bytes'] and sha(b)==meta['sha256'],name
    output=ROOT/'observed-cloud-cpu-v1'
    output.mkdir(mode=0o700,exist_ok=False)
    identity={'schema':'hepta.fit53-b49-observed-cloud-cpu.v1',
        'provider':'current cloud executor CPU; not Kaggle or Colab',
        'original_seal_sha256':sha((ROOT/'SEAL.json').read_bytes()),
        'execution_amendment_sha256':sha((ROOT/'EXECUTION_AMENDMENT_SEAL.json').read_bytes()),
        'python_executable':sys.executable,'kaggle_remote_effect_remains_unknown':True,
        'no_candidate_selection_from_unobserved_provider':True,
        'started_unix_ns':time.time_ns()}
    (output/'EXECUTION_IDENTITY.json').write_text(json.dumps(identity,indent=2,sort_keys=True)+'\n')
    print(json.dumps(identity,sort_keys=True),flush=True)
    error=None
    try:
        module=runpy.run_path(str(ROOT/'gradient_job.py'),run_name='sealed_numeric_module')
        module['run'](module['ENCODED_INPUT'],module['INPUT_SHA'],module['PLAN_SHA'],output)
    except BaseException as exc:
        error=exc
        identity['failure']=f'{type(exc).__name__}: {exc}'
        raise
    finally:
        identity['total_loader_and_execution_seconds']=time.perf_counter()-start
        identity['completed_without_exception']=error is None
        identity['files']={p.name:{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
                           for p in sorted(output.iterdir()) if p.is_file()}
        (output/'EXECUTION_RECEIPT.json').write_text(json.dumps(identity,indent=2,sort_keys=True)+'\n')

if __name__=='__main__':
    main()
