"""Reconstruct published 0.1B CPU parameters from pinned source. No held-out records."""
from pathlib import Path
from hashlib import sha256
import json,sys,base64
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2])]
from tools.hcsn.grounded_stem_20261230 import scale_replay as r

def generate(folder):
    scale="0.1B"
    p=r.program_for(scale)
    src=json.loads((HERE/'scale_results.json').read_bytes())['scales'][scale]
    out=folder/scale
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    report={}
    for _ in r.assigned(p,report,out):
        pass
    active=np.frombuffer(base64.b64decode(src['projected']['ACT0_weight_then_bias_f32le_b64'],validate=True),dtype='<f4')
    np.save(out/'projected.ACT0.npy',active,allow_pickle=False)
    report.update(numpy=np.__version__,same=report['ordered_f32_sha256']==src['ordered_f32_sha256'])
    return report
if __name__=='__main__':
    print(json.dumps(generate(Path(sys.argv[1])),sort_keys=True))
