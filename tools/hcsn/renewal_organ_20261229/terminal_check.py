"""Portable-reader qualification. No labels. Reuse frozen command predictions."""
from pathlib import Path
from hashlib import sha256,sha1
import argparse
import json
import numpy as np
import terminal_cpu as t


def replay(root,source,sizes):
    raw=source.read_bytes()
    t.check(sha1(b'blob %d\0'%len(raw)+raw).hexdigest()=='2ab04b8803900b6d9f8a92fd3ebb8a5803d2a78d','SNIPS test input')
    lines=raw.decode().splitlines()
    x,order=t.features(lines,root)
    result={}
    for size in sizes:
        expected=json.loads((root/(size+'.json')).read_text())
        state,prev,now=t.terminal(x,size,root)
        decoded=t.readout(state,prev,now,order)
        labels=np.array([t.NAMES.index(row['proposal']) for row in decoded],dtype='u1')
        check=sha256(labels.tobytes()).hexdigest()
        t.check(check==expected['prediction_sha256'],'class mismatch')
        seen=np.array([[z['first_event'],z['last_event']] for z in decoded])
        t.check(np.array_equal(seen,x[:,:,:14]*32),'lost level')
        t.check(not any(z['authorized'] or z['grid_overflow'] for z in decoded),'out of scope')
        result[size]=dict(utterances=len(decoded),symbols=int(seen.size),prediction_sha256=check,
                          root_sha256=sha256((root/(size+'.npz')).read_bytes()).hexdigest(),
                          patch_sha256=expected['patch_sha256'])
        print(size,result[size]['symbols'],flush=True)
    return dict(cpu_reader=sha256(Path(t.__file__).read_bytes()).hexdigest(),
                input_sha256=sha256(raw).hexdigest(),results=result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('seq',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('sizes',nargs='+')
    a=p.parse_args()
    report=replay(a.root,a.seq,a.sizes)
    with a.output.open('x') as f:
        json.dump(report,f,indent=2)
        f.write('\n')
