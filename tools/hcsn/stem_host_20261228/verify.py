"""Exercise the exact portable decoder against the original tensor reader and HIA bank."""
import argparse
from pathlib import Path
from hashlib import sha256
import json
import resource
import tempfile
from time import monotonic
import numpy as np
from .model import Stem
from ..standalone_20261228.hcsn import Model,DEMO,PINS,HEADS,MODES,require
from .cli import motion,Early


def compare(root,size,mode,models):
    t=monotonic()
    m=Stem(root,size,mode)
    a=m.events(DEMO)
    sec=monotonic()-t
    if models is not None:
        reference=Model(models,root,size,mode).events(DEMO)
        for k,v in reference.items():
            require(a[k]==v,'file and streamed inference disagree: '+k)
    return dict(size=size,mode=mode,weight=a['full_forward_sha256'],parameters=a['parameters'],
          changed=a['edited_scalars'],tensors=a['tensors'],choices=a['proposal'],
          terminal=a['state_checksum'],heads=sha256(np.asarray([a['signals'][k] for k in HEADS],
                 dtype='<f4').tobytes()).hexdigest(),stream_cpu_wall_seconds=sec,
          file_reader_exact=None if models is None else True,
          process_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def patches(root,size):
    p=Stem(root,size)
    w=p.tensor('heads.PRED.weight')
    b=p.tensor('heads.PRED.bias')
    counts=[]
    for s in range(5):
        child=Stem(root,size,successes=s)
        a=child.tensor('heads.PRED.weight')
        z=child.tensor('heads.PRED.bias')
        require(a[1:].tobytes()==w[1:].tobytes() and z[1:].tobytes()==b[1:].tobytes(),'neighbours')
        require(np.array_equal(a[0],w[0]*np.float32(.5)) and z[0]==np.float32((s+4)/12),'wrong child')
        counts.append(int(np.count_nonzero(w!=a)+np.count_nonzero(b!=z)))
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'checkpoint.npz'
        first=child.events(DEMO,stream='check',save=path)
        _,offset=child.restore(path,'check')
        require(offset==len(DEMO),'recovery')
        try:
            p.restore(path,'check')
        except ValueError:
            pass
        else:
            raise AssertionError('child state admitted to parent')
    probes=['My contactless card stopped working.', 'I forgot my passcode.']
    early=list(Early(root,size).classify(probes))
    windows=motion(root,size,json.loads((root/'motion.json').read_bytes()))
    require(early[0]['top'][0]=='contactless_not_working' and len(windows['windows'])==3,'early heads')
    return dict(size=size,changed=counts,loaded_child=4,digest=first['full_forward_sha256'],
                denied_parent_restore=True,readouts=[r['top'][0] for r in early],
                synthetic_motion=[r['class_id'] for r in windows['windows']])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--models',type=Path)
    parser.add_argument('--sizes',nargs='+',choices=PINS,default=list(PINS))
    args=parser.parse_args()
    for size in args.sizes:
        for mode in MODES:
            print(json.dumps(compare(args.root,size,mode,args.models)),flush=True)
        print(json.dumps(patches(args.root,size)),flush=True)
