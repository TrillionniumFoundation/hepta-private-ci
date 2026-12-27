"""Run from this directory. Preserve the original sealed results by default."""
import argparse
import sys
import time
import pairs as e
from pairs import HERE,pack,sha,check
import fit
import evaluate as ev
import scipy

def freeze():
    digest={name:sha((HERE/name).read_bytes()) for name in ['PROTOCOL.md','TRADEOFF.md',
            'pairs.py','fit.py','margin.py','evaluate.py','run.py','../reproduction/wsp4vla.py']}
    records,summary=fit.calibrate()
    seal=pack(dict(calibration=summary,source=sha(e.PINS.read_bytes()),model=e.PIN,files=digest,
                   interpreter=sys.version.split()[0],numpy=e.np.__version__,scipy=scipy.__version__))
    return records,seal+b'\n'

def execute(records,seed,count,blocks,seal):
    actors=ev.get_actors(records)
    data=e.worlds.sample(seed,count,'protect')
    laws=ev.load_scoring()
    rows=[ev.world(p,actors,laws,verify=i<2) for i,p in enumerate(data)]
    out=ev.report(rows,blocks)
    out.update(seal=sha(seal),worlds=sha(pack(data)))
    return pack(out)+b'\n'

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['seal','score','verify','dev'])
    ap.add_argument('--directory',type=e.Path,default=HERE)
    args=ap.parse_args()
    t=time.process_time()
    records,seal=freeze()
    target=args.directory/'seal.json'
    result=args.directory/'results.json'
    if args.mode=='dev':
        print('training smoke',len(execute(records,e.TRAIN,4,2,seal)))
    elif args.mode=='seal':
        with target.open('xb') as f:
            f.write(seal)
        print(sha(seal),len(seal))
    else:
        check(seal==target.read_bytes(),'calibration or program differs, regenerate in a separate directory')
        answer=execute(records,e.TEST,512,16,seal)
        check(len(answer)<90000,'aggregate size')
        if args.mode=='verify':
            check(answer==result.read_bytes(),'result mismatch')
        else:
            with result.open('xb') as f:
                f.write(answer)
        print(sha(answer),len(answer))
    print(f'cpu_seconds={time.process_time()-t:.3f}')
