"""One fresh process on either side of a retained-anchor recovery boundary."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    root=Path(sys.argv[1]).resolve()
    phase=int(sys.argv[2])
    protocol=json.loads((root/'PROTOCOL.json').read_text())
    def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
    assert sha(root/'BINDINGS.json')==protocol['bindings_sha256']
    assert sha(root/'RAW_CASES.json')==protocol['raw_cases_sha256']
    assert sha(Path(protocol['binary']))==protocol['binary_sha256']
    cases=json.loads((root/'RAW_CASES.json').read_text())
    previous={}
    if phase==1:
        assert sha(root/'PHASE_0.json')==sys.argv[3]
        previous={r['job']['partition']:r['response']['anchor'] for r in json.loads((root/'PHASE_0.json').read_text())['receipts']}
    def invoke(case):
        job=dict(stage=case['stage'],partition=case['partition'],frame=case['frames'][phase],
            expected_anchor=previous.get(case['partition']),bindings_sha256=protocol['bindings_sha256'],python=sys.executable)
        result=subprocess.run([protocol['binary'],str(root)],input=json.dumps(job,allow_nan=False),text=True,
            capture_output=True,timeout=30,env={**os.environ,'OPENBLAS_NUM_THREADS':'1'})
        response=json.loads(result.stdout) if result.returncode==0 else dict(ok=False,error=result.stderr)
        return dict(job=job,response=response,returncode=result.returncode)
    receipts=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for receipt in pool.map(invoke,cases):
            receipts.append(receipt)
            if not receipt['response']['ok']:
                (root/f'PHASE_{phase}_FAILURE.json').write_text(json.dumps(receipt,indent=2)+'\n')
                raise RuntimeError(receipt['response'])
            if len(receipts)%40==0: print(json.dumps(dict(phase=phase,completed=len(receipts))),flush=True)
    result=dict(phase=phase,pid=os.getpid(),events_consumed=len(receipts),receipts=receipts,
                precomputed_features_used=False,source_phase_sha256=sys.argv[3] if phase else None)
    (root/f'PHASE_{phase}.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(phase=phase,events_consumed=len(receipts),passed=True,pid=os.getpid())),flush=True)


if __name__=='__main__':
    main()
