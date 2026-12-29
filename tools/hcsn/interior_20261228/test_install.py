"""Load the original matrices. Check row and column paths and refuse damaged overlays."""
import argparse
import json
from pathlib import Path
import tempfile

import numpy as np
from field import require,dig,file_hash,parent
from consume import metadata,replace


def rejected(w,entry,path):
    try:
        replace(w,entry,path)
    except ValueError as err:
        return str(err)
    raise AssertionError('bad patch accepted')


def run(args):
    m=metadata(args.report)
    checks={}
    with tempfile.TemporaryDirectory() as folder,parent(args.models,args.installed) as checkpoint:
        tmp=Path(folder)/'damaged.f32'
        for key,e in m['patches'].items():
            path=args.patch/(key+'.f32')
            w=checkpoint.weight(key)
            before=w.copy()
            replace(w,e,path)
            expected=np.zeros_like(w,dtype=bool)
            if e['axis']==1:
                expected[:,e['indices']]=True
            else:
                expected[e['indices']]=True
            changed=before.view('<u4')!=w.view('<u4')
            require(int(changed.sum())==e['changed'] and not changed[~expected].any(),'spill')
            old=rejected(w,e,path)
            b=bytearray(path.read_bytes())
            tmp.write_bytes(b[:-4])
            short=rejected(before.copy(),e,tmp)
            b[len(b)//2]^=1
            tmp.write_bytes(b)
            corrupt=rejected(before.copy(),e,tmp)
            orientation=rejected(before.copy(),dict(e,axis=1-e['axis']),path)
            require(dig(before)==e['before'],'copy isolation')
            checks[key]=dict(changed=int(changed.sum()),wrong_parent=old,short=short,
                             corrupt=corrupt,wrong_axis=orientation)
    return dict(patches=len(checks),rejected=4*len(checks),details=checks,
                script=file_hash(Path(__file__)))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('report','models','installed','patch'):
        p.add_argument(k,type=Path)
    print(json.dumps(run(p.parse_args()),allow_nan=False,indent=2))
