"""Local reproducible test. No network, device, external installation or repository writes."""
from pathlib import Path
import sys,os,json,tempfile
from replay import chain,context,records,raw
from proof import exhaustive,exact
from runtime import BASE,OLD,Bank,Native,digest
from checks import tests
from native import Kernel
def packed(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def execute(deps):
    deps=Path(deps).resolve()
    with tempfile.TemporaryDirectory(dir=BASE) as w:
        native=Path(w)/'native'
        native.mkdir()
        logical=Path(w)/'logical'
        logical.mkdir()
        k=Native(deps,native)
        l=Kernel(deps,logical)
        bound=exact()
        counts=exhaustive(k,Bank(0,0,raw(records()['initial'])))
        print('Coefficient enumeration',counts,flush=True)
        stress=tests(k,raw(records()['initial']))
        print('Validation',stress,flush=True)
        report,left,right=chain(k,l)
        print('Physical chain',report['events'],flush=True)
        routing=context(k,left,right)
        print('Task context',routing,flush=True)
        return {'BUILD.json':k.receipt,'HEADS.json':report.pop('heads'),'RECORD.json':
             dict(inverse_bound=bound,exhaustive=counts,stress=stress,replay=report,context=routing)}
if __name__=='__main__':
    for name,data in execute(sys.argv[1]).items():
        with (BASE/name).open('xb') as f:f.write(packed(data))
