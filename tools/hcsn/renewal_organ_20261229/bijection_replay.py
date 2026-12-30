"""Recheck the public learner API and regenerate the benchmark receipts in fresh processes."""
from hashlib import sha256
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent


def replay():
    report={}
    for script,ref in [('bijection.py',None),('bijection_proof.py','proof.json'),
                       ('bijection_eval.py','exhaustive.json')]:
        raw=subprocess.check_output([sys.executable,'-I','-B',script],cwd=ROOT,timeout=180)
        data=json.loads(raw)
        if ref is not None:
            expected=(ROOT/ref).read_bytes()
            if data!=json.loads(expected):raise ArithmeticError('replay mismatch')
            report[ref]=sha256(expected).hexdigest()
        else:
            if not data['correct'] or data['calls']!=28:raise ArithmeticError('demo mismatch')
            report['demo']=data
    return report


if __name__=='__main__':
    print(json.dumps(replay(),sort_keys=True,indent=1))
