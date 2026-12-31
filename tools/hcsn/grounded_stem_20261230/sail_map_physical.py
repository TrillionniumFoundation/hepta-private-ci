"""Load a separate map legality table from the 24-block 0.1B child. No reference action input."""
from pathlib import Path
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from compose_physical import r,carve,read,install,domain,digest,need,SOURCE
import sail_map

def run(child,blind,pred,seal):
    base,act=r.bind(child)
    field,bounds=carve(base)
    need(bounds['old']< -25.9 and bounds['hot']>11.9 and bounds['cold']< -25.9 and
         bounds['low']> -87 and bounds['ratio']<.1 and bounds['minimum']>.00035,'layout')
    initial,err=install(field,sail_map.payload(blind))
    words,again=read(initial)
    manifest=json.loads(seal.read_bytes())
    controls=sail_map.selftest()
    reported=sail_map.verify(blind,pred,manifest['prediction'],words)
    need(reported['input']==manifest['input'],'blind')
    groups=domain(base)
    old=digest(base,groups)
    need(digest(initial,groups)==old and initial.actions()==act,'interference')
    need(base.digest()==r.PIN,'original')
    SOURCE.check()
    return dict(base=r.PIN,child=initial.digest(),protected=old,requests=sum(map(len,groups)),
        max_error=max(err,again),seal=sha256(seal.read_bytes()).hexdigest(),replay=reported,controls=controls,
        actual_operations=0)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
