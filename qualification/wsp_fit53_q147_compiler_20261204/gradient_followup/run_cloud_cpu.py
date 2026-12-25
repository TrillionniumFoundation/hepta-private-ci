"""One prospectively sealed Q147 run; CPU-only and no provider allocation."""
import base64
import hashlib
import json
from pathlib import Path
import runpy
import sys
import time

ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()

def main():
    started=time.perf_counter()
    seal_raw=(ROOT/'SEAL.json').read_bytes();seal=json.loads(seal_raw)
    for name,meta in seal['files'].items():
        b=(ROOT/name).read_bytes();assert len(b)==meta['bytes'] and sha(b)==meta['sha256'],name
    output=ROOT/'observed-cloud-cpu-v1';output.mkdir(mode=0o700,exist_ok=False)
    identity={'schema':'hepta.fit53-q147-observed-cloud-cpu.v1',
        'provider':'current cloud executor CPU; not Kaggle or Colab',
        'seal_sha256':sha(seal_raw),'python_executable':sys.executable,
        'new_provider_submission':False,'historical_b49_provider_unknown_unchanged':True,
        'started_unix_ns':time.time_ns()}
    (output/'EXECUTION_IDENTITY.json').write_text(json.dumps(identity,indent=2,sort_keys=True)+'\n')
    print(json.dumps(identity,sort_keys=True),flush=True)
    error=None
    try:
        module=runpy.run_path(str(ROOT/'gradient_train.py'),run_name='sealed_numeric_module')
        module['run'](base64.b64encode((ROOT/'TRAINING_INPUT.npz').read_bytes()).decode(),
            seal['files']['TRAINING_INPUT.npz']['sha256'],seal['files']['PLAN.md']['sha256'],output)
    except BaseException as exc:
        error=exc;identity['failure']=f'{type(exc).__name__}: {exc}';raise
    finally:
        identity['total_loader_and_execution_seconds']=time.perf_counter()-started
        identity['completed_without_exception']=error is None
        identity['files']={p.name:{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
                           for p in sorted(output.iterdir())if p.is_file()}
        (output/'EXECUTION_RECEIPT.json').write_text(json.dumps(identity,indent=2,sort_keys=True)+'\n')

if __name__=='__main__':main()
